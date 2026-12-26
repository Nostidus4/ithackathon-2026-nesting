"""F11 (#55): crossover of good markers vs more independent runs vs continuing the best marker, at EQUAL core-seconds.

  python experiments/f11_crossover.py OUT.jsonl --mixes 228,Z80252 --reps 3 [--tps 6] [--procs 4] [--smoke]

Per (mix, rep): pool = 6 independent runs of T seconds (T = tps * sets). Then four arms of 6*T core-seconds each, all starting
from the same pool:
  A  : 6 more independent runs, best of (pool + A)
  B1 : 6 runs of T from the warm best marker (different seeds), best of
  B2 : 1 warm run of 6T from the best marker
  C  : 6 crossover children (pair, cut, offset chosen by estimated seam overlap), each run T from a warm start
Every arm result includes the pool best (so no arm is worse than the pool). Only layouts with overlap <= 0.006 mm count.
"""
import sys, json, math, os, time, itertools, argparse, random
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
import numpy as np
from shapely.geometry import Polygon
from shapely import STRtree
from shapely.affinity import translate
from server.core import Order, MarkerRun, build_items, to_placements, max_overlap, rot, length
from server.planner import edge_profile

SAFE = 0.006


def mix_for(o, k):
    """largest-remainder rounding of the order proportions to k sets (deterministic, no per-set tuning)."""
    S = o.sizes; tot = sum(o.order[s] for s in S); raw = [k * o.order[s] / tot for s in S]
    n = [int(math.floor(v)) for v in raw]
    for i in sorted(range(len(S)), key=lambda i: -(raw[i] - n[i]))[: k - sum(n)]: n[i] += 1
    return tuple(n)


# ------------------------------------------------------------------ crossover
def polys_of(items, placed):
    out = []
    for i, deg, tx, ty in placed:
        v = rot(items[int(i)].piece["vertices"], int(round(deg)) % 360)
        out.append([[x + tx, y + ty] for x, y in v])
    return out


def normalise(items, placed):
    """shift so that min x = 0; returns (placed, L)"""
    P = polys_of(items, placed); x0 = min(x for p in P for x, _ in p); L = max(x for p in P for x, _ in p) - x0
    return [(int(i), r, tx - x0, ty) for i, r, tx, ty in placed], L


def turned(placed, L, W):
    return [(i, (r + 180) % 360, L - tx, W - ty) for i, r, tx, ty in placed]


def make_children(items, W, pool, k, rng, can_turn, ncuts=6):
    """pool: list of (L, placed) for the same item list. Returns up to k warm starts [(strip_width, placed, info)].
    Child = pieces of A whose centre is left of a cut + for each item type the missing number of instances taken from B
    (those with the largest centre x), B shifted so that the seam overlap area stays small."""
    W_ = W; demand = {}
    for it_idx, it in enumerate(items): demand[it_idx] = len(it.slots)
    base = []
    for L, pl in pool:
        pl, L2 = normalise(items, pl); base.append((L2, pl))
    cand = []
    for ia, (La, Pa) in enumerate(base):
        ga = [Polygon(p) for p in polys_of(items, Pa)]
        ca = [(g.bounds[0] + g.bounds[2]) / 2 for g in ga]
        cuts = np.quantile(ca, np.linspace(.3, .7, ncuts))
        for ib, (Lb, Pb) in enumerate(base):
            if ia == ib: continue
            for turn in ((False, True) if can_turn else (False,)):
                Pbt = turned(Pb, Lb, W_) if turn else Pb
                polyb = polys_of(items, Pbt); gb = [Polygon(p) for p in polyb]
                cb = [(g.bounds[0] + g.bounds[2]) / 2 for g in gb]
                for c in cuts:
                    left = [j for j in range(len(Pa)) if ca[j] <= c]
                    have = {}
                    for j in left: have[Pa[j][0]] = have.get(Pa[j][0], 0) + 1
                    sel = []
                    for t in demand:
                        need = demand[t] - have.get(t, 0)
                        idx = sorted([j for j in range(len(Pbt)) if Pbt[j][0] == t], key=lambda j: -cb[j])[:need]
                        sel += idx
                    if len(left) + len(sel) != len(Pa): continue
                    lp = [polys_of(items, [Pa[j]])[0] for j in left]; sp = [polyb[j] for j in sel]
                    if not lp or not sp: continue
                    pr = edge_profile(lp, W_, 1); pl_ = edge_profile(sp, W_, -1); s = pr + pl_
                    s = float(np.max(s[np.isfinite(s)], initial=0.0))   # shift of B that removes all overlap (band-wise)
                    gl = [ga[j] for j in left]; tree = STRtree(gl); gs = [gb[j] for j in sel]
                    Lref = max(La, Lb)
                    for frac in (0, .005, .01, .02, .035, .05, .08):
                        sh = s - frac * Lref; ov = 0.0
                        mv = [translate(g, xoff=sh) for g in gs]
                        a_, b_ = tree.query(mv, predicate="intersects")
                        for u, v in zip(a_, b_): ov += mv[u].intersection(gl[v]).area
                        ext = max(max(x for p in lp for x, _ in p), max(x + sh for p in sp for x, _ in p))
                        cand.append((ext + ov / W_, ia, ib, turn, c, left, sel, sh, ext, ov))
    cand.sort(key=lambda t: t[0]); out = []; used = set()
    for sc, ia, ib, turn, c, left, sel, sh, ext, ov in cand:
        if (ia, ib) in used: continue
        used.add((ia, ib)); La, Pa = base[ia]; Lb, Pb = base[ib]; Pbt = turned(Pb, Lb, W_) if turn else Pb
        placed = [Pa[j] for j in left] + [(i, r, tx + sh, ty) for i, r, tx, ty in (Pbt[j] for j in sel)]
        x0 = min(x for p in polys_of(items, placed) for x, _ in p)
        placed = [(i, r, tx - x0 + 0.01, ty) for i, r, tx, ty in placed]
        out.append((ext - x0 + 0.06, placed, {"pair": (ia, ib), "turn": turn, "est_len": ext - x0, "overlap_area": ov, "parents": (La, Lb)}))
        if len(out) >= k: break
    return out


