"""F20 (#80): is a marker's utilisation limited by the solver or by the pieces? Instances with a known answer, changed data, convergence.

  python experiments/f20_limit.py orders OUT.json --names 228,9968 --k 1,1,1,1            real orders as instances
  python experiments/f20_limit.py plant BASE.jsonl ORDERS.json OUT.json --spec own:92,cut:95  fill gaps of the best BASE layout, so a layout of length L is known
  python experiments/f20_limit.py vary ORDERS.json OUT.json                                  changed data (part B)
  python experiments/f20_limit.py report OUT.jsonl ...
  python experiments/f20_limit.py solve INST.json OUT.jsonl --seeds 0,1 --T 240 [--starts fresh,big,full] [--only substr] [--procs 4]

An instance = {key, name, W, items: [{size, id, vertices, count, kind: orig|fill, angles}], L_known, planted}. `solve` with start "fresh" never
reads `planted`; "big" keeps only the poses of the large pieces and scatters the others at random; "full" starts from the whole known layout
(checks that the engine can represent it). Every solve ends with the sequential LP of server/polish.py, and every layout is checked with the
geometry functions of server/validate.py. Lengths in mm, T in core-seconds of engine time.
"""
import sys, os, json, math, time, argparse, random, heapq, itertools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from concurrent.futures import ProcessPoolExecutor, as_completed
from types import SimpleNamespace
import numpy as np, shapely
from shapely.geometry import Polygon, box, LineString
from shapely.ops import unary_union, split
from server.core import Order, MarkerRun, Item, build_items, area
from server import polish, validate as V

def grot(v, deg):
    if deg == 0: return [[x, y] for x, y in v]
    if deg == 180: return [[-x, -y] for x, y in v]
    a = math.radians(deg); c, s = math.cos(a), math.sin(a); return [[x * c - y * s, x * s + y * c] for x, y in v]
polish.rot = grot                                                   # same as core.rot for 0/180, plus other angles (part B, rotation)

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data")
MINW = 15.0                                                         # narrowest filler (mm)
CLR = 1.0                                                           # clearance around fillers (mm): the engine rounds outlines outwards (0.1 % of the piece area) and could not hold a tighter layout


# ---------------------------------------------------------------- instances
def order(nm): return Order.parse(json.load(open(f"{DATA}/{nm}.json")), nm)

def real(nm, n, key=None):
    o = order(nm); its = build_items(o, dict(zip(o.sizes, n)), "free")
    return {"key": key or f"{nm}/k{sum(n)}", "name": nm, "W": o.W, "n": list(n), "L_known": None, "planted": None,
            "items": [{"size": i.size, "id": i.piece["id"], "vertices": i.piece["vertices"], "count": len(i.slots), "kind": "orig", "angles": [0.0, 180.0]} for i in its]}

def items_of(I): return [Item(i["size"], {"id": i["id"], "vertices": i["vertices"]}, i["angles"], [1] * i["count"]) for i in I["items"]]
def tot_area(I, kind=None): return sum(area(i["vertices"]) * i["count"] for i in I["items"] if kind is None or i["kind"] == kind)

def large_types(I, share=.8):
    """indices of the item types that make up `share` of the original area, largest pieces first"""
    T = sorted((k for k, i in enumerate(I["items"]) if i["kind"] == "orig"), key=lambda k: -area(I["items"][k]["vertices"])); tot = tot_area(I, "orig"); s = 0; out = []
    for k in T:
        if s >= share * tot: break
        out.append(k); s += area(I["items"][k]["vertices"]) * I["items"][k]["count"]
    return set(out)

def check(I, placed):
    """(length, overlap depth, outside) with validate.py's geometry; also checks the piece counts"""
    its = items_of(I); P = polish._polys(its, placed); x0 = min(p.bounds[0] for p in P); L = max(p.bounds[2] for p in P) - x0
    cnt = {}
    for p in placed: cnt[int(p[0])] = cnt.get(int(p[0]), 0) + 1
    assert cnt == {k: i["count"] for k, i in enumerate(I["items"])}, "piece counts"
    ov = max([d for *_, d, ok in V._marker_overlaps([V._to_polygon(np.array(p.exterior.coords)[:-1]) for p in P])] or [0.0])
    return L, ov, max(max(-p.bounds[1], p.bounds[3] - I["W"]) for p in P)


