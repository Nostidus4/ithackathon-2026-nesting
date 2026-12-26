"""F56 (issue #128): do temporarily filled concavities help the search? Marker-level paired comparison.

  python experiments/f56_shape.py run OUT.jsonl --variants V1,V2,V3 --seconds 60 --seeds 1,2 [--orders A,B] [--shard i/n] [--par 1]
  python experiments/f56_shape.py analyze OUT.jsonl [OUT2.jsonl ...] [--variant V1]

Arm "plain" = the present fresh job (PairRun when the order has interlocking pairs, F36; else MarkerRun, explore .5).
Arm "shape" = the same, but the free compression runs on a chain of shapes P0 (closing with radius r0) -> P1 -> ... -> exact polygon.
Closed shape = the piece plus every pocket of its convex hull with an area up to a share q of the piece (q per stage, e.g. .08 -> .03 -> 0). The plan was a
morphological closing, but buffer(r).buffer(-r) adds < 1 % even at r = 600 mm: the armholes are wide and shallow. The closed shape contains the exact one and keeps its coordinates, so
the layout of one stage is a valid warm start of the next, and the result is always checked on the exact polygons.
For an order with pairs, the first stage (pairs nested as one item, the share `split` of the time) is the same as in the plain arm and the chain replaces only the free
compression that follows. Without pairs, the chain starts from nothing on the closed shapes.
All arms of one unit run at the same time, one engine thread each.
"""
import argparse, json, math, os, random, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import numpy as np, shapely
from shapely.geometry import Polygon, box
from server import pairs
from server.core import Item, MarkerRun, Order, build_items, max_overlap, to_placements, length
from server.pairs import PairRun, cluster, open_up, _Col
from server.planner import CFG

# variant: (largest pocket filled, as share of the piece area, per stage; the last 0 = exact piece; share of the time of each stage)
VARIANTS = {"V1": ((.08, .03, 0), (.4, .3, .3)),
            "V2": ((.05, .02, 0), (.3, .3, .4)),
            "V3": ((.04, 0), (.5, .5)),
            "V4": ((.12, .05, 0), (.25, .25, .5))}
TOL = .006
NOPLAIN = False


def load(name):
    return Order.parse(json.load(open(os.path.join(ROOT, "data", name + ".json"))), name)


def multi_orders():
    return sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, "data")) if f.endswith(".json") and not f.startswith("dev3"))


def mixes(o):
    """Three fixed mixes: 3 sets in the proportions of the order, 4 sets drawn from them (seeded by the name), 7 sets in the proportions."""
    S = o.sizes; tot = sum(o.order[s] for s in S); out = []
    def prop(k):
        q = {s: k * o.order[s] / tot for s in S}; n = {s: int(q[s]) for s in S}
        for s in sorted(S, key=lambda s: -(q[s] - n[s]))[:k - sum(n.values())]: n[s] += 1
        return n
    rng = random.Random(sum(map(ord, o.name))); n = {s: 0 for s in S}
    for _ in range(4): n[rng.choices(S, [o.order[s] for s in S])[0]] += 1
    for k, m in ((3, prop(3)), (4, n), (7, prop(7))): out.append(tuple(m[s] for s in S))
    return out


_CLOSED = {}


def close(v, q):
    """The piece with every pocket of its convex hull (hull minus piece, one connected part each) whose area is at most the share q of the piece area filled
    in. q = 0: the piece itself. A closing by buffer(r).buffer(-r) (mitre or round, r up to 600 mm) adds under 1 % to the large pieces, because their
    concavities are wide and shallow, so the pockets are filled instead. The result contains the piece and keeps its coordinates; it is one polygon."""
    key = (id(v), q)
    if key in _CLOSED: return _CLOSED[key]
    res = v
    try:
        p = Polygon(v)
        if p.is_valid and q > 0:
            pk = [g for g in getattr(p.convex_hull.difference(p), "geoms", [p.convex_hull.difference(p)]) if g.geom_type == "Polygon" and 0 < g.area <= q * p.area]
            if pk:
                g = p.union(shapely.union_all(pk).buffer(.01, join_style="mitre"))
                if g.geom_type == "Polygon":
                    g = Polygon(g.exterior).simplify(.02, preserve_topology=True).union(p)
                    if g.geom_type == "Polygon":
                        g = Polygon(g.exterior)
                        if g.is_valid and g.contains(p.buffer(-1e-6)): res = [list(c) for c in g.exterior.coords[:-1]]
    except Exception: res = v
    _CLOSED[key] = res
    return res


