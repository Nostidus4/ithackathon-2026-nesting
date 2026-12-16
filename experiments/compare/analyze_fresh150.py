"""Paired kas vs sparrow on one set list. usage: analyze_fresh150.py [--dir DIR] [--sets fresh150|mini_30] [--T 100]
Default: results/bench/compare_fresh150, fresh150. Test on A0 data: --dir results/bench/compare --sets mini_30"""
import json, os, csv, sys
import numpy as np
ROOT = "/Users/mac/Documents/ITHackathon"
a = sys.argv[1:]
def opt(k, d): return a[a.index(k) + 1] if k in a else d
D = opt("--dir", f"{ROOT}/results/bench/compare_fresh150"); D = D if D.startswith("/") else f"{ROOT}/{D}"
SETN = opt("--sets", "fresh150"); T = int(opt("--T", "100"))
SETS = json.load(open(f"{ROOT}/results/dataset_analysis/fresh150.json"))["sets"] if SETN == "fresh150" else json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))[SETN]
UB = {r["set"]: int(r["ub_area"]) for r in csv.DictReader(open(f"{ROOT}/results/dataset_analysis/sets.csv"))}
def load(p):
    d = {}
    if os.path.exists(p):
        for l in open(p):
            r = json.loads(l); d[(r["solver"], r["T"], r["set"])] = r
    return d
runs, pc = load(f"{D}/runs.jsonl"), load(f"{D}/postcheck.jsonl")
rng = np.random.default_rng(0)

def nfin(k, mode):
    n = runs[k]["n"]
    if mode == "rep" and n > 0 and k in pc and not pc[k]["oracle_valid_after"]: return 0
    return n

def boot(d, B=10000):
    d = np.asarray(d, float)
    if len(d) == 0: return (float("nan"),) * 3
    m = d[rng.integers(0, len(d), (B, len(d)))].mean(1)
    return d.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)

ss = [s for s in SETS if ("kas", T, s) in runs and ("sparrow", T, s) in runs]
print(f"# kas vs sparrow, {SETN}, T={T}s, dir={os.path.relpath(D, ROOT)}; paired instances {len(ss)}/{len(SETS)}")
if not ss: sys.exit("no paired instances")
ub = np.array([UB[s] for s in ss], float)
for k in ss:
    assert runs[("kas", T, k)]["UB"] == UB[k], k

def inv(sv):
    ks = [(sv, T, s) for s in ss]
    return dict(no_feasible_or_crash=sum(runs[k].get("status") in ("no_feasible", "unsupported", "crash") for k in ks),
                n_zero=sum(runs[k]["n"] == 0 for k in ks),
                exact_invalid=sum(1 for k in ks if k in pc and not pc[k]["exact_valid"] and runs[k]["n"] > 0),
                oracle_flagged=sum(1 for k in ks if k in pc and pc[k]["exact_valid"] and not pc[k]["oracle_valid"]),
                repaired_ok=sum(1 for k in ks if k in pc and pc[k]["repaired"]),
                still_invalid_after_repair=sum(1 for k in ks if k in pc and runs[k]["n"] > 0 and not pc[k]["oracle_valid_after"]),
                postchecked=sum(1 for k in ks if k in pc),
                wall_mean=float(np.mean([runs[k]["wall"] for k in ks])), wall_max=float(max(runs[k]["wall"] for k in ks)))

for mode, title in (("raw", "raw (exact-valid n)"), ("rep", "after oracle repair (n=0 if still oracle-invalid)")):
    if mode == "rep" and not pc: continue
    nk = np.array([nfin(("kas", T, s), mode) for s in ss], float); ns = np.array([nfin(("sparrow", T, s), mode) for s in ss], float)
    d = nk / ub - ns / ub; m, lo, hi = boot(d); dn = nk - ns
    print(f"\n## {title}")
    print(f"sum n: kas {int(nk.sum())}  sparrow {int(ns.sum())}")
    print(f"mean n/UB: kas {(nk/ub).mean():.4f}  sparrow {(ns/ub).mean():.4f}")
    print(f"paired diff (kas - sparrow) n/UB: {m:+.4f}  95% bootstrap CI [{lo:+.4f}, {hi:+.4f}]  (10000 resamples over instances, seed 0)")
    print(f"W/T/L (kas>sp / = / kas<sp, by n): {int((dn>0).sum())}/{int((dn==0).sum())}/{int((dn<0).sum())}")
    sav = 1 - ns.sum() / nk.sum() if nk.sum() else float("nan")
    print(f"fabric-per-kit saving 1 - sum n_sparrow/sum n_kas (all {len(ss)}): {sav:+.4f}  (positive = kas more kits)")
    ok = ns > 0; kk = nk > 0
    both = ok & kk
    print(f"sparrow failed to produce feasible n on {int((~ok).sum())} instance(s); kas n=0 on {int((~kk).sum())}")
    if both.sum():
        sav2 = 1 - ns[both].sum() / nk[both].sum(); m2, l2, h2 = boot((nk / ub - ns / ub)[both])
        print(f"excluding instances where either has n=0 (N={int(both.sum())}): saving {sav2:+.4f}; mean diff {m2:+.4f} [{l2:+.4f}, {h2:+.4f}]")
print("\n## validity / wall")
for sv in ("kas", "sparrow"): print(sv, inv(sv))
