"""F19 (#79): at the end of a plan, is it better to run all markers in parallel with 1 engine worker each, or one after another with all cores as workers?

  python experiments/f19_workers.py plans  DIR --orders 228,Z80252 --budget 100 --cores 4     # planner on main, keep the final plan's markers (json)
  python experiments/f19_workers.py arms   DIR OUT.jsonl --S 90 --cores 4 --polish 10         # arms base/a/b/c on every plan in DIR
  python experiments/f19_workers.py profile OUT.jsonl --orders 228,44720 --t 40 --cores 4       # does W workers = W x the progress of 1 worker?
  python experiments/f19_workers.py analyze OUT.jsonl

Equal budget: every arm gets wall S on `cores` cores (core-seconds = cores x S). The time split among markers follows weight = layers x length.
  a  all markers in parallel, 1 worker each (water-filled durations, each <= S, longest-first scheduling on the cores)
  b  one after another, ALL cores as workers, wall time S x weight share
  c  mix: half the budget as (a), then the 2 heaviest markers one after another with all cores for the other half
  base  no continuation (only the polish): what the plan already was
Every arm ends with the LP shift of server/polish.py (slp) on each marker; plan fabric = sum(layers x exact length), then validate.py on the whole plan.
The engine (sparrow fork) with W workers: each separation step runs W independent searches from the SAME state and keeps the best one
(separator.rs: min_by_key on loss, then restore), so extra workers help through best-of-W per step, not through W times the progress.
"""
import sys, json, math, os, time, random, argparse, threading, glob
sys.path.insert(0, '.')
import numpy as np
from server.core import Order, MarkerRun, build_items, to_placements, max_overlap
from server.planner import Planner, Infeasible
from server.polish import slp, _polys, _check, _length
from server.validate import validate

SAFE = 0.006


def par(fn, n, cap=None):
    """run fn(i) for i < n in threads (all at once)"""
    res = [None] * n; th = []
    def w(i): res[i] = fn(i)
    for i in range(n): th.append(threading.Thread(target=w, args=(i,))); th[-1].start()
    for t in th: t.join()
    return res


def items_of(o, mk): return build_items(o, dict(zip(o.sizes, mk["n"])), "free", dict(zip(o.sizes, mk["flips"])) if mk["flips"] else None, {})


def shifted(o, mk, dx=0.01):
    it = items_of(o, mk); x0 = min(x for q in to_placements(it, mk["placed"], shift=False) for x, _ in q["vertices"])
    return [(int(i), r, x - x0 + dx, y) for i, r, x, y in mk["placed"]]


def exact_len(o, mk, placed):
    pl = to_placements(items_of(o, mk), placed); ov, out = max_overlap(pl, o.W)
    return max(x for q in pl for x, _ in q["vertices"]), ov <= SAFE and out <= SAFE


def cont(o, mk, secs, workers, seed):
    """continue one marker with `workers` engine workers for `secs`; keeps the layout only if valid and shorter"""
    if secs < .5: return
    warm = {"strip_width": mk["L"] + .05, "items": shifted(o, mk)}
    r = MarkerRun(o, items_of(o, mk), secs, seed, workers, .4, warm); kt = threading.Timer(secs + 10, r.stop); kt.start()
    try: res = r.run()
    finally: kt.cancel()
    if not res: return
    P = [tuple(x) for x in res[1]]; L, ok = exact_len(o, mk, P)
    if ok and L < mk["L"] - 1e-6: mk["L"], mk["placed"] = L, P


def waterfill(w, total, cap, lo=3.0):
    """durations proportional to w, each in [lo, cap], summing to total (as far as the caps allow)"""
    d = [0.0] * len(w); free = set(range(len(w))); left = total
    while free and left > 1e-9:
        sw = sum(w[i] for i in free); done = True
        for i in list(free):
            x = left * w[i] / sw
            if x > cap: d[i] = cap; free.discard(i); left -= cap; done = False; break
        if done:
            for i in free: d[i] = left * w[i] / sw
            break
    return [max(lo, x) for x in d]


def run_parallel(o, mks, durs, cores, seed):
    """1 worker per marker, longest first on `cores` slots; returns wall"""
    order = sorted(range(len(mks)), key=lambda i: -durs[i]); lock = threading.Lock(); q = list(order); t0 = time.time()
    def slot(_):
        while True:
            with lock:
                if not q: return
                i = q.pop(0)
            cont(o, mks[i], durs[i], 1, seed + i)
    par(slot, cores); return time.time() - t0


