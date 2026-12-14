"""E1: job-level vs worker-level parallelism at 8 threads. Groups run J concurrent sparrow procs (--workers w), T=40 (20/20)."""
import sys, os, json, time, subprocess, shutil, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
from h3lib import *
SIMD = f"{ROOT}/external/sparrow_s1/target_simd/release/sparrow"
OUT = f"{ROOT}/results/bench/e1"
SETS = ["set_000096", "set_000033", "set_000537", "set_000070", "set_000853", "set_000824"]
CFGS = [(8, 1), (4, 2), (2, 4)]
T = 40; REPS = 3
done = set()
if os.path.exists(f"{OUT}/e1.jsonl"):
    for l in open(f"{OUT}/e1.jsonl"):
        d = json.loads(l); done.add((d["set"], d["k"], d["J"], d["rep"]))

def evals_total(log):
    tot = 0.0
    for m in re.finditer(r"evals/s: ([\d.]+) K.*?total ([\d.]+)s", open(log).read()):
        tot += float(m.group(1)) * 1e3 * float(m.group(2))
    return tot

def one(inst, name, inp, wd, w, seed):
    os.makedirs(wd, exist_ok=True)
    p = subprocess.run([SIMD, "-i", inp, "-e", str(T // 2), "-c", str(T - T // 2), "--workers", str(w), "-s", str(seed)], cwd=wd, capture_output=True, text=True)
    outp = f"{wd}/output/final_{name}.json"
    if p.returncode or not os.path.exists(outp): return dict(ok=False)
    out = json.load(open(outp))
    ev = evals_total(f"{wd}/output/log.txt") if os.path.exists(f"{wd}/output/log.txt") else None
    sol, _ = from_sparrow(inst, K[0], out)
    sol = Solution([Placement(q.set_id, q.type_index, q.theta, q.tx, q.ty + YS) for q in sol.placements])
    x0, x1 = xrange_(inst, sol)
    res = dict(ok=True, width=x1 - x0, sp_width=out["solution"]["strip_width"], evals=ev, seed=seed)
    json.dump([[q.set_id, q.type_index, q.theta, q.tx - x0, q.ty] for q in sol.placements], open(f"{wd}/blk.json", "w"))
    shutil.rmtree(f"{wd}/output", ignore_errors=True)
    return res

K = [1]
for rep in range(REPS):
    for s in SETS:
        inst = load_instance(inst_path(s))
        for k in (1, 2):
            K[0] = k
            d = to_sparrow(inst, k); d["strip_height"] -= 2 * YS
            gdir = f"{OUT}/tmp/{s}_k{k}"; os.makedirs(gdir, exist_ok=True)
            inp = f"{gdir}/input.json"; json.dump(d, open(inp, "w"))
            for (J, w) in CFGS:
                if (s, k, J, rep) in done: continue
                up0 = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
                t0 = time.time()
                with ThreadPoolExecutor(J) as ex:
                    futs = [ex.submit(one, inst, d["name"], inp, f"{gdir}/r{rep}_J{J}_j{j}", w, 100000 * rep + 1000 * J + j) for j in range(J)]
                    res = [f.result() for f in futs]
                wall = time.time() - t0
                rec = dict(set=s, k=k, J=J, w=w, rep=rep, uptime=up0, wall=wall, jobs=res)
                with open(f"{OUT}/e1.jsonl", "a") as f: f.write(json.dumps(rec) + "\n")
                ws = [r["width"] / k for r in res if r["ok"]]
                print(s, k, J, w, rep, f"wall {wall:.1f} best {min(ws):.1f} | {up0}", flush=True)
