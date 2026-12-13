"""H3e: block runs.  usage: blkrun.py [--workers 2]   (multiple processes may run concurrently; jobs claimed via O_EXCL files)
Job = (set, k, T, seed): sparrow (simd build) on k kits, expl=T/2 cmpr=T/2 (best_split 60/60), W workers. Records width."""
import sys, os, json, time, subprocess, shutil, argparse
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
from h3lib import *
import h3lib

SIMD = f"{ROOT}/external/sparrow_s1/target_simd/release/sparrow"
OUT = f"{ROOT}/results/bench/h3e"
SETS = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"]


def run_block(inst, k, T, seed, wd, workers):
    os.makedirs(wd, exist_ok=True)
    d = to_sparrow(inst, k)
    d["strip_height"] -= 2 * YS
    inp = f"{wd}/input.json"
    json.dump(d, open(inp, "w"))
    outd = f"{wd}/output"
    shutil.rmtree(outd, ignore_errors=True)
    e = T // 2; c = T - e
    t0 = time.time()
    p = subprocess.run([SIMD, "-i", inp, "-e", str(e), "-c", str(c), "--workers", str(workers), "-s", str(seed)],
                       cwd=wd, capture_output=True, text=True)
    wall = time.time() - t0
    outp = f"{outd}/final_{d['name']}.json"
    if p.returncode != 0 or not os.path.exists(outp):
        return None, dict(ok=False, wall=wall, err=p.stderr[-300:])
    out = json.load(open(outp))
    sol, xmax = from_sparrow(inst, k, out)
    sol = Solution([Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty + YS) for q in sol.placements])
    shutil.rmtree(outd, ignore_errors=True)
    x0, x1 = xrange_(inst, sol)
    sol = shifted(sol, -x0)
    return sol, dict(ok=True, wall=wall, width=x1 - x0, sp_width=out["solution"]["strip_width"])


def jobs():
    J = []
    for T, seeds in [(20, 4), (80, 4), (10, 4), (40, 4)]:
        for s in SETS:
            for sd in range(seeds):
                J.append((s, 1, T, sd))
    for T, seeds in [(80, 2), (20, 2), (40, 2)]:
        for s in SETS:
            for sd in range(seeds):
                J.append((s, 2, T, sd))
    return J


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--maxjobs", type=int, default=10**9)
    a = ap.parse_args()
    os.makedirs(f"{OUT}/claims", exist_ok=True)
    n = 0
    for (s, k, T, sd) in jobs():
        if n >= a.maxjobs: break
        key = f"{s}_k{k}_T{T}_s{sd}"
        try:
            os.close(os.open(f"{OUT}/claims/{key}", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            continue
        n += 1
        inst = load_instance(inst_path(s))
        wd = f"{OUT}/tmp/{key}"
        up = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
        sol, info = run_block(inst, k, T, sd, wd, a.workers)
        rec = dict(set=s, k=k, T=T, seed=sd, workers=a.workers, uptime=up, **info)
        if sol is not None:
            os.makedirs(f"{OUT}/blocks", exist_ok=True)
            json.dump([[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in sol.placements],
                      open(f"{OUT}/blocks/{key}.json", "w"))
        shutil.rmtree(wd, ignore_errors=True)
        with open(f"{OUT}/blocks.jsonl", "a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
