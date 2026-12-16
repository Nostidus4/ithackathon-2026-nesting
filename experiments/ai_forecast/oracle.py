import json, numpy as np, sys
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from common2 import R, FT
def load(path):
    d = {}
    for l in open(path):
        l = l.strip()
        if l.startswith("{"):
            r = json.loads(l)
            if "set" in r: d[(r["set"], r.get("cfg"))] = r["rust_validate"]["n"]
    return d
dv = load(f"{R}/dev200/s0/summary.jsonl"); sets = sorted({s for s, _ in dv}); UB = {s: FT["data"]["dev"][s]["x"][0] for s in sets}
rng = np.random.default_rng(0)
def boot(x): b = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(2000)]; return float(x.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))
out = {}
new = np.array([dv[(s, "new")]/UB[s] for s in sets]); base = np.array([dv[(s, "base")]/UB[s] for s in sets])
nn = np.array([dv[(s, "new")] for s in sets]); bb = np.array([dv[(s, "base")] for s in sets])
out["dev200"] = dict(new=boot(new), base=boot(base), oracle_max=boot(np.maximum(new, base)), gain_oracle_vs_new_pts=boot((np.maximum(new, base)-new)*100), gain_new_vs_base_pts=boot((new-base)*100),
    frac_new_better=float((nn > bb).mean()), frac_tie=float((nn == bb).mean()), frac_base_better=float((nn < bb).mean()), mean_kits_gain=boot(np.maximum(nn, bb)-nn))
ms = open(f"{R}/kas_m9/mini30.txt").read().split(); M = {k: load(f"{R}/kas_m9/mini_{k}/summary.jsonl") for k in ["new_s0", "new_s1", "base_s0", "base_s1"]}
ub = {}
import glob
from nesting.instance import load_instance
for s in ms: ub[s] = load_instance(f"/Users/mac/Documents/ITHackathon/data/official_repo/train/{s}.json").UB_area
A = {k: np.array([M[k][(s, None)] for s in ms], float) for k in M}; u = np.array([ub[s] for s in ms], float)
r = {k: v/u for k, v in A.items()}
out["mini30"] = dict(n=len(ms), new_s0=boot(r["new_s0"]), new_s1=boot(r["new_s1"]),
    seed_noise_new_abs_diff_pts=boot(np.abs(r["new_s0"]-r["new_s1"])*100), seed_noise_base_abs_diff_pts=boot(np.abs(r["base_s0"]-r["base_s1"])*100),
    best_of_2_seeds_new_gain_pts=boot((np.maximum(r["new_s0"], r["new_s1"])-r["new_s0"])*100), best_of_2_seeds_base_gain_pts=boot((np.maximum(r["base_s0"], r["base_s1"])-r["base_s0"])*100),
    oracle_cfg_seed0_gain_pts=boot((np.maximum(r["new_s0"], r["base_s0"])-r["new_s0"])*100), oracle_best_of_4_gain_vs_new_s0_pts=boot((np.maximum.reduce(list(r.values()))-r["new_s0"])*100),
    mean_kits_best_of_2_new=boot(np.maximum(A["new_s0"], A["new_s1"])-A["new_s0"]), frac_seed_differs_new=float((A["new_s0"] != A["new_s1"]).mean()))
json.dump(out, open(f"{R}/ai_forecast/oracle.json", "w"), indent=1)
print(json.dumps(out, indent=1))
