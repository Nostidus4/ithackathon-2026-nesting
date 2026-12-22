"""Step B driver (V3-D3): periodic fixed-point compression from a given block file, equal-compute comparison.
usage: stepB.py <set> <k> <variant warm|early> <block.json> <budget_s> <tit> <tag>
Block file = blk output (blocks/<key>.json, h3e format).  Reuses experiments/periodic/periodic.py (one_iter, exact_ok).
Appends one json row to results/bench/v3_d3/stepB_<tag>.jsonl: P_rigid0, best P, w_in (width of start block)."""
import sys, json, time, os
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/periodic")
from periodic import *   # one_iter, exact_ok, rigid_period, OUTD, Solution, Placement, load_instance, inst_path, xrange_, shifted, GAP
ROOT_ = "/Users/mac/Documents/ITHackathon"
s, k, variant, blkf, budget, tit, tag = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5]), float(sys.argv[6]), sys.argv[7]
inst = load_instance(inst_path(s))
sol = Solution([Placement(*p) for p in json.load(open(blkf))])
x0, x1 = xrange_(inst, sol)
B = shifted(sol, -x0); w_in = x1 - x0
P0, _ = rigid_period(inst, B)
wd = f"{OUTD}/{tag}/{s}_k{k}_{variant}"; os.makedirs(wd, exist_ok=True)
best = dict(P=P0, B=B, w=w_in); T0 = time.time(); it = 0; nacc = 0; log = []
while time.time() - T0 + tit + 2 < budget:
    new, info = one_iter(inst, best["B"], best["P"], tit, f"{wd}/it", it, 300)
    rec = dict(it=it, t=round(time.time() - T0, 1))
    if new is None: rec["fail"] = True
    else:
        Pn, wn = rigid_period(inst, new); mg, fits = exact_ok(inst, new, Pn)
        rec.update(Pn=Pn, wn=wn, mg=mg, fits=bool(fits))
        if fits and mg >= GAP and Pn < best["P"] - 1e-6:
            best = dict(P=Pn, B=new, w=wn); rec["acc"] = True; nacc += 1
    rec["bestP"] = best["P"]; log.append(rec); print(json.dumps(rec), flush=True); it += 1
mg, fits = exact_ok(inst, best["B"], best["P"])
row = dict(set=s, k=k, variant=variant, UB=inst.UB_area, w_in=w_in, P0=P0, P=best["P"], P_over_win=best["P"] / w_in,
           P0_over_win=P0 / w_in, final_mg=mg, final_fits=bool(fits), iters=it, accepted=nacc, spent=time.time() - T0,
           uptime=os.popen("uptime").read().strip(), blk=blkf)
json.dump(dict(row=row, log=log, block=[[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in best["B"].placements]), open(f"{wd}/res.json", "w"))
open(f"{ROOT_}/results/bench/v3_d3/stepB_{tag}.jsonl", "a").write(json.dumps(row) + "\n")
print("ROW", json.dumps(row))