def run_sequential(o, mks, idx, durs, cores, seed):
    t0 = time.time()
    for i, d in zip(idx, durs): cont(o, mks[i], d, cores, seed + 100 + i)
    return time.time() - t0


def polish(o, mks, secs, cores):
    def one(i):
        mk = mks[i]
        try:
            it = items_of(o, mk); P2, L2, _ = slp(it, mk["placed"], o.W, seconds=secs)
            L, ok = exact_len(o, mk, [tuple(x) for x in P2])
            if ok and L < mk["L"] - 1e-6: mk["L"], mk["placed"] = L, [tuple(x) for x in P2]
        except Exception as e: print("polish", repr(e), file=sys.stderr)
    for k in range(0, len(mks), cores): par(lambda j: one(k + j), min(cores, len(mks) - k))


def plan_check(raw, o, mks):
    res = {"markers": [], "placements": []}
    for i, mk in enumerate(mks):
        v = mk["y"]; res["markers"].append({"marker_id": i + 1, "spreads": [min(100, v - j) for j in range(0, v, 100)]})
        res["placements"] += to_placements(items_of(o, mk), mk["placed"], i + 1)
    return bool(validate(raw, res, "free", {})["ok"])


def fabric(mks): return sum(m["y"] * m["L"] for m in mks)


# ------------------------------------------------------------------ commands
def cmd_plans(a):
    os.makedirs(a.dir, exist_ok=True)
    for nm in a.orders.split(","):
        f = f"{a.dir}/{nm}.json"
        if os.path.exists(f): continue
        raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); p = Planner(o, "free", {}, budget=a.budget, procs=a.cores, seed=0)
        try: p.run()
        except Infeasible as e: print(nm, "INFEASIBLE", e); continue
        us = p.usable(); y = p.ilp(us)
        mks = [{"n": list(n), "y": int(v), "L": us[n].L, "flips": list(us[n].flips), "placed": [list(x) for x in us[n].placed]} for n, v in y.items()]
        json.dump({"order": nm, "markers": mks, "area": p.total_area, "util": p.total_area / (sum(m["y"] * m["L"] for m in mks) * o.W)}, open(f, "w"))
        print(nm, "markers", [(m["n"], m["y"], round(m["L"])) for m in mks], "util", round(p.total_area / (fabric(mks) * o.W), 4), flush=True)


def cmd_arms(a):
    done = set()
    if os.path.exists(a.out): done = {json.loads(l)["order"] for l in open(a.out)}
    for f in sorted(glob.glob(f"{a.dir}/*.json")):
        d = json.load(open(f)); nm = d["order"]
        if nm in done: continue
        raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); C = a.cores; S = a.S; seed = 5000
        base = d["markers"]; w = [m["y"] * m["L"] for m in base]; rec = {"order": nm, "M": len(base), "S": S, "cores": C, "machine": os.uname().nodename, "markers": [(m["n"], m["y"]) for m in base]}
        for arm in ("base", "a", "b", "c"):
            mks = json.loads(json.dumps(base)); t0 = time.time()
            if arm == "a": run_parallel(o, mks, waterfill(w, C * S, S), C, seed)
            elif arm == "b":
                sw = sum(w); run_sequential(o, mks, range(len(mks)), [max(3.0, S * x / sw) for x in w], C, seed)
            elif arm == "c":
                run_parallel(o, mks, waterfill(w, C * S / 2, S / 2), C, seed)
                top = sorted(range(len(mks)), key=lambda i: -w[i])[:2]; st = sum(w[i] for i in top); run_sequential(o, mks, top, [S / 2 * w[i] / st for i in top], C, seed)
            wall = time.time() - t0; polish(o, mks, a.polish, C)
            rec[arm + "_fabric"] = fabric(mks); rec[arm + "_wall"] = wall; rec[arm + "_valid"] = plan_check(raw, o, mks); rec[arm + "_L"] = [m["L"] for m in mks]
        with open(a.out, "a") as fh: fh.write(json.dumps(rec) + "\n")
        print(nm, {x: round(rec[x + "_fabric"], 1) for x in ("base", "a", "b", "c")}, {x: round(rec[x + "_wall"]) for x in ("a", "b", "c")}, flush=True)


