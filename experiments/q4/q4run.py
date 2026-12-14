"""Q4 block runs. usage: q4run.py --workers W [--kinds fresh34,hier]  (run P copies in parallel; claims via O_EXCL).
fresh: k in {3,4}, T=80 (40/40), seed 0.   hier: k=2 init = H3e b1 (k1,T40,s0) + rot180 copy, warm compress T=40 (e=0,c=40)."""
import sys, os, json, time, subprocess, shutil, argparse
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3f")
from wrun import *
OUTQ = f"{ROOT}/results/bench/q4"


def jobs(kinds):
    J = []
    if "fresh34" in kinds:
        for k in (3, 4):
            for s in SETS:
                J.append((s, "fresh", k, 80, 0))
    if "hier" in kinds:
        for s in SETS:
            J.append((s, "hier", 2, 80, 0))
    return J


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--kinds", default="fresh34,hier")
    a = ap.parse_args()
    os.makedirs(f"{OUTQ}/claims", exist_ok=True)
    os.makedirs(f"{OUTQ}/blocks", exist_ok=True)
    for (s, kind, k, T, sd) in jobs(a.kinds.split(",")):
        key = f"{s}_{kind}_k{k}_T{T}_s{sd}"
        try:
            os.close(os.open(f"{OUTQ}/claims/{key}", os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            continue
        inst = load_instance(inst_path(s))
        wd = f"{OUTQ}/tmp/{key}"
        up = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
        init = None; e = None; c = None
        if kind == "hier":
            sol1, _, w1 = load_blocks(s, inst, [(1, 40, 0)])["k1T40s0"]
            s1r = rot180(inst, sol1)
            off = h3.pair_offset(inst, sol1, s1r)
            two = Solution(sol1.placements + shifted(s1r, off, 1).placements)
            x0, x1 = xrange_(inst, two)
            init = (two, x1 - x0 + 2 * SEP + 0.5); e = 0; c = 40
        sol, info = run_block(inst, k, T, sd, wd, a.workers, init=init, e=e, c=c)
        r = dict(set=s, kind=kind, k=k, T=T, seed=sd, workers=a.workers, uptime=up, **info)
        if sol is not None:
            json.dump([[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in sol.placements], open(f"{OUTQ}/blocks/{key}.json", "w"))
        shutil.rmtree(wd, ignore_errors=True)
        open(f"{OUTQ}/q4.jsonl", "a").write(json.dumps(r) + "\n")
        print(json.dumps(r), flush=True)
