"""Constructive floor: baselines/nfp_blf on the k=2 block (quantities x2, strip 1600 x 1500, target 1 block).
usage: PYTHONPATH=src:. python multisolver_nfp.py OUT.jsonl SET T [cfg=solve name]"""
import json, sys, os, time
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/src"); sys.path.insert(0, "/Users/mac/Documents/ITHackathon")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from nesting.instance import instance_from_dict
from nesting.solution import materialise
from baselines.nfp_blf import solver as S
from multisolver_geom import check, TRAIN
out, s, T = sys.argv[1], sys.argv[2], float(sys.argv[3])
cfg = sys.argv[4] if len(sys.argv) > 4 else "R4"
d = json.load(open(f"{TRAIN}/{s}.json"))
for p in d["pieces"]: p["quantity"] *= 2
d["L"] = 1600.0
inst = instance_from_dict(d, s)
solve = S.make_solver(angles=cfg)
t0 = time.time(); sol = solve(inst, T, 0)
row = {"solver": "nfp_blf", "set": s, "cfg": cfg, "T": T, "wall": time.time() - t0, "n_sets": sol.n_sets}
if sol.n_sets >= 1:
    polys = [(inst.pieces[p.type_index].id, materialise(inst, p)) for p in sol.placements if p.set_id == sol.placements[0].set_id]
    row.update(check(polys, s, 2))
else:
    row.update(valid=False, width=None, errs=["no complete block"])
open(out, "a").write(json.dumps(row) + "\n"); print(json.dumps(row))
