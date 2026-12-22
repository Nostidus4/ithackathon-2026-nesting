"""Per-set width ratios vs default (mean over seeds) + wins. usage: perset.py DIR cfg1 cfg2 ..."""
import json, sys, math, pathlib
root = pathlib.Path(sys.argv[1]); cfgs = sys.argv[2:]
def load(n):
    p = root / n / "results.jsonl"
    return {(l["set"], l["seed"]): l for l in map(json.loads, p.read_text().splitlines())} if p.exists() else {}
base = load("default"); sets = sorted({k[0] for k in base})
print("| set | " + " | ".join(cfgs) + " |\n|---|" + "---|" * len(cfgs))
allr = {c: [] for c in cfgs}
for s in sets:
    row = []
    for c in cfgs:
        r = load(c); x = [r[k]["width"] / base[k]["width"] for k in base if k[0] == s and k in r]
        allr[c] += x; row.append(f"{sum(x)/len(x):.4f}" if x else "-")
    print(f"| {s} | " + " | ".join(row) + " |")
print("| mean ratio (geo) | " + " | ".join(f"{math.exp(sum(map(math.log,v))/len(v)):.4f}" if v else "-" for v in allr.values()) + " |")
print("| wins/n | " + " | ".join(f"{sum(x<1 for x in v)}/{len(v)}" for v in allr.values()) + " |")
print("| evals ratio | " + " | ".join(f"{sum(load(c)[k]['evals'] for k in base if k in load(c))/max(1,sum(base[k]['evals'] for k in base if k in load(c))):.2f}" for c in cfgs) + " |")
