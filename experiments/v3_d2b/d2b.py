"""D2b: strong small-piece insertion into a big-only k=2 block with sparrow_lns (pinned engine).
usage: d2b.py SET SEED MODE T [THR]   MODE: A (bigs pinned, strip minimised) | B (all movable warm start)
prints one json line; result layout saved to results/bench/v3_d2b/lay/."""
from __future__ import annotations
import json, os, sys, time, subprocess
import numpy as np
import shapely
from shapely import STRtree
ROOT = "/Users/mac/Documents/ITHackathon"
WT = f"{ROOT}/.claude/worktrees/v3-d2"
sys.path.insert(0, f"{ROOT}/experiments/lns"); sys.path.insert(0, f"{ROOT}/experiments/h3")
import lnslib
from lnslib import load_instance, inst_path, Placement, pl_poly, sub_sparrow_pin
lnslib.BIN2 = os.environ.get('D2B_BIN', lnslib.BIN2)
D2 = f"{WT}/results/bench/v3_d2/blk"
OUT = f"{WT}/results/bench/v3_d2b"
K = 2
_orig = subprocess.run


def patch(T):
    def run(cmd, **kw):
        if isinstance(cmd, list) and cmd and cmd[0] == lnslib.BIN2:
            cmd = list(cmd)
            cmd[cmd.index("-e") + 1] = str(int(T * 0.5)); cmd[cmd.index("-c") + 1] = str(int(T) - int(T * 0.5))
        return _orig(cmd, **kw)
    lnslib.subprocess.run = run


def area(inst, t):
    v = inst.pieces[t].polygon; x, y = v[:, 0], v[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def load_big(inst, s, seed, thr):
    ak = sum(t.quantity * area(inst, t.index) for t in inst.pieces)
    kept = [t.index for t in inst.pieces if area(inst, t.index) / ak >= thr / 100]
    small = [t.index for t in inst.pieces if t.index not in kept]
    for t2 in (thr, 1, 3, 8):
        k2 = f"v3d2_{s}_t{t2}_k2_T40_s{seed}"
        if os.path.exists(f"{D2}/blocks/{k2}.json"): break
    bl = json.load(open(f"{D2}/blocks/{k2}.json"))
    big = [Placement(int(r[0]), kept[int(r[1])], float(r[2]), float(r[3]), float(r[4])) for r in bl]
    off = json.load(open(f"{D2}/official/{k2}.json"))["placements"]
    for p, o in zip(big, off):   # sanity: mapping reproduces official vertices
        g = pl_poly(inst, p); h = shapely.Polygon(o["vertices"])
        assert g.symmetric_difference(h).area < 1e-3 * h.area + 1.0, (s, k2)
    return big, small, kept, k2


def verify(inst, pls, wid):
    P = [pl_poly(inst, p) for p in pls]
    mn = 1e9
    tr = STRtree(P); ii, jj = tr.query(P, predicate="dwithin", distance=1.5)
    for u, v in zip(ii, jj):
        if u < v: mn = min(mn, P[u].distance(P[v]))
    bd = [q.bounds for q in P]
    ok_in = all(b[0] >= -1e-6 and b[1] >= -1e-6 and b[3] <= inst.W + 1e-6 for b in bd)
    xmax = max(b[2] for b in bd)
    return dict(min_gap=mn if mn < 1e8 else None, inside=ok_in, xmax=xmax, ok=(mn >= 1.0 - 1e-6 and ok_in))


def main():
    s, seed, mode, T = sys.argv[1], int(sys.argv[2]), sys.argv[3], float(sys.argv[4])
    thr = float(sys.argv[5]) if len(sys.argv) > 5 else 3.0
    thr = int(thr) if thr == int(thr) else thr
    inst = load_instance(inst_path(s))
    patch(T)
    big, small, kept, k2 = load_big(inst, s, seed, thr)
    w_big = max(pl_poly(inst, p).bounds[2] for p in big)
    extra = [t for t in small for _ in range(K * inst.pieces[t].quantity)]
    wd = f"{ROOT}/results/bench/v3_d2b_tmp/{s}_{mode}_s{seed}_t{thr}"
    t0 = time.time()
    if mode == "A":
        res = sub_sparrow_pin(inst, big, [], [], T, wd, seed=seed, extra=extra, workers=2)
    else:
        res = sub_sparrow_pin(inst, [], big, [], T, wd, seed=seed, extra=extra, workers=2)
    wall = time.time() - t0
    r = dict(set=s, seed=seed, mode=mode, T=T, thr=thr, w_big=w_big, n_small=len(extra), wall=wall)
    if res[0] is None:
        r.update(ok=False, err=str(res[2])[:200]); print(json.dumps(r)); return
    new = res[0]
    allp = (list(big) + list(new)) if mode == "A" else list(new)
    if len(allp) != len(big) + len(extra):
        r.update(ok=False, err=f"count {len(allp)}"); print(json.dumps(r)); return
    v = verify(inst, allp, None)
    r.update(ok=v["ok"], width=v["xmax"], min_gap=v["min_gap"], sp_width=res[2]["width_out"])
    os.makedirs(f"{OUT}/lay", exist_ok=True)
    json.dump([[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in allp], open(f"{OUT}/lay/{s}_{mode}_s{seed}_t{thr}.json", "w"))
    print(json.dumps(r))


if __name__ == "__main__":
    main()
