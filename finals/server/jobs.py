"""Job execution: turns API requests into planner runs and plans (metrics, spreads, validation)."""
from __future__ import annotations
import itertools, math, threading, time, traceback, uuid
from concurrent.futures import ThreadPoolExecutor
from .core import MODES, SIZES, Item, MarkerRun, Order, area, build_items, max_overlap, rot, to_placements
from .planner import DEFAULT_LAYERS, PROCS, SAFE_OVERLAP, Column, Infeasible, Planner
from .validate import validate

RUN_LOCK = threading.Semaphore(1)       # one optimisation at a time, so every job gets the whole machine
JOBS: dict[str, "Job"] = {}
SEQ = itertools.count(1)               # arrival order, for the queue position shown to the user
NAMES = {"fabric": ("Tiết kiệm vải nhất", "Tổng lượng vải ít nhất tìm được."),
         "markers": ("Ít sơ đồ nhất", "Ưu tiên ít sơ đồ khác nhau, dễ tổ chức cắt hơn."),
         "spreads": ("Ít bàn trải nhất", "Ưu tiên ít lần trải vải."),
         "alt": ("Phương án thay thế", "Tổ hợp sơ đồ khác, lượng vải gần với phương án tốt nhất.")}


def split_layers(y, cap):
    """Fewest spreads, as even as possible: 195 layers with cap 100 -> [98, 97]."""
    k = math.ceil(y / cap); return [y // k + (1 if i < y % k else 0) for i in range(k)]


def mix_text(n, S): return " + ".join(f"{v}{s}" for v, s in zip(n, S) if v)


def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def check_input(d):
    """Reject malformed exam input with a Vietnamese message (instead of a Python error text)."""
    if not isinstance(d, dict): raise ValueError("input phải là đối tượng JSON {W, order, pieces}")
    if not _num(d.get("W")) or d["W"] <= 0: raise ValueError("W (khổ vải) phải là số dương")
    o = d.get("order")
    if not isinstance(o, dict) or not o or not all(isinstance(k, str) and _num(v) and v >= 0 and int(v) == v for k, v in o.items()): raise ValueError("order phải là {cỡ: số nguyên không âm}")
    if not any(v > 0 for v in o.values()): raise ValueError("order không có sản phẩm nào để cắt")
    ps = d.get("pieces")
    if not isinstance(ps, list) or not ps: raise ValueError("pieces phải là danh sách chi tiết rập, không rỗng")
    for i, p in enumerate(ps):
        if not isinstance(p, dict) or not isinstance(p.get("id"), str) or not isinstance(p.get("size"), str): raise ValueError(f"pieces[{i}] thiếu id hoặc size")
        q = p.get("quantity")
        if not _num(q) or q < 1 or int(q) != q: raise ValueError(f"pieces[{i}] ({p['id']}): quantity phải là số nguyên từ 1")
        v = p.get("vertices")
        if not isinstance(v, list) or len(v) < 3 or not all(isinstance(t, list) and len(t) == 2 and _num(t[0]) and _num(t[1]) for t in v): raise ValueError(f"pieces[{i}] ({p['id']}): vertices cần ít nhất 3 đỉnh dạng [x, y]")
        if area(v) < 1e-6: raise ValueError(f"pieces[{i}] ({p['id']}): hình dạng suy biến (diện tích 0)")


class Job:
    def __init__(self, req: dict):
        self.id = uuid.uuid4().hex[:12]; self.seq = next(SEQ); self.req = req; self.preview = None; self._pv_t = 0.0; self.mixes = None; self.kind = req.get("kind", "plan"); self.status = "queued"; self.error = None
        self.phase = "Đang chờ máy tính rảnh"; self.log = []; self.trace = []; self.plans = []; self.t0 = None; self.t1 = None
        self.stop_flag = False; self.queued_stop = False; self.stoppers = []; self.budget = min(1800.0, max(5.0, float(req["time_budget_s"]) if _num(req.get("time_budget_s")) else 180.0))
        check_input(req.get("input")); self.o = Order.parse(req["input"], req.get("name", "")); self.mode = req.get("mode", "free")
        if self.mode not in MODES: raise ValueError("Chế độ chiều hướng không hợp lệ")
        L = req.get("limits") or {}; self.lim = {}
        for k in ("max_layers", "max_sets", "max_length"):
            v = L.get(k)
            if v is not None:
                if not _num(v): raise ValueError(f"Giới hạn {k} phải là một số")
                v = float(v) if k == "max_length" else int(v)
                if v <= 0: raise ValueError(f"Giới hạn {k} phải lớn hơn 0")
            self.lim[k] = v
        self.piece_rot = (req.get("piece_rot") or []) if self.mode == "free" else []
        self.prot = {(r["size"], r["id"]): int(r["angle"]) for r in self.piece_rot}
        if self.kind == "renest":
            pl = req.get("placements"); lk = req.get("locked") or []
            if not isinstance(pl, list) or not pl: raise ValueError("Sơ đồ trống, không có chi tiết để giác lại")
            for i, q in enumerate(pl):
                if not isinstance(q, dict) or not isinstance(q.get("size"), str) or not isinstance(q.get("piece_id"), str) or not _num(q.get("set_id")): raise ValueError(f"placements[{i}] thiếu size, piece_id hoặc set_id")
                v = q.get("vertices")
                if not isinstance(v, list) or len(v) < 3 or not all(isinstance(t, list) and len(t) == 2 and _num(t[0]) and _num(t[1]) for t in v): raise ValueError(f"placements[{i}]: vertices không hợp lệ")
            if not isinstance(lk, list) or not all(isinstance(i, int) and 0 <= i < len(pl) for i in lk): raise ValueError("locked phải là danh sách chỉ số hợp lệ của placements")
        c = req.get("counts")
        if self.kind == "marker" and c is not None and (not isinstance(c, dict) or not all(_num(v) and v >= 0 and int(v) == v for v in c.values())): raise ValueError("counts phải là {cỡ: số bộ nguyên không âm}")
        JOBS[self.id] = self

    def elapsed(self): return 0.0 if self.t0 is None else (self.t1 or time.time()) - self.t0
    def ahead(self):
        """Jobs that will run before this one (the running job counts); 0 once this job runs."""
        if self.status != "queued": return 0
        return sum(1 for j in list(JOBS.values()) if j is not self and (j.status == "running" or (j.status == "queued" and j.seq < self.seq)))

    def set_preview(self, counts, L, eff, placements, force=False):
        """Marker improved most recently (live view). At most one update per second unless forced."""
        now = time.time()
        if not force and now - self._pv_t < 1.0: return
        self._pv_t = now
        self.preview = {"counts": {s: int(v) for s, v in counts.items() if v}, "length_mm": L, "efficiency": eff, "placements": placements}

    def say(self, msg): self.log.append({"t": round(self.elapsed(), 1), "msg": msg})

    def state(self):
        done = self.status in ("done", "error", "infeasible")
        return {"job_id": self.id, "kind": self.kind, "status": self.status, "error": self.error, "phase": self.phase,
                "progress": 1.0 if done else min(.99, self.elapsed() / self.budget), "elapsed_s": round(self.elapsed(), 1),
                "log": self.log[-200:], "trace": self.trace, "plans": self.plans, "ahead": self.ahead(), "preview": self.preview, "mixes": self.mixes}

    def stop(self):
        if self.status == "queued":              # still waiting in the queue: cancel at once
            self.queued_stop = True; self.status, self.error, self.phase = "error", "Đã hủy trước khi bắt đầu tính.", "Đã hủy"; self.t1 = time.time()
        self.stop_flag = True
        for f in list(self.stoppers): f()

    def run(self):
        with RUN_LOCK:
            self.t0 = time.time()
            if self.queued_stop: return
            try:
                self.status = "running"
                {"plan": self.run_plan, "marker": self.run_marker, "renest": self.run_renest}[self.kind]()
                bad = [p for p in self.plans if not p["validation"]["ok"]]
                if bad: self.say(f"Loại {len(bad)} phương án không qua kiểm tra độc lập")
                self.plans = [p for p in self.plans if p["validation"]["ok"]] or self.plans
                self.t1 = time.time()
                for p in self.plans: p["metrics"]["time_min"] = self.elapsed() / 60
                self.phase = "Hoàn tất"; self.status = "done"
            except Infeasible as e: self.status, self.error, self.phase = "infeasible", str(e), "Không có phương án khả thi"
            except Exception as e: traceback.print_exc(); self.status, self.error, self.phase = "error", str(e) or type(e).__name__, "Lỗi"
            finally: self.t1 = self.t1 or time.time()

    # ---- plan
    def run_plan(self):
        self.phase = "Khảo sát tỷ lệ cỡ"; last = [0.0]
        def upd(p, kd, n, u):
            self.trace.append({"t": round(self.elapsed(), 1), "efficiency": round(100 * u, 3)})
            f = p.elapsed() / p.budget
            self.phase = "Khảo sát tỷ lệ cỡ" if f < .2 else "Giác và ghép các sơ đồ tốt" if f < .65 else "Nén các sơ đồ được chọn"
            c = p.cols.get(n)
            if c is not None and c.placed and time.time() - self._pv_t >= 1.0:
                self.set_preview(dict(zip(p.S, n)), c.L, 100 * p.util(n, c.L), to_placements(p.items(n, c.flips), c.placed))
            if time.time() - last[0] > 1:
                last[0] = time.time(); act = {"fresh": "Giác mới", "merge": "Ghép và nén", "cont": "Nén tiếp"}[kd]
                self.say(f"{act} sơ đồ {mix_text(n, p.S)}: hiệu suất toàn đơn hàng {100 * u:.2f}%")
        p = Planner(self.o, self.mode, self.lim, self.prot, max(3.0, self.budget - min(12, .08 * self.budget)), upd)
        self.stoppers.append(p.stop)
        self.say(f"{len(p.cand)} tỷ lệ cỡ ứng viên, {p.procs} luồng tính")
        if self.stop_flag: p.stop()
        p.run(); self.phase = "Chọn số lớp và kiểm tra"; us = p.usable()
        self.say(f"Đã giác {p.jobs} lượt, có {len(us)} sơ đồ hợp lệ. Giải quy hoạch nguyên để chọn số lớp")
        picks, seen = [], []
        for obj in ("fabric", "markers", "spreads"):
            y = p.ilp(us, obj)
            if y and set(y) not in seen: seen.append(set(y)); picks.append((obj, y))
        while len(picks) < 3 and len(picks) < 6:
            y = p.ilp(us, "fabric", forbid=seen)
            if not y or set(y) in seen: break
            seen.append(set(y)); picks.append(("alt", y))
        if not picks: raise Infeasible("Không ghép được các sơ đồ thành phương án đúng số lượng với giới hạn đã nhập.")
        picks.sort(key=lambda t: sum(us[n].L * v for n, v in t[1].items()))
        for i, (obj, y) in enumerate(picks):
            ms = [(n, us[n], v) for n, v in sorted(y.items(), key=lambda t: -us[t[0]].L * t[1])]
            nm, ds = NAMES["fabric" if i == 0 else "alt" if obj == "fabric" else obj]
            self.plans.append(self.make_plan(f"P{i + 1}", nm, ds, i == 0,
                [(dict(zip(p.S, n)), v, to_placements(p.items(n, c.flips), c.placed)) for n, c, v in ms]))
        if len(self.plans) < 3: self.say("Đơn hàng và giới hạn này chỉ cho ít hơn 3 phương án khác nhau")

    def make_plan(self, pid, name, desc, rec, markers, whole=True):
        """markers: [(counts, layers, placements)]"""
        o, W = self.o, self.o.W; cap = self.lim["max_layers"] or DEFAULT_LAYERS; ms, fab, by = [], 0.0, {s: 0.0 for s in o.sizes}; prod = {s: 0 for s in o.sizes}
        used_area = 0.0
        for i, (cnt, y, pl) in enumerate(markers):
            L = max(x for q in pl for x, _ in q["vertices"]); a = {s: o.kit_area[s] * cnt.get(s, 0) for s in o.sizes}; A = sum(a.values())
            pl = [{**q, "marker_id": i + 1} for q in pl]
            ms.append({"marker_id": i + 1, "counts": {s: int(cnt.get(s, 0)) for s in SIZES}, "spreads": split_layers(y, cap), "layers": y, "length_mm": L,
                       "efficiency": 100 * A / (L * W), "placements": pl})
            fab += L * y; used_area += A * y
            for s in o.sizes: by[s] += L * y * a[s] / A; prod[s] += y * cnt.get(s, 0)
        n = sum(prod.values()); auto = {"max_layers": max(max(m["spreads"]) for m in ms), "max_sets": max(sum(m["counts"].values()) for m in ms),
                                         "max_length": math.ceil(max(m["length_mm"] for m in ms) / 10) * 10}
        res = {"markers": [{"marker_id": m["marker_id"], "spreads": m["spreads"]} for m in ms], "placements": [q for m in ms for q in m["placements"]]}
        inp = self.req["input"] if whole else {**self.req["input"], "order": prod}
        return {"id": pid, "name": name, "description": desc, "recommended": rec, "markers": ms,
                "metrics": {"n_markers": len(ms), "n_spreads": sum(len(m["spreads"]) for m in ms), "total_fabric_m": fab / 1000, "efficiency": 100 * used_area / (fab * W),
                            "consumption_avg_m": fab / 1000 / n, "consumption_by_size": {s: by[s] / 1000 / prod[s] for s in o.sizes if prod[s]},
                            "waste_m": (fab - used_area / W) / 1000, "time_min": self.elapsed() / 60},
                "suggested": {k: self.lim[k] or auto[k] for k in auto}, "suggested_source": {k: "user" if self.lim[k] else "auto" for k in auto},
                "validation": validate(inp, res, self.mode, self.lim, self.piece_rot)}

    # ---- one marker
    def run_marker(self):
        cnt = {s: int(v) for s, v in (self.req.get("counts") or {}).items() if int(v or 0) > 0}
        self.phase = "Tìm tỷ lệ cỡ" if not cnt else "Giác sơ đồ"; full = self.o; t_all = self.budget
        if not cnt:
            p = Planner(full, self.mode, self.lim, self.prot, t_all * .45, k_cap=4); self.stoppers.append(p.stop); p.run(); us = p.usable()
            multi = [n for n in us if sum(n) > 1] or list(us); best = max(multi, key=lambda n: p.util(n, us[n].L))
            cnt = {s: v for s, v in zip(p.S, best) if v}; start = [us[best]]
            self.mixes = sorted(({"counts": {s: v for s, v in zip(p.S, n) if v}, "sets": sum(n), "length_mm": c.L, "efficiency": 100 * p.util(n, c.L), "mm_per_set": c.L / sum(n), "chosen": n == best}
                                 for n, c in us.items() if n in multi), key=lambda m: -m["efficiency"])
            self.say(f"Đề xuất tỷ lệ {mix_text(best, p.S)}, hiệu suất ban đầu {100 * p.util(best, us[best].L):.2f}%")
        else:
            miss = [s for s in cnt if not any(q["size"] == s for q in full.pieces)]
            if miss: raise ValueError("Không có rập cho cỡ " + ", ".join(miss))
            start = None
        k = sum(cnt.values())
        if self.lim["max_sets"] and k > self.lim["max_sets"]: raise Infeasible(f"Sơ đồ có {k} bộ, vượt số bộ tối đa {self.lim['max_sets']}.")
        self.o = o = Order.parse({**self.req["input"], "order": cnt}, full.name)
        P = Planner(o, self.mode, {**self.lim, "max_length": None}, self.prot, self.budget); P.precheck(); P.t0 = self.t0; self.stoppers.append(P.stop)
        n = tuple(cnt[s] for s in o.sizes); best = {}
        if start:
            c = start[0]; fl = tuple(f for f, v in zip(c.flips, c.n) if v) if c.flips else (); best[n] = Column(n, c.L, fl, c.placed)
        elif k >= 3 and not self.stop_flag:                       # small markers that add up to the wanted mix, then joined
            self.phase = "Giác từng phần"; q = Planner(o, self.mode, {"max_sets": max(2, min(4, (k + 1) // 2))}, self.prot, t_all * .35); self.stoppers.append(q.stop); q.run(); us = q.usable()
            parts = [us[m] for m, v in (q.ilp(us) or {}).items() for _ in range(v)]
            while len(parts) > 1:
                parts.sort(key=lambda c: sum(c.n)); a, b = parts[0], parts[1]; fl, w = P.concat(a, b)
                parts = parts[2:] + [Column(tuple(x + y for x, y in zip(a.n, b.n)), w["strip_width"], fl, w["items"])]
            if parts: best[n] = parts[0]
        self.phase = "Nén sơ đồ"; lock = threading.Lock(); done = [0]
        def one(i):
            r = 0
            while self.elapsed() < t_all - 1.5 and not self.stop_flag:
                left = t_all - self.elapsed(); c = best.get(n); fresh = c is None or (r == 0 and i % 2 == 1 and not start and k <= 12)
                T = max(1.0, min(left - .5, left * (.55 if r == 0 else .5) if left > 10 else left - .5)); fl = P.rand_flips(n) if fresh else c.flips
                warm = None if fresh else {"strip_width": c.L + .1, "items": P.shifted(c)}
                run = MarkerRun(o, P.items(n, fl), T, 1000 * i + r, 1, .5, warm); kill = threading.Timer(max(.5, left), run.stop); kill.start(); self.stoppers.append(run.stop)
                res = run.run(); kill.cancel(); r += 1
                if res and P.accept(n, fl, res[1]):
                    with lock: best[n] = P.cols[n]; u = 100 * P.util(n, P.cols[n].L); c_ = P.cols[n]; self.set_preview(cnt, c_.L, u, to_placements(P.items(n, c_.flips), c_.placed)); self.trace.append({"t": round(self.elapsed(), 1), "efficiency": round(u, 3)}); self.say(f"Dài {P.cols[n].L / 1000:.3f} m, hiệu suất {u:.2f}%")
                elif not res: done[0] += 1; time.sleep(.2)
        if not self.stop_flag:
            with ThreadPoolExecutor(PROCS) as ex: list(ex.map(one, range(PROCS)))
        c = P.cols.get(n) or best.get(n)
        if not c or not c.placed: raise Infeasible("Không giác được sơ đồ với tỷ lệ này.")
        if self.lim["max_length"] and c.L > self.lim["max_length"]: raise Infeasible(f"Sơ đồ ngắn nhất tìm được dài {c.L:.0f} mm, vượt chiều dài bàn cắt {self.lim['max_length']:.0f} mm.")
        self.plans = [self.make_plan("M1", "Sơ đồ theo tỷ lệ cỡ", mix_text(n, o.sizes), True, [(cnt, 1, to_placements(P.items(n, c.flips), c.placed))], whole=False)]

    # ---- re-nest around locked pieces
    def run_renest(self):
        self.phase = "Giác lại phần chưa khóa"; pl = self.req.get("placements") or []; locked = set(self.req.get("locked") or []); lib = {(p["size"], p["id"]): p for p in self.o.pieces}
        if not pl: raise ValueError("Sơ đồ trống")
        items, warm, idx, pinned = [], [], {}, []; sets = {}; set_ang, angle = {}, {}
        def err(q, a):                                     # how badly the piece turned by a matches the placed polygon
            p = lib.get((q["size"], q["piece_id"])); V = q["vertices"]
            if p is None or len(p["vertices"]) != len(V): raise ValueError(f"Chi tiết {q['piece_id']} cỡ {q['size']} không khớp với rập")
            r = rot(p["vertices"], a); return sum(abs((x - V[0][0]) - (u - r[0][0])) + abs((y - V[0][1]) - (w - r[0][1])) for (x, y), (u, w) in zip(V, r))
        for sid in {q["set_id"] for q in pl}:              # nearly symmetric pieces are ambiguous alone, so the set decides
            set_ang[sid] = min((0, 180), key=lambda a: sum(err(q, a) for q in pl if q["set_id"] == sid))
        for i, q in enumerate(pl):
            angle[i] = 0 if self.mode == "one_way" else set_ang[q["set_id"]] if self.mode == "per_set" else min((0, 180), key=lambda a: err(q, a))
        for i, q in enumerate(pl):
            p = lib.get((q["size"], q["piece_id"]))
            if p is None: raise ValueError(f"Không có rập {q['piece_id']} cỡ {q['size']}")
            V, P0 = q["vertices"], p["vertices"]; d = angle[i]; q["rotation"] = d
            r0 = rot(P0, d)[0]; tx, ty = V[0][0] - r0[0], V[0][1] - r0[1]; sets.setdefault(q["set_id"], q["size"])
            fixed = self.prot.get((q["size"], q["piece_id"])); ang = [0.0] if self.mode == "one_way" else [float(d)] if self.mode == "per_set" else [float(fixed)] if fixed is not None else [0.0, 180.0]
            if i in locked: k = ("pin", i); ang = [float(d)]
            else: k = (q["size"], q["piece_id"], ang[0] if len(ang) == 1 else -1)
            if k not in idx:
                idx[k] = len(items); items.append(Item(q["size"], p, ang, []))
                if i in locked: pinned.append(idx[k])
            items[idx[k]].slots.append(q["set_id"]); warm.append((idx[k], float(d) if float(d) in ang else ang[0], tx, ty))
        # pieces the user deleted: the software places them (appended past the right end, then the engine packs them in)
        have = {}
        for q in pl: have[(q["set_id"], q["piece_id"])] = have.get((q["set_id"], q["piece_id"]), 0) + 1
        xr = max(x for q in pl for x, _ in q["vertices"]); added = 0
        for sid, size in sorted(sets.items()):
            for p in [p for p in self.o.pieces if p["size"] == size and int(p["quantity"]) > 0]:
                for _ in range(int(p["quantity"]) - have.get((sid, p["id"]), 0)):
                    fixed = self.prot.get((size, p["id"])); d = float(set_ang[sid] if self.mode == "per_set" else 0.0 if self.mode == "one_way" else fixed if fixed is not None else 0.0)
                    ang = [d] if self.mode != "free" or fixed is not None else [0.0, 180.0]; k = (size, p["id"], ang[0] if len(ang) == 1 else -1)
                    if k not in idx: idx[k] = len(items); items.append(Item(size, p, ang, []))
                    r = rot(p["vertices"], d); x0 = min(x for x, _ in r); x1 = max(x for x, _ in r); y0 = min(y for _, y in r); h = max(y for _, y in r) - y0
                    items[idx[k]].slots.append(sid); warm.append((idx[k], d, xr + 1.0 - x0, max(0.0, (self.o.W - h) / 2) - y0)); xr += (x1 - x0) + 1.0; added += 1
        if added: self.say(f"Phần mềm sẽ đặt {added} chi tiết đã bị xóa")
        if locked:
            ov, out = max_overlap([pl[i] for i in sorted(locked)], self.o.W)
            if ov > .01 or out > .01: raise Infeasible("Các chi tiết đang khóa chồng lên nhau hoặc nằm ngoài vải. Hãy mở khóa hoặc dời chúng.")
        cnt = {}; [cnt.__setitem__(s, cnt.get(s, 0) + 1) for s in sets.values()]
        self.o = Order.parse({**self.req["input"], "order": cnt}, self.o.name); width = max(max(x for q in pl for x, _ in q["vertices"]), xr) + .1; best = [math.inf, None]; lock = threading.Lock()
        if not added:                                      # never return something longer than a valid starting layout
            ov, out = max_overlap(pl, self.o.W)
            if ov <= SAFE_OVERLAP and out <= SAFE_OVERLAP: best[:] = [max(x for q in pl for x, _ in q["vertices"]), pl]
        home = {idx[("pin", i)]: i for i in locked}
        def one(i):
            r = 0; mine = {"strip_width": width, "items": warm}
            while self.elapsed() < self.budget - 1.5 and not self.stop_flag and r < 6:
                left = self.budget - self.elapsed(); run = MarkerRun(self.o, items, max(1.0, left * .5 if left > 10 else left - .5), 77 * i + r, 1, .5, mine, pinned); self.stoppers.append(run.stop)
                kill = threading.Timer(max(.5, left), run.stop); kill.start(); res = run.run(); kill.cancel(); r += 1
                if not res: continue
                q = to_placements(items, res[1], shift=False)
                for t, (k, *_) in zip(q, res[1]):              # locked pieces keep their exact input coordinates (the engine is f32)
                    if int(k) in home: t["vertices"] = pl[home[int(k)]]["vertices"]
                L = max(x for a in q for x, _ in a["vertices"]); ov, out = max_overlap(q, self.o.W)
                with lock:
                    if L < best[0] - 1e-6 and ov <= SAFE_OVERLAP and out <= SAFE_OVERLAP:
                        best[:] = [L, q]; u = 100 * sum(self.o.kit_area[s] * c for s, c in cnt.items()) / (L * self.o.W); self.set_preview(cnt, L, u, q)
                        self.trace.append({"t": round(self.elapsed(), 1), "efficiency": round(u, 3)}); self.say(f"Dài {L / 1000:.3f} m, hiệu suất {u:.2f}%"); keep = res
                    else: keep = None
                if keep: mine = {"strip_width": L + .1, "items": [(int(a), b, c, d) for a, b, c, d in res[1]]}
        with ThreadPoolExecutor(PROCS) as ex: list(ex.map(one, range(PROCS)))
        if best[1] is None: raise Infeasible("Không giác lại được quanh các chi tiết đang khóa. Hãy mở khóa bớt chi tiết.")
        if self.lim["max_length"] and best[0] > self.lim["max_length"]: raise Infeasible(f"Sơ đồ sau khi giác lại dài {best[0]:.0f} mm, vượt chiều dài bàn cắt.")
        self.plans = [self.make_plan("R1", "Sơ đồ giác lại", "Giữ nguyên các chi tiết đã khóa", True, [(cnt, 1, best[1])], whole=False)]