# ------------------------------------------------------------------ runner
def valid_len(o, items, res):
    """(L, placed) if the layout is within tolerance, else None."""
    if not res: return None
    pl = to_placements(items, res[1]); L = length(pl); ov, out = max_overlap(pl, o.W)
    return (L, res[1]) if ov <= SAFE and out <= SAFE else None


def one_run(o, items, T, seed, warm=None, ef=.5):
    r = MarkerRun(o, items, T, seed, 1, ef, warm)
    kill = __import__('threading').Timer(T + 10, r.stop); kill.start()
    try: res = r.run()
    finally: kill.cancel()
    return res


def warm_from(items, L, placed):
    pl, L2 = normalise(items, placed)
    return {"strip_width": L2 + .05, "items": [(i, r, tx + .01, ty) for i, r, tx, ty in pl]}


def validate_arm(raw, mode, n, o, items, placed, S):
    from server.validate import validate
    r = dict(raw); r["order"] = {s: int(v) for s, v in zip(S, n) if v}
    res = {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(items, placed, 1)}
    return validate(r, res, mode, {})["ok"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--mixes", default="228,Z80252,44720,232161,282626,54304,9968,IN51")
    ap.add_argument("--ks", default="4,5,6,3,5,4,6,4"); ap.add_argument("--reps", type=int, default=3); ap.add_argument("--tps", type=float, default=6)
    ap.add_argument("--procs", type=int, default=4); ap.add_argument("--smoke", action="store_true"); ap.add_argument("--mode", default="free")
    a = ap.parse_args(); names = a.mixes.split(","); ks = [int(x) for x in a.ks.split(",")]
    kmap = dict(zip("228,Z80252,44720,232161,282626,54304,9968,IN51".split(","), ks)) if len(ks) == 8 else {}
    ex = ThreadPoolExecutor(a.procs)
    for nm in names:
        raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); k = kmap.get(nm, ks[names.index(nm) % len(ks)])
        n = mix_for(o, k); items = build_items(o, dict(zip(o.sizes, n)), a.mode); T = a.tps * k if not a.smoke else 3
        npool = 6 if not a.smoke else 2
        for rep in range(a.reps):
            t0 = time.time(); sd = 100000 * (rep + 1) + 997 * k
            fut = [ex.submit(one_run, o, items, T, sd + i) for i in range(npool)]
            pool = [v for v in (valid_len(o, items, f.result()) for f in fut) if v]
            if len(pool) < 2: print(nm, rep, "pool too small", flush=True); continue
            pool.sort(key=lambda t: t[0]); best = pool[0]; rec = {"mix": nm, "n": n, "k": k, "rep": rep, "T": T, "pool": [p[0] for p in pool]}
            # arm tasks: (arm, fn)
            tasks = []
            tasks.append(("B2", lambda: one_run(o, items, npool * T, sd + 50, warm_from(items, *best), .4)))
            for i in range(npool): tasks.append(("A", (lambda i=i: one_run(o, items, T, sd + 100 + i))))
            for i in range(npool): tasks.append(("B1", (lambda i=i: one_run(o, items, T, sd + 200 + i, warm_from(items, *best), .4))))
            tc = time.time()
            kids = make_children(items, o.W, pool, npool, random.Random(sd), a.mode != "one_way")
            rec["cross_build_s"] = time.time() - tc; rec["kids"] = [{**kd[2], "pair": list(kd[2]["pair"])} for kd in kids]
            for kd in kids: tasks.append(("C", (lambda kd=kd, i=len(tasks): one_run(o, items, T, sd + 300 + i, {"strip_width": kd[0], "items": kd[1]}, .4))))
            futs = [(arm, ex.submit(fn)) for arm, fn in tasks]; arms = {}; nbad = {}
            for arm, f in futs:
                r = f.result(); v = valid_len(o, items, r)
                if r and not v: nbad[arm] = nbad.get(arm, 0) + 1
                if v: arms.setdefault(arm, []).append(v)
                else: arms.setdefault(arm, [])
            rec["pool_best"] = best[0]; rec["invalid"] = nbad
            for arm, vs in arms.items():
                cand = vs + ([best] if True else []); w = min(cand, key=lambda t: t[0])
                rec[arm + "_runs"] = [v[0] for v in vs]; rec[arm] = w[0]
                rec[arm + "_valid"] = validate_arm(raw, a.mode, n, o, items, w[1], o.sizes)
            rec["wall_s"] = time.time() - t0
            print(json.dumps(rec), flush=True)
            with open(a.out, "a") as fh: fh.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