def closed_items(items, r):
    if r <= 0: return items
    return [Item(it.size, {**it.piece, "vertices": close(it.piece["vertices"], r)}, it.angles, it.slots) for it in items]


class Pl:
    """What PairRun needs from the planner."""
    def __init__(self, o): self.o = o; self.S = o.sizes
    def items(self, n, fl): return build_items(self.o, dict(zip(self.S, n)), "free", None, None)
    def shifted(self, c, dx=.01):
        it = self.items(c.n, c.flips); x0 = min(x for q in to_placements(it, c.placed, shift=False) for x, _ in q["vertices"])
        return [(int(i), r, x - x0 + dx, y) for i, r, x, y in c.placed]


class ShapeRun(PairRun):
    """PairRun whose free compression is a chain of shapes. Without pairs the chain is the whole job."""
    def __init__(self, pl, n, fl, seconds, seed, tab, share, gmin, split, radii, shares):
        super().__init__(pl, n, fl, seconds, seed, tab, share, gmin, split); self.radii, self.shares = radii, shares; self.stages = []

    def exact_len(self, items, placed):
        pl = to_placements(items, placed); ov, out = max_overlap(pl, self.pl.o.W)
        return (length(pl), bool(max(ov, out) <= TOL)) if pl else (1e18, False)

    def chain(self, items, start, left):
        """start = layout (original frame) or None; left = seconds for the whole chain."""
        n, fl = self.n, self.fl; tot = sum(self.shares); t0 = time.time(); cur = start; best = None
        for k, (r, sh) in enumerate(zip(self.radii, self.shares)):
            if self.stopped: break
            sec = left * sh / tot if k < len(self.radii) - 1 else max(.3, left - (time.time() - t0))
            its = closed_items(items, r)
            if cur is None: res = self.stage(its, sec, .5)
            else:
                warm = {"strip_width": cur[0] + .3, "items": self.pl.shifted(_Col(n, fl, cur[1]))}; res = self.stage(its, sec, .2, warm)
            if not res: continue
            L, ok = self.exact_len(items, res[1]); self.stages.append((r, res[0], round(L, 3), ok))
            cur = res                                    # a layout valid for the closed shape is valid for the exact one
            if ok and (best is None or L < best[0]): best = (L, res[1])
        return best

    def run(self):
        t0 = time.time(); items = self.pl.items(self.n, self.fl)
        try:
            start = None
            if self.tab:
                its, back, used = cluster(self.pl.o, items, self.tab, random.Random(self.seed), self.share, self.gmin); self.used = used
                if used:
                    a = self.stage(its, self.T * self.split, .6)
                    if a and not self.stopped:
                        first = open_up(a[1], back)
                        if self.check(items, first): start = (a[0], first)
            if start is None: self.used = 0
            best = self.chain(items, start, self.T - (time.time() - t0))
            if best: return best
        except Exception as e: self.err = "shape: " + repr(e)
        return None


def arm_run(kind, pl, n, T, seed, tab, variant=None):
    items = pl.items(n, None); sh = CFG
    if kind == "plain":
        run = PairRun(pl, n, (), T, seed, tab, CFG["pair_frac"], CFG["pair_gmin"], CFG["pair_split"]) if tab else MarkerRun(pl.o, items, T, seed, 1, .5)
    else:
        radii, shares = VARIANTS[variant]; run = ShapeRun(pl, n, (), T, seed, tab, CFG["pair_frac"], CFG["pair_gmin"], CFG["pair_split"], radii, shares)
    kill = threading.Timer(T + 8, run.stop); kill.start(); t0 = time.time()
    try: res = run.run()
    finally: kill.cancel()
    rec = {"arm": kind if kind == "plain" else variant, "secs": round(time.time() - t0, 1), "err": (getattr(run, "err", "") or "")[:120], "pairs": getattr(run, "used", 0)}
    if res is None: return {**rec, "L": None, "ok": False}
    L, ok = (lambda pl_: (length(pl_), max(max_overlap(pl_, pl.o.W)) <= TOL))(to_placements(items, res[1]))
    rec.update(L=round(L, 3), ok=bool(ok))
    if kind != "plain": rec["stages"] = run.stages
    return rec


