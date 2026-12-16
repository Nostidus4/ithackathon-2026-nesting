"""Seed analysis kas vs sparrow on a set list, from one or two seed run dirs (runs.jsonl [+ postcheck.jsonl]).
usage: analyze_fresh150_seeds.py [--dirs D0,D1] [--sets fresh150|mini_30] [--T 100] [--mode rep|raw] [--boot 10000]
Default dirs: results/bench/compare_fresh150 (seed 0), results/bench/compare_fresh150_s1 (seed 1); mode rep = n=0 if postcheck says still oracle-invalid.
Reports per solver: seed-to-seed n difference distribution, 2-seed mean n/UB; paired kas-sparrow delta on seed-averaged n/UB (bootstrap CI over
instances); W/T/L per seed (by n). With a single dir only the per-seed parts are printed. Test on A0 data: --dirs results/bench/compare --sets mini_30"""
import json, os, csv, sys
import numpy as np
ROOT = "/Users/mac/Documents/ITHackathon"
a = sys.argv[1:]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
dirs = [d if d.startswith("/") else f"{ROOT}/{d}" for d in opt("--dirs", "results/bench/compare_fresh150,results/bench/compare_fresh150_s1").split(",")]
SETN = opt("--sets", "fresh150"); T = int(opt("--T", "100")); MODE = opt("--mode", "rep"); B = int(opt("--boot", "10000"))
SETS = json.load(open(f"{ROOT}/results/dataset_analysis/fresh150.json"))["sets"] if SETN == "fresh150" else json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))[SETN]
UB = {r["set"]: int(r["ub_area"]) for r in csv.DictReader(open(f"{ROOT}/results/dataset_analysis/sets.csv"))}
def load(p):
    d = {}
    if os.path.exists(p):
        for l in open(p):
            if l.strip(): r = json.loads(l); d[(r["solver"], r["T"], r["set"])] = r
    return d
rng = np.random.default_rng(0)
def boot(x):
    x = np.asarray(x, float)
    if len(x) == 0: return (float("nan"),) * 3
    m = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
    return x.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)
R = []
for d in dirs:
    runs, pc = load(f"{d}/runs.jsonl"), load(f"{d}/postcheck.jsonl")
    def nf(k, runs=runs, pc=pc):
        n = runs[k]["n"]
        if MODE == "rep" and n > 0 and k in pc and not pc[k]["oracle_valid_after"]: return 0
        return n
    R.append((runs, nf))
ns = len(R)
ss = [s for s in SETS if all((sv, T, s) in r[0] for r in R for sv in ("kas", "sparrow"))]
print(f"# seed analysis kas vs sparrow, {SETN}, T={T}, mode={MODE}, seeds={ns} ({', '.join(os.path.relpath(d, ROOT) for d in dirs)}); instances complete in all seeds: {len(ss)}/{len(SETS)}")
if not ss: sys.exit("no instances")
ub = np.array([UB[s] for s in ss], float)
N = {sv: np.array([[r[1]((sv, T, s)) for s in ss] for r in R], float) for sv in ("kas", "sparrow")}   # [seed, inst]
for sv in ("kas", "sparrow"):
    print(f"\n## {sv}")
    for i in range(ns): print(f"seed {i}: sum n {int(N[sv][i].sum())}  mean n/UB {(N[sv][i]/ub).mean():.4f}")
    if ns >= 2:
        d = N[sv][1] - N[sv][0]; ad = np.abs(d)
        vals, cnt = np.unique(d.astype(int), return_counts=True)
        print(f"seed-to-seed n diff (s1-s0): mean {d.mean():+.3f}  sd {d.std(ddof=1):.3f}  mean|d| {ad.mean():.3f}  max|d| {int(ad.max())}  identical {int((d==0).sum())}/{len(d)}")
        print("  distribution: " + ", ".join(f"{v:+d}:{c}" for v, c in zip(vals, cnt)))
        print(f"  corr(s0,s1) of n/UB across instances: {np.corrcoef(N[sv][0]/ub, N[sv][1]/ub)[0,1]:.4f}")
    mn = N[sv].mean(0)
    print(f"{ns}-seed mean n/UB: {(mn/ub).mean():.4f}")
print("\n## paired kas - sparrow (seed-averaged n per instance)")
dk = (N["kas"].mean(0) - N["sparrow"].mean(0)) / ub; m, lo, hi = boot(dk)
print(f"delta n/UB: {m:+.4f}  95% bootstrap CI [{lo:+.4f}, {hi:+.4f}]  ({B} resamples over {len(ss)} instances)")
print(f"delta n (seed-avg, absolute) mean {(N['kas'].mean(0)-N['sparrow'].mean(0)).mean():+.3f}")
print("\n## W/T/L per seed (kas>sparrow / = / kas<sparrow, by n)")
for i in range(ns):
    dn = N["kas"][i] - N["sparrow"][i]; mi, lo, hi = boot(dn / ub)
    print(f"seed {i}: {int((dn>0).sum())}/{int((dn==0).sum())}/{int((dn<0).sum())}   delta n/UB {mi:+.4f} CI [{lo:+.4f}, {hi:+.4f}]")