def mix_for(o, k):
    S = o.sizes; tot = sum(o.order[s] for s in S); raw = [k * o.order[s] / tot for s in S]; n = [int(math.floor(v)) for v in raw]
    for i in sorted(range(len(S)), key=lambda i: -(raw[i] - n[i]))[: k - sum(n)]: n[i] += 1
    return n


def cmd_profile(a):
    """one marker per order: fresh T0 s, then from the same layout: 1 worker t s, W workers t s, 1 worker W*t s (equal core-seconds), W independent 1-worker runs t s (best of)"""
    C = a.cores
    for nm in a.orders.split(","):
        raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); n = mix_for(o, a.k)
        mk = {"n": n, "flips": [], "y": 1}; it = items_of(o, mk); r = MarkerRun(o, it, 24, 77, C, .5); res = r.run()
        if not res: continue
        mk["placed"] = [tuple(x) for x in res[1]]; mk["L"] = exact_len(o, mk, mk["placed"])[0]; L0 = mk["L"]; rec = {"order": nm, "n": n, "L0": L0, "t": a.t, "cores": C}
        def arm(tag, secs, workers, k=1):
            def one(j):
                m2 = json.loads(json.dumps(mk)); m2["placed"] = [tuple(x) for x in m2["placed"]]; t0 = time.time(); cont(o, m2, secs, workers, 100 + j); return m2["L"], time.time() - t0
            r = par(one, k) if k > 1 else [one(0)]
            rec[tag] = min(x[0] for x in r); rec[tag + "_wall"] = max(x[1] for x in r)
        arm("w1", a.t, 1); arm(f"w{C}", a.t, C); arm("w1_long", a.t * C, 1); arm("w1_x%d" % C, a.t, 1, C)
        print(json.dumps(rec), flush=True)
        with open(a.out, "a") as fh: fh.write(json.dumps(rec) + "\n")


def cmd_analyze(a):
    rows = [json.loads(l) for l in open(a.out)]
    if "base_fabric" in rows[0]:
        print(f"{len(rows)} plans; valid:", {x: sum(r[x + '_valid'] for r in rows) for x in ("base", "a", "b", "c")}, "of", len(rows))
        rng = np.random.RandomState(0)
        for arm in ("b", "c"):
            d = np.array([(r[arm + "_fabric"] - r["a_fabric"]) / r["a_fabric"] * 100 for r in rows]); bs = [rng.choice(d, len(d)).mean() for _ in range(10000)]
            print(f"{arm} vs a: fabric {d.mean():+.3f}% CI95 [{np.percentile(bs, 2.5):+.3f}, {np.percentile(bs, 97.5):+.3f}] wins {(d < -1e-4).sum()} losses {(d > 1e-4).sum()} n={len(d)}")
        d = np.array([(r["a_fabric"] - r["base_fabric"]) / r["base_fabric"] * 100 for r in rows]); print(f"a vs base (no continuation): {d.mean():+.3f}%")
        print("wall mean:", {x: round(float(np.mean([r[x + "_wall"] for r in rows]))) for x in ("a", "b", "c")})
        sd = np.std([(r["b_fabric"] - r["a_fabric"]) / r["a_fabric"] * 100 for r in rows], ddof=1); print(f"smallest detectable (1.96*sd/sqrt(n)): {1.96 * sd / math.sqrt(len(rows)):.3f}%")
    else:
        for r in rows:
            C = r["cores"]; print(r["order"], "L0", round(r["L0"]), {k: round((v - r["L0"]) / r["L0"] * 100, 3) for k, v in r.items() if k.startswith("w") and not k.endswith("_wall")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("dir", nargs="?"); ap.add_argument("out", nargs="?")
    ap.add_argument("--orders", default="228,Z80252,44720,232161,282626,54304,9968,IN51,PPJ-QJM-002-100CT"); ap.add_argument("--budget", type=float, default=100)
    ap.add_argument("--cores", type=int, default=4); ap.add_argument("--S", type=float, default=90); ap.add_argument("--polish", type=float, default=10)
    ap.add_argument("--t", type=float, default=40); ap.add_argument("--k", type=int, default=8); a = ap.parse_args()
    if a.cmd == "plans": cmd_plans(a)
    elif a.cmd == "arms": cmd_arms(a)
    elif a.cmd == "profile": a.out = a.dir; cmd_profile(a)
    else: a.out = a.dir; cmd_analyze(a)
