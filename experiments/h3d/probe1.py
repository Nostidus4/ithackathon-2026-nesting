"""probe: one interlock block, vary time / D. usage probe1.py set k D tb"""
import sys, json
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3d")
from h3d import *
s, k, D, tb = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]); dl = float(sys.argv[5])
inst = load_instance(inst_path(s))
wd = f"{ROOT}/results/bench/h3d_probe/{s}_{k}_{int(D)}_{int(tb)}_{int(dl)}"
r = sp_run(inst, k, 10, wd + "/t", seed=0)
tp = r["sol"].placements; mx = min(pl_poly(inst, q).bounds[0] for q in tp)
tpl = [Placement(q.set_id, q.type_index, q.theta, q.tx - mx, q.ty) for q in tp]
# build 2 rigid-glued blocks: cur = tpl + tpl2 (rigid)
cur0 = list(tpl)
cur, x = append_block(inst, cur0, [Placement(q.set_id + k, q.type_index, q.theta, q.tx, q.ty) for q in tpl])
xm = xmax_of(inst, cur)
res = add_block(inst, cur, k, D, tb, wd + "/b", 0, tpl, dl)
if res is None: print('INFEASIBLE/none'); sys.exit()
nb, nx, info = res
print(s, "tpl w", xmax_of(inst, tpl), "rigid inc", info["rigid_inc"], "sparrow inc", nx - xm, "wall", info["wall"], "npin", info["npin"])
