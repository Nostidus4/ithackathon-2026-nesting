"""Baseline for M5 DoD(a): run the sparrow CLI binary (external/sparrow_s1, native build) with the H3e protocol.
usage: cli_baseline.py OUT.jsonl --sets s1,s2 --k 1,2 --seeds 0,1,2 --t 20 --workers 2 --jobs 4
Width = xmax-xmin in our frame (h3lib.from_sparrow + YS), identical to blkrun.py."""
import sys, os, json, time, subprocess, shutil, argparse
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
from h3lib import *

BIN = f"{ROOT}/external/sparrow_s1/target_native/release/sparrow"


def one(job, T, workers, tmp):
    s, k, sd = job
    inst = load_instance(inst_path(s))
    wd = f"{tmp}/{s}_k{k}_s{sd}"; os.makedirs(wd, exist_ok=True)
    d = to_sparrow(inst, k); d["strip_height"] -= 2 * YS
    json.dump(d, open(f"{wd}/input.json", "w"))
    e = T // 2; c = T - e
    t0 = time.time()
    p = subprocess.run([BIN, "-i", f"{wd}/input.json", "-e", str(e), "-c", str(c), "--workers", str(workers), "-s", str(sd)],
                       cwd=wd, capture_output=True, text=True)
    wall = time.time() - t0
    outp = f"{wd}/output/final_{d['name']}.json"
    if not os.path.exists(outp):
        return dict(set=s, k=k, seed=sd, ok=False, err=p.stderr[-200:])
    out = json.load(open(outp))
    sol, _ = from_sparrow(inst, k, out)
    sol = Solution([Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty + YS) for q in sol.placements])
    x0, x1 = xrange_(inst, sol)
    shutil.rmtree(wd, ignore_errors=True)
    return dict(set=s, k=k, T=T, seed=sd, workers=workers, wall=wall, width=x1 - x0, sp_width=out["solution"]["strip_width"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--sets"); ap.add_argument("--k"); ap.add_argument("--seeds")
    ap.add_argument("--t", type=int); ap.add_argument("--workers", type=int, default=2); ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    jobs = [(s, int(k), int(sd)) for s in a.sets.split(",") for k in a.k.split(",") for sd in a.seeds.split(",")]
    tmp = a.out + ".tmp"
    with ThreadPoolExecutor(a.jobs) as ex, open(a.out, "a") as f:
        for r in ex.map(lambda j: one(j, a.t, a.workers, tmp), jobs):
            f.write(json.dumps(r) + "\n"); f.flush(); print(json.dumps(r), flush=True)
    shutil.rmtree(tmp, ignore_errors=True)