# ---------------------------------------------------------------- fillers
def pieces_in(comp, cat, rng, step=5.0, cap=6000):
    """first catalogue shape (sorted by area, largest first) that fits into comp: (index, polygon, pose) or None"""
    shapely.prepare(comp); bx = comp.bounds
    for ci, c in enumerate(cat):
        if c["area"] > comp.area: continue
        core = comp.buffer(-c["inr"] * .98)
        if core.is_empty: continue
        st = step
        for deg in ((0, 180) if c["sym"] is False else (0,)):
            v = np.array(grot(c["v"], deg)); ctr = np.array(grot([c["ctr"]], deg)[0]); w = np.ptp(v[:, 0]); h = np.ptp(v[:, 1])
            if w > bx[2] - bx[0] or h > bx[3] - bx[1]: continue
            b = core.bounds; nx, ny = int((b[2] - b[0]) / st) + 1, int((b[3] - b[1]) / st) + 1
            if nx * ny > cap: s = math.sqrt(nx * ny / cap); nx, ny = int(nx / s) + 1, int(ny / s) + 1
            X, Y = np.meshgrid(np.linspace(b[0], b[2], nx), np.linspace(b[1], b[3], ny)); X, Y = X.ravel(), Y.ravel()
            m = shapely.contains_xy(core, X, Y); X, Y = X[m], Y[m]
            if not len(X): continue
            t = np.stack([X, Y], 1) - ctr
            # cheap test on the vertices first, then the full polygon
            ok = np.ones(len(t), bool)
            for q in v[:: max(1, len(v) // 8)]: ok[ok] = shapely.contains_xy(comp, t[ok, 0] + q[0], t[ok, 1] + q[1])
            t = t[ok]
            if not len(t): continue
            g = shapely.polygons(t[:, None, :] + v[None]); ok = shapely.contains(comp, g); t = t[ok]; g = g[ok]
            if not len(t): continue
            i = int(np.argmin(shapely.distance(shapely.centroid(g), comp.exterior)))      # push it against the border, so that the rest of the gap stays usable
            return ci, g[i], (deg, float(t[i][0]), float(t[i][1]))
    return None

def inradius(p):
    lo, hi = 0.0, 1e3
    for _ in range(30):
        m = (lo + hi) / 2
        if p.buffer(-m).is_empty: hi = m
        else: lo = m
    return lo

def shape(id_, v, sym):
    p = Polygon(v); r = inradius(p); c = p.buffer(-r * .98); c = (c if not c.is_empty else p).representative_point(); return {"id": id_, "v": [list(map(float, q)) for q in v], "area": p.area, "inr": r, "ctr": [c.x, c.y], "sym": sym}

def cat_own(I, scales):
    """the order's own small pieces (outside the large 80 % and below 160 cm2), at the given scales; not narrower than MINW"""
    big = large_types(I); out = []
    for k, it in enumerate(I["items"]):
        if it["kind"] != "orig" or k in big or area(it["vertices"]) > 16000: continue
        for s in scales:
            c = shape(f"f_{it['size']}_{it['id']}_{int(s * 100)}", [[x * s, y * s] for x, y in it["vertices"]], False)
            if 2 * c["inr"] >= MINW: out.append(c)
    return sorted(out, key=lambda c: -c["area"])

def cat_rect():
    D = (15, 20, 25, 30, 40, 50, 65, 80, 100, 130, 170, 220); out = []
    for a in D:
        for b in D:
            if a <= b <= 8 * a:
                for deg in range(0, 180, 15):
                    if a == b and deg >= 90: continue
                    out.append(shape(f"r_{a}x{b}_{deg}", grot([[0, 0], [b, 0], [b, a], [0, a]], deg), True))
    return sorted(out, key=lambda c: -c["area"])

_cuts = {}
def polys(g): return [p for p in shapely.get_parts(g) if p.geom_type == "Polygon" and p.area > 0]

def cut_shapes(gap, rng, tol=.4):
    """gap regions at least MINW wide, split at narrow places into simple (nearly convex) parts, outlines simplified inwards"""
    todo = [p for g in polys(gap) for p in polys(g.buffer(-MINW / 2).buffer(MINW / 2, quad_segs=3).simplify(tol).buffer(-tol - .02, join_style=2))]; out = []   # simplified first: fewer vertices to split
    while todo:
        p = todo.pop(); p = Polygon(p.exterior) if not p.interiors else p
        mr = p.minimum_rotated_rectangle; e = [LineString(mr.exterior.coords[i:i + 2]).length for i in (0, 1)] if mr.geom_type == "Polygon" else [1, 1]
        if not p.interiors and p.area / p.convex_hull.area >= .88 and max(e) / max(min(e), 1e-9) <= 8: out.append(p); continue
        b = p.bounds; best = None; D = math.hypot(b[2] - b[0], b[3] - b[1])
        for _ in range(40):
            x, y = rng.uniform(b[0], b[2]), rng.uniform(b[1], b[3])
            if not p.contains(shapely.Point(x, y)): continue
            for a in range(0, 180, 30):
                c, s = math.cos(math.radians(a)) * D, math.sin(math.radians(a)) * D; ln = LineString([(x - c, y - s), (x + c, y + s)])
                parts = polys(split(p, ln)); f = min(q.area for q in parts) / p.area
                if len(parts) < 2 or f < .1 and not p.interiors: continue
                sc = ln.intersection(p).length / math.sqrt(p.area) - .3 * f + (sum(q.convex_hull.area for q in parts) / p.area - 1)
                if best is None or sc < best[0]: best = (sc, parts)
        if best is None: out.append(p) if not p.interiors else None; continue
        todo += [r for q in best[1] for r in polys(q.buffer(-MINW / 2).buffer(MINW / 2, quad_segs=3))]
    res = []
    for p in out:
        for q in polys(p.intersection(gap.buffer(-.02))):
            q = Polygon(q.exterior).simplify(.01)
            if gap.contains(q) and 2 * inradius(q) >= MINW - 2 * tol - .1 and q.area >= MINW * MINW: res.append(q)
    return sorted(res, key=lambda p: -p.area)

def plant(I, L, placed, kind, target, seed=0):
    """adds fillers until utilisation `target` (or no room). The known layout has the same length L. Returns the new instance (pieces only + the known layout apart)."""
    rng = random.Random(seed); its = items_of(I); P = polish._polys(its, placed); x0 = min(p.bounds[0] for p in P); placed = [(int(i), float(d), x - x0, y) for i, d, x, y in placed]
    P = polish._polys(its, placed); T = L * I["W"]; A = sum(p.area for p in P); goal = target / 100 * T - A
    gap = box(0, 0, L, I["W"]).difference(unary_union([p.buffer(CLR) for p in P])); new = {}; pl = []; got = 0.0
    def add(id_, v, pose):
        if id_ not in new: new[id_] = {"size": "S", "id": id_, "vertices": v, "count": 0, "kind": "fill", "angles": [0.0, 180.0]}
        new[id_]["count"] += 1; pl.append((id_, *pose))
    if kind == "none": pass                                         # control: the real marker, its best known layout as reference
    elif kind == "cut":
        S = _cuts.get((I['key'], L)) or _cuts.setdefault((I['key'], L), cut_shapes(gap, rng))
        for k, q in enumerate(S):
            if got >= goal: break
            c = q.representative_point(); v = [[round(x - c.x, 3), round(y - c.y, 3)] for x, y in q.exterior.coords[:-1]]; add(f"c_{k}", v, (0.0, c.x, c.y)); got += q.area
    else:
        cat = cat_rect() if kind == "rect" else cat_own(I, (1.0,) if kind == "own1" else (1.0, .85, .7, .55, .4)); comps = [c for c in polys(gap) for c in polys(c.buffer(-MINW / 2 + .5).buffer(MINW / 2 - .5))]
        heap = []                                                   # largest filler first over all gaps, so that the number of extra pieces stays low
        def push(c, lo=0):
            r = pieces_in(c, cat[lo:], rng)
            if r: heapq.heappush(heap, (lo + r[0], next(tick), c, r))
        tick = itertools.count()
        for c in comps: push(c)
        while heap and got < goal:
            k, _, c, r = heapq.heappop(heap)
            if cat[k]["area"] > goal - got + 400:                   # too large for the rest of the goal: next smaller shape
                lo = next((i for i in range(k + 1, len(cat)) if cat[i]["area"] <= goal - got + 400), None)
                if lo is not None: push(c, lo)
                continue
            add(cat[k]["id"], cat[k]["v"], r[2]); got += cat[k]["area"]
            for q in polys(c.difference(r[1].buffer(CLR)).buffer(-MINW / 2 + .5).buffer(MINW / 2 - .5)):
                if q.area > 200: push(q, k)
    ids = list(new); J = dict(I, items=I["items"] + [new[k] for k in ids], L_known=L, planted=placed + [(len(I["items"]) + ids.index(k), d, x, y) for k, d, x, y in pl])
    Lc, ov, out = check(J, J["planted"]); J["util"] = 100 * tot_area(J) / (Lc * I["W"]); J["L_known"] = Lc; J["planted_check"] = [ov, out]
    J["key"] = f"{I['key']}/{kind}{target}"; J["fill"] = {"n": len(pl), "types": len(ids), "area_share": got / T, "util_base": 100 * A / T, "mean_cm2": got / 100 / max(1, len(pl))}
    assert ov <= .01 and out <= .01 and Lc <= L + .01, (ov, out, Lc, L); return J


# ---------------------------------------------------------------- part B: same solver, other data
def vary(nm, base_n=(1, 1, 1, 1)):
    o = order(nm); B = real(nm, base_n); big = large_types(B); out = [B]
    def mk(tag, f=None, **kw):
        J = json.loads(json.dumps(B)); J.update(kw); J["key"] = f"{B['key']}/{tag}"
        if f: J["items"] = [x for x in (f(k, i) for k, i in enumerate(J["items"])) if x]
        J["area_orig"] = tot_area(B) if tag in ("hull", "close") else None; out.append(J)
    mk("hull", lambda k, i: dict(i, vertices=[list(c) for c in Polygon(i["vertices"]).convex_hull.exterior.coords[:-1]]) if k in big else i)
    mk("nosmall", lambda k, i: i if k in big else None)
    mk("small2", lambda k, i: i if k in big else dict(i, count=2 * i["count"]))
    mk("w110", W=o.W * 1.1); mk("w150", W=o.W * 1.5)
    mk("rot15", lambda k, i: dict(i, angles=[float(a) for a in range(0, 360, 15)]))
    m = len(o.sizes)
    for k in (1, 2, 8, 12):
        n = [0] * m
        if k == 1: n[min(1, m - 1)] = 1
        elif k == 2: n[min(1, m - 1)] += 1; n[min(2, m - 1)] += 1
        else: n = [k // m] * m
        out.append(real(nm, n, f"{B['key']}/sets{k}"))
    return out


# ---------------------------------------------------------------- solving
def start(I, mode, seed, slack=1.02):
    if mode == "fresh": return None
    L = I["L_known"]; pl = I["planted"]
    if mode == "full": return {"strip_width": L + .1, "items": [[i, d, x + .02, y] for i, d, x, y in pl]}
    rng = random.Random(seed); big = large_types(I); w = L * slack; out = []
    for i, d, x, y in pl:
        if i in big: out.append([i, d, x * (1 + (slack - 1) * .999), y]); continue
        a = rng.choice([0, 180]); v = np.array(grot(I["items"][i]["vertices"], a)); lo, hi = v.min(0), v.max(0)
        out.append([i, float(a), rng.uniform(.01 - lo[0], w - hi[0] - .01), rng.uniform(.01 - lo[1], I["W"] - hi[1] - .01)])
    return {"strip_width": w, "items": out}

def staged(I, seed, T, share):
    """without any known layout: solve without the smallest pieces (`share` % of the area) for 70 % of the time, scatter those pieces over the result; the caller spends the rest on the whole set"""
    its = I["items"]; tot = tot_area(I); tiny, s = [], 0.0
    for k in sorted(range(len(its)), key=lambda k: area(its[k]["vertices"])):
        s += area(its[k]["vertices"]) * its[k]["count"]
        if s > share / 100 * tot: break
        tiny.append(k)
    keep = [k for k in range(len(its)) if k not in tiny]; b = MarkerRun(SimpleNamespace(W=I["W"]), [items_of(I)[k] for k in keep], .7 * T, 1000 + seed, 1, .5).run()
    w = max(b[0], tot / I["W"] / .93) + .1; rng = random.Random(seed); out = [[keep[int(i)], float(d), x, y] for i, d, x, y in b[1]]
    for k in tiny:
        for _ in range(its[k]["count"]):
            a = rng.choice([0, 180]); v = np.array(grot(its[k]["vertices"], a)); lo, hi = v.min(0), v.max(0)
            out.append([k, float(a), rng.uniform(.01 - lo[0], w - hi[0] - .01), rng.uniform(.01 - lo[1], I["W"] - hi[1] - .01)])
    return {"strip_width": w, "items": out}

def filled(I, seed, T, share):
    """like staged(), but the small pieces go into gaps where they really fit, largest first; the others stand in columns behind the marker, so the start has no overlap"""
    its = I["items"]; tot = tot_area(I); small, s = [], 0.0; rng = random.Random(seed)
    for k in sorted(range(len(its)), key=lambda k: area(its[k]["vertices"])):
        s += area(its[k]["vertices"]) * its[k]["count"]
        if s > share / 100 * tot: break
        small.append(k)
    keep = [k for k in range(len(its)) if k not in small]; b = MarkerRun(SimpleNamespace(W=I["W"]), [items_of(I)[k] for k in keep], .7 * T, 1000 + seed, 1, .5).run()
    out = [[keep[int(i)], float(round(d)), x, y] for i, d, x, y in b[1]]; P = polish._polys(items_of(I), out); L = max(p.bounds[2] for p in P)
    gap = box(0, 0, L, I["W"]).difference(unary_union([p.buffer(.3) for p in P])); rest = []
    for k in sorted(small, key=lambda k: -area(its[k]["vertices"])):
        c = [shape(str(k), its[k]["vertices"], False)]
        for _ in range(its[k]["count"]):
            r = None
            for q in sorted(polys(gap), key=lambda q: q.area):
                r = pieces_in(q, c, rng)
                if r: out.append([k, float(r[2][0]), r[2][1], r[2][2]]); gap = gap.difference(r[1].buffer(.3)); break
            if not r: rest.append(k)
    x, y, w = L + .5, .1, 0.0                                       # columns behind the marker
    for k in rest:
        v = np.array(its[k]["vertices"]); lo, hi = v.min(0), v.max(0); h = hi[1] - lo[1]
        if y + h > I["W"] - .1: x += w + .5; y = .1; w = 0.0
        out.append([k, 0.0, x - lo[0], y - lo[1]]); y += h + .5; w = max(w, hi[0] - lo[0])
    return {"strip_width": max(L, x + w if rest else L) + .1, "items": out}, len(rest), sum(its[k]["count"] for k in small)

def pin(I, seed, T, shrink=.6):
    """pure filling test: the large pieces of the known layout never move, all others start in the gaps where they fit (largest first) or in columns behind the marker.
    The fixed pieces are `shrink` mm smaller all round, because the engine rounds outlines outwards and would see touching pieces as overlapping. That helps the solver a little.
    Engine length only: the LP step would move the large pieces."""
    big = large_types(I); its = I["items"]; rng = random.Random(seed); L = I["L_known"]; J = dict(I, items=[dict(i) for i in its]); t0 = time.time()
    for k in big: J["items"][k]["vertices"] = [list(c) for c in max(polys(Polygon(its[k]["vertices"]).buffer(-shrink, join_style=2)), key=lambda q: q.area).exterior.coords[:-1]]
    out = [[i, d, x, y] for i, d, x, y in I["planted"] if i in big]; gap = box(0, 0, L, I["W"]).difference(unary_union([p.buffer(.3) for p in polish._polys(items_of(I), out)])); rest = []
    for k in sorted((k for k in range(len(its)) if k not in big), key=lambda k: -area(its[k]["vertices"])):
        c = [shape(str(k), its[k]["vertices"], False)]; left = its[k]["count"]
        while left:
            r = next(((q, r) for q in sorted(polys(gap), key=lambda q: rng.random()) if (r := pieces_in(q, c, rng))), None)
            if not r: break
            r = r[1]; out.append([k, float(r[2][0]), r[2][1], r[2][2]]); gap = gap.difference(r[1].buffer(.3)); left -= 1
        rest += [k] * left
    x, y, w = L + .5, .1, 0.0
    for k in rest:
        v = np.array(its[k]["vertices"]); lo, hi = v.min(0), v.max(0); h = hi[1] - lo[1]
        if y + h > I["W"] - .1: x += w + .5; y = .1; w = 0.0
        out.append([k, 0.0, x - lo[0], y - lo[1]]); y += h + .5; w = max(w, hi[0] - lo[0])
    w0 = (x + w if rest else L) + .1; r = MarkerRun(SimpleNamespace(W=I["W"]), items_of(J), T, 1000 + seed, 1, .5, {"strip_width": w0, "items": out}, pinned=sorted(big)); b = r.run()
    rec = {"key": I["key"], "name": I["name"], "seed": seed, "T": T, "start": "pin", "W": I["W"], "n_pieces": sum(i["count"] for i in its), "area": tot_area(I), "area_orig": None, "L_known": L, "util_known": I.get("util"), "L_start": w0, "left_over": [len(rest)]}
    if not b: return dict(rec, error=r.err[-300:])
    pl = [(int(i), float(round(d)) % 360, x, y) for i, d, x, y in b[1]]
    mv = max(min(abs(p[2] - q[2]) + abs(p[3] - q[3]) for q in out if q[0] == p[0] and q[1] % 360 == p[1]) for p in pl if p[0] in big)   # must be ~0
    _, ov, outs = check(J, pl); Le = max(p.bounds[2] for p in polish._polys(items_of(I), pl))
    return dict(rec, L_engine=Le, L=Le, overlap=ov, outside=outs, valid=bool(ov <= .01 and outs <= .01), util=100 * rec["area"] / (Le * I["W"]), moved=mv, t_engine=round(r.trace[-1][0], 1), wall=round(time.time() - t0, 1), placed=pl)

def solve(I, seed, T, mode, slack=1.02):
    if mode == "pin": return pin(I, seed, T)
    two = mode.startswith(("staged", "fill")); note = None
    if mode.startswith("fill"): t0 = time.time(); warm, *note = filled(I, seed, T, float(mode[4:])); return finish(I, seed, T, mode, warm, t0, two, note)
    return finish(I, seed, T, mode, None, time.time(), two, note, slack)

def finish(I, seed, T, mode, warm, t0, two, note, slack=1.02):
    warm = warm or (staged(I, seed, T, float(mode[6:])) if mode.startswith("staged") else start(I, mode, seed, slack)); J = {k: v for k, v in I.items() if k not in ("planted", "L_known")}; its = items_of(J)
    rec = {"key": I["key"], "name": I["name"], "seed": seed, "T": T, "start": mode, "W": I["W"], "n_pieces": sum(i["count"] for i in I["items"]), "area": tot_area(I), "area_orig": I.get("area_orig"),
           "L_known": I.get("L_known"), "util_known": I.get("util"), "left_over": note,  "fill": I.get("fill")}
    r = MarkerRun(SimpleNamespace(W=I["W"]), its, .3 * T if two else T, 1000 + seed, 1, .5, warm); b = r.run()
    if not b: return dict(rec, error=r.err[-300:])
    x0 = min(p.bounds[0] for p in polish._polys(its, b[1])); pl = [(int(i), float(round(d)), x - x0, y) for i, d, x, y in b[1]]; Le, ov, out = check(J, pl)
    pl2, L2, _ = polish.slp(its, pl, I["W"], 30); L2, ov2, out2 = check(J, pl2)
    if ov2 > .01 or out2 > .01: L2, ov2, out2, pl2 = Le, ov, out, pl
    return dict(rec, L_engine=Le, L=L2, overlap=ov2, outside=out2, valid=bool(ov2 <= .01 and out2 <= .01), util=100 * rec["area"] / (L2 * I["W"]), trace=[(round(t, 1), round(w, 1)) for t, w in r.trace[:: max(1, len(r.trace) // 40)]],
                t_engine=round(r.trace[-1][0], 1), wall=round(time.time() - t0, 1), placed=[[i, d, round(x, 6), round(y, 6)] for i, d, x, y in pl2])


# ---------------------------------------------------------------- structure
def contacts(I, placed, d=8.0):
    """multiset of neighbouring large pieces: (type, type, same direction?), within d mm along at least 60 mm of outline"""
    big = large_types(I); its = items_of(I); P = polish._polys(its, placed); idx = [k for k, p in enumerate(placed) if int(p[0]) in big]; out = {}
    lab = lambda k: f"{I['items'][int(placed[k][0])]['size']}:{I['items'][int(placed[k][0])]['id']}"
    for a, b in itertools.combinations(idx, 2):
        if P[a].distance(P[b]) > d or P[a].buffer(d).intersection(P[b].exterior).length < 60: continue
        key = (*sorted((lab(a), lab(b))), placed[a][1] == placed[b][1]); out[key] = out.get(key, 0) + 1
    return out

def similar(a, b):
    k = set(a) | set(b); u = sum(max(a.get(x, 0), b.get(x, 0)) for x in k); return sum(min(a.get(x, 0), b.get(x, 0)) for x in k) / u if u else 0.0


def report(files):
    """per instance, start and time: utilisation reached, and how much longer than the known layout (%); then the mean over orders with a 95 % t interval"""
    from scipy.stats import t as tdist
    R = [json.loads(l) for f in files for l in open(f)]; bad = [r for r in R if not r.get("valid")]; R = list({(r["key"], r["start"], r["T"], r["seed"]): r for r in reversed(R) if r.get("valid")}.values()); G = {}   # a repeated run counts once (the first)
    for r in R: G.setdefault((r["key"], r["start"], r["T"]), []).append(r)
    print(f"{len(R)} valid runs, {len(bad)} failed: {[(r['key'], r['seed'], r['start'], str(r.get('error'))[-60:]) for r in bad][:8]}"); pool = {}
    for k in sorted(G):
        g = G[k]; u = [r["util"] for r in g]; line = f"{k[0]:26s} {k[1]:5s} T{k[2]:<6.0f} n{len(g)} pcs {g[0]['n_pieces']:4d} util mean {np.mean(u):.2f} best {max(u):.2f}"
        if g[0]["area_orig"]: line += f" (original area: {np.mean([100 * r['area_orig'] / (r['L'] * r['W']) for r in g]):.2f})"
        if g[0]["L_known"]:
            e = [100 * (r["L"] / r["L_known"] - 1) for r in g]; line += f" | known {g[0]['util_known']:.2f} longer by mean {np.mean(e):+.2f}% best {min(e):+.2f}%"
            pool.setdefault((k[0].split("/", 2)[2], k[1], k[2]), []).append((np.mean(e), min(e), g[0]["util_known"] - np.mean(u)))
        print(line)
    for k, v in sorted(pool.items()):
        x = np.array(v); n = len(x); h = tdist.ppf(.975, n - 1) * x[:, 0].std(ddof=1) / math.sqrt(n) if n > 1 else float("nan")
        print(f"over {n} orders {k}: longer by {x[:, 0].mean():+.2f}% [{x[:, 0].mean() - h:+.2f}; {x[:, 0].mean() + h:+.2f}], best seed {x[:, 1].mean():+.2f}%, {x[:, 2].mean():.2f} points of utilisation")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("op"); ap.add_argument("files", nargs="+"); ap.add_argument("--names", default="228,9968,V3207-BLUE,232161,Z80252"); ap.add_argument("--k", default="1,1,1,1")
    ap.add_argument("--spec", default="none:0,own1:99,own:90,cut:92,cut:95"); ap.add_argument("--seeds", default="0"); ap.add_argument("--T", default="240"); ap.add_argument("--starts", default="fresh")
    ap.add_argument("--only", default=""); ap.add_argument("--procs", type=int, default=4); ap.add_argument("--per-piece", type=float, default=0, help="T = this many seconds per piece instead of --T"); a = ap.parse_args(); F = a.files
    if a.op == "report": report(F)
    elif a.op == "orders": json.dump([real(n, [int(x) for x in a.k.split(",")]) for n in a.names.split(",")], open(F[0], "w"))
    elif a.op == "vary": json.dump([J for n in a.names.split(",") for J in vary(n)], open(F[0], "w"))
    elif a.op == "plant":
        R = [json.loads(l) for l in open(F[0])]; out = []
        for I in json.load(open(F[1])):
            c = [r for r in R if r["key"] == I["key"] and r.get("valid")]
            if not c: continue
            b = min(c, key=lambda r: r["L"])
            for s in a.spec.split(","):
                kd, t = s.split(":"); J = plant(I, b["L"], b["placed"], kd, float(t)); J["key"] = f"{I['key']}/{kd}{t}"; out.append(J)
                print(J["key"], f"L {J['L_known']:.1f} util {J['fill']['util_base']:.2f} -> {J['util']:.2f}", {k: round(v, 3) for k, v in J["fill"].items()}, [round(x, 4) for x in J["planted_check"]], flush=True)
        json.dump(out, open(F[2], "w"))
    elif a.op == "solve":
        S = [I for I in json.load(open(F[0])) if not a.only or any(x in I["key"] for x in a.only.split(","))]
        jobs = [(I, s, a.per_piece * sum(i["count"] for i in I["items"]) if a.per_piece else T, m) for s in map(int, a.seeds.split(",")) for T in map(float, a.T.split(",")) for m in a.starts.split(",") for I in S]
        done = {(r["key"], r["seed"], r["T"], r["start"]) for r in map(json.loads, open(F[1]))} if os.path.exists(F[1]) else set()
        with ProcessPoolExecutor(a.procs) as ex, open(F[1], "a") as out:
            fs = {ex.submit(solve, *j): j for j in jobs if (j[0]["key"], j[1], j[2], j[3]) not in done}
            for f in as_completed(fs):
                try: r = f.result()
                except Exception as e: j = fs[f]; r = {"key": j[0]["key"], "seed": j[1], "T": j[2], "start": j[3], "error": repr(e)}
                out.write(json.dumps(r) + "\n"); out.flush()
                print(r["key"], r["seed"], r["T"], r["start"], r.get("error") or f"L {r['L_engine']:.1f} -> {r['L']:.1f} util {r['util']:.2f} known {r['L_known']} ov {r['overlap']:.4f} wall {r['wall']}", flush=True)


if __name__ == "__main__": main()