def unit(job, tabs, T, variants):
    name, mix, seed = job; o = load(name); pl = Pl(o); tab = tabs[name]; out = {}
    arms = (["plain"] if not NOPLAIN else []) + list(variants); res = {}
    def go(a): res[a] = arm_run("plain" if a == "plain" else "shape", pl, mix, T, seed * 7919 % 100003, tab, None if a == "plain" else a)
    ts = [threading.Thread(target=go, args=(a,)) for a in arms]; [t.start() for t in ts]; [t.join() for t in ts]
    return {"order": name, "mix": list(mix), "seed": seed, "T": T, "haspairs": bool(tab), "arms": res}


def make_tab(name):
    o = load(name); t = pairs.table(o, CFG["pair_secs"]); return name, {k: v for k, v in t.items() if v[0] > CFG["pair_gmin"]}


def cmd_run(a):
    names = a.orders.split(",") if a.orders else multi_orders(); seeds = [int(x) for x in a.seeds.split(",")]
    jobs = [(nm, m, s) for s in seeds for nm in names for m in mixes(load(nm))]
    i, n = (int(x) for x in a.shard.split("/")); jobs = jobs[i::n]
    print("jobs", len(jobs), flush=True); t0 = time.time()
    with ThreadPoolExecutor(4) as ex: tabs = dict(ex.map(make_tab, sorted({j[0] for j in jobs})))      # the pair table once per order (threads: shapely releases the GIL)
    print("tables", {k: len(v) for k, v in tabs.items()}, round(time.time() - t0), "s", flush=True)
    lock = threading.Lock(); variants = a.variants.split(",") if a.variants else []
    def one(j):
        r = unit(j, tabs, a.seconds, variants)
        with lock: open(a.out, "a").write(json.dumps(r, default=float) + "\n"); print(j, {k: (v["L"], v["ok"]) for k, v in r["arms"].items()}, flush=True)
    with ThreadPoolExecutor(a.par) as ex: list(ex.map(one, jobs))


def boot(x, B=4000, seed=1):
    r = np.random.default_rng(seed); x = np.asarray(x); m = [r.choice(x, len(x)).mean() for _ in range(B)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def cmd_analyze(a):
    R = [json.loads(l) for f in a.files for l in open(f)]; vs = sorted({k for r in R for k in r["arms"] if k != "plain"})
    for v in ([a.variant] if a.variant else vs):
        per = {}; bad = {"plain": 0, v: 0}; n = 0
        for r in R:
            if v not in r["arms"]: continue
            p, s = r["arms"]["plain"], r["arms"][v]
            for k, x in (("plain", p), (v, s)): bad[k] += (not x["ok"])
            if p["ok"] and s["ok"]: per.setdefault(r["order"], []).append(1 - s["L"] / p["L"]); n += 1
        if not per: continue
        print(f"\n== {v}  units {n}  invalid plain {bad['plain']} shape {bad[v]}")
        for o in sorted(per): print(f"  {o:28s} n={len(per[o]):2d} mean gain {100 * np.mean(per[o]):+.2f} %   (min {100 * min(per[o]):+.2f}, max {100 * max(per[o]):+.2f})")
        m = [np.mean(per[o]) for o in sorted(per)]; lo, hi = boot(m)
        print(f"  mean over orders {100 * np.mean(m):+.3f} %  95 % [{100 * lo:+.3f}, {100 * hi:+.3f}]   units mean {100 * np.mean(sum(per.values(), [])):+.3f} %")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="op")
    r = sp.add_parser("run"); r.add_argument("out"); r.add_argument("--variants", default=""); r.add_argument("--seconds", type=float, default=60); r.add_argument("--seeds", default="1")
    r.add_argument("--orders"); r.add_argument("--shard", default="0/1"); r.add_argument("--par", type=int, default=1); r.add_argument("--noplain", action="store_true")
    z = sp.add_parser("analyze"); z.add_argument("files", nargs="+"); z.add_argument("--variant")
    a = ap.parse_args(); NOPLAIN = getattr(a, "noplain", False); cmd_run(a) if a.op == "run" else cmd_analyze(a)
