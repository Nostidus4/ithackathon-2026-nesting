"""H3f: targeted block runs.  run_block(inst,k,T,seed,wd,workers, init=(Solution,sp_width) or None, e_frac)"""
import sys, os, json, time, subprocess, shutil
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3f")
from lib import *
SIMD = f"{ROOT}/external/sparrow_s1/target_simd/release/sparrow"

def run_block(inst, k, T, seed, wd, workers, init=None, e=None, c=None):
    os.makedirs(wd, exist_ok=True)
    d = to_sparrow(inst, k); d["strip_height"] -= 2 * YS
    if init is not None:
        sol, spw = init
        d["solution"] = {"strip_width": float(spw),
                         "layout": {"container_id": 0, "placed_items": to_sparrow_placed(inst, sol), "density": 0.5},
                         "density": 0.5, "run_time_sec": 0}
    inp = f"{wd}/input.json"; json.dump(d, open(inp, "w"))
    outd = f"{wd}/output"; shutil.rmtree(outd, ignore_errors=True)
    if e is None: e = T // 2
    if c is None: c = T - e
    t0 = time.time()
    p = subprocess.run([SIMD, "-i", inp, "-e", str(e), "-c", str(c), "--workers", str(workers), "-s", str(seed)],
                       cwd=wd, capture_output=True, text=True)
    wall = time.time() - t0
    outp = f"{outd}/final_{d['name']}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        return None, dict(ok=False, wall=wall, err=p.stderr[-400:] + p.stdout[-300:])
    out = json.load(open(outp))
    sol, xmax = from_sparrow(inst, k, out)
    sol = Solution([Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty + YS) for q in sol.placements])
    x0, x1 = xrange_(inst, sol)
    return shifted(sol, -x0), dict(ok=True, wall=wall, width=x1 - x0, sp_width=out["solution"]["strip_width"])
