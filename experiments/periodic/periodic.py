"""P1: periodic-boundary block optimisation via pinned copies (fixed-point) with external/sparrow_lns.
usage: periodic.py <set> [--k 1|2|auto] [--budget 60] [--tit 5] [--reach 300] [--tag dev]
Loop: B (block, min x=0, rigid period P=period(B)); pinned = B-P, B+P (pieces within reach of the wall); movable=B;
sparrow pinned compress (-e 1 -c tit) -> B'; accept if exact rigid period(B') < best.  Logs (elapsed, bestP) per iteration."""
from __future__ import annotations
import argparse, json, os, sys, time
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3d")
from h3d import *            # lnslib (sub_sparrow_pin, pl_poly), h3lib helpers, assign_kits
from h3lib import period, polys, shifted, xrange_
import h3lib

import inspect, lnslib
_src = inspect.getsource(lnslib.sub_sparrow_pin).replace("def sub_sparrow_pin(inst, left, mid, right, tlim, wd,", "def sub_sparrow_pin_e(inst, left, mid, right, tlim, wd, expl=1,")
_src = _src.replace('"-e", "1", "-c", str(max(1, int(tlim) - 1))', '"-e", str(int(expl)), "-c", str(max(1, int(tlim) - int(expl)))')
assert "expl)), " in _src
exec(_src, lnslib.__dict__)
sub_sparrow_pin_e = lnslib.sub_sparrow_pin_e

OUTD = f"{ROOT}/results/bench/periodic"
X0 = 330.0


def load_block(s, k, T=80, S=2):
    best = None
    for sd in range(S):
        fn = f"{ROOT}/results/bench/h3e/blocks/{s}_k{k}_T{T}_s{sd}.json"
        pl = json.load(open(fn))
        sol = Solution([Placement(*p) for p in pl])
        x0, x1 = xrange_(load_instance(inst_path(s)), sol)
        if best is None or x1 - x0 < best[0]:
            best = (x1 - x0, sol, sd)
    w, sol, sd = best
    inst = load_instance(inst_path(s))
    x0, _ = xrange_(inst, sol)
    return shifted(sol, -x0), w, sd


def rigid_period(inst, sol):
    P, x0, x1 = period(inst, sol)
    return P, x1 - x0


def one_iter(inst, B, P, tit, wd, seed, reach, Pt=None, expl=1):
    Pt = P if Pt is None else Pt   # copies are placed at Pt (< P => start with overlap, sparrow must separate)
    pls = list(B.placements)
    bb = [pl_poly(inst, p).bounds for p in pls]
    X0 = Pt + 5.0   # full pinned copies (reach ignored): a truncated copy leaves empty space that movable pieces escape into
    L = [Placement(0, p.type_index, p.theta, p.tx - Pt + X0, p.ty) for p in pls]
    R = [Placement(0, p.type_index, p.theta, p.tx + Pt + X0, p.ty) for p in pls]
    M = [Placement(0, p.type_index, p.theta, p.tx + X0, p.ty) for p in pls]
    res = sub_sparrow_pin_e(inst, L, M, R, tit, wd, expl=expl, seed=seed)
    if res[0] is None:
        return None, res
    new, wall, info = res
    new = [Placement(0, p.type_index, p.theta, p.tx - (Pt + 5.0), p.ty) for p in new]
    if len(new) != len(pls):
        return None, res
    # pieces that escaped into holes of a pinned copy are mapped back into the cell (copy = B -/+ P)
    wB = max(b[2] for b in bb)
    Pn = Pt + info["dr"]
    nesc = 0
    fixed = []
    for p in new:
        cx = pl_poly(inst, p).centroid.x
        if cx < 0:
            p = Placement(0, p.type_index, p.theta, p.tx + Pt, p.ty); nesc += 1
        elif cx > wB:
            p = Placement(0, p.type_index, p.theta, p.tx - Pn, p.ty); nesc += 1
        fixed.append(p)
    new = assign_kits(inst, fixed, 0)
    info["nesc"] = nesc
    sol = Solution(new)
    x0, _ = xrange_(inst, sol)
    sol = fix_y(inst, shifted(sol, -x0))
    return sol, dict(wall=wall, **info)


def exact_ok(inst, B, P):
    """block + copies at +-P pairwise >= GAP (exact shapely distances) and block fits height."""
    from shapely import STRtree
    ps = polys(inst, B)
    allp = ps + polys(inst, B, P) + polys(inst, B, -P)
    ids = list(range(len(ps)))
    tr = STRtree(allp)
    ii, jj = tr.query(allp, predicate="dwithin", distance=GAP + 0.0003)
    mg = 1e9
    for u, v in zip(ii, jj):
        if u < v and (u < len(ps) or v < len(ps)):
            mg = min(mg, allp[u].distance(allp[v]))
    ys = [q.bounds for q in ps]
    fits = min(b[1] for b in ys) >= 0 and max(b[3] for b in ys) <= inst.W
    return mg, fits


def run(s, k, budget, tit, reach, tag, seed0=0):
    inst = load_instance(inst_path(s))
    B, w, sd = load_block(s, k)
    P0, w0 = rigid_period(inst, B)
    wd = f"{OUTD}/{tag}/{s}_k{k}"
    os.makedirs(wd, exist_ok=True)
    T0 = time.time()
    best = dict(P=P0, B=B, w=w0)
    snap20 = dict(best)
    log = dict(set=s, k=k, w=w0, P_rigid=P0, seed_block=sd, iters=[])
    it = 0
    while time.time() - T0 + tit + 2 < budget:
        cur = best
        new, info = one_iter(inst, cur["B"], cur["P"], tit, f"{wd}/it", seed0 + it, reach)
        rec = dict(it=it, t=round(time.time() - T0, 1))
        if new is None:
            rec["fail"] = str(info)[:200]
        else:
            Pn, wn = rigid_period(inst, new)
            mg, fits = exact_ok(inst, new, Pn)
            rec.update(Pn=Pn, wn=wn, mg=mg, fits=fits, dr=info.get("dr"), nesc=info.get("nesc"))
            if fits and mg >= GAP and Pn < best["P"] - 1e-6:
                best = dict(P=Pn, B=new, w=wn); rec["accepted"] = True
        rec["bestP"] = best["P"]
        if time.time() - T0 <= 20.5:
            snap20 = dict(best)
        log["iters"].append(rec)
        print(json.dumps(rec), flush=True)
        it += 1
    log["best_P20"] = snap20["P"]; log["best_w20"] = snap20["w"]
    log["best_P"] = best["P"]; log["best_w"] = best["w"]; log["time"] = time.time() - T0
    mg, fits = exact_ok(inst, best["B"], best["P"])
    log["final_mg"] = mg; log["final_fits"] = fits
    json.dump(dict(log=log, block=[[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in best["B"].placements]),
              open(f"{OUTD}/{tag}/{s}_k{k}.json", "w"))
    return log, dict(t20=snap20, t60=best)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("set"); ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--budget", type=float, default=60); ap.add_argument("--tit", type=float, default=5)
    ap.add_argument("--reach", type=float, default=300); ap.add_argument("--tag", default="dev")
    a = ap.parse_args()
    lg, _ = run(a.set, a.k, a.budget, a.tit, a.reach, a.tag)
    print("RESULT", lg["set"], lg["k"], "w=%.2f Prigid=%.2f Pbest=%.2f ratio=%.4f" % (lg["w"], lg["P_rigid"], lg["best_P"], lg["best_P"] / lg["w"]))
