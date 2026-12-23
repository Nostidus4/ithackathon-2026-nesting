"""Paired analysis for D9: log(width_cfg / width_default) per (set, seed); k4 compared per kit vs k2 default.
usage: python experiments/v3_d9/analyze_d9.py results/bench/v3_d9"""
import json, sys, math, random, pathlib
root = pathlib.Path(sys.argv[1])
def load(n):
    p = root / n / "results.jsonl"
    if not p.exists(): return None
    return {(l["set"], l["seed"]): l for l in map(json.loads, p.read_text().splitlines())}
base = load("default")
def boot(x, B=10000):
    rnd = random.Random(1); m = len(x); ms = sorted(sum(rnd.choice(x) for _ in range(m)) / m for _ in range(B))
    return ms[int(.025 * B)], ms[int(.975 * B)]
rows = []
for d in sorted(root.iterdir()):
    if not d.is_dir() or d.name in ("default", "check"): continue
    r = load(d.name)
    if not r or not base: continue
    ks = sorted({v["k"] for v in r.values()})
    keys = [k for k in r if k in base or ks != [2]]
    ratios, evr = [], []
    for (s, sd), v in r.items():
        b = base.get((s, sd))
        if not b: continue
        wr = (v["width"] / v["k"]) / (b["width"] / b["k"])  # width per kit
        ratios.append(math.log(wr)); evr.append(v["evals"] / v["T"] / (b["evals"] / b["T"]))
    if not ratios: continue
    n = len(ratios); mean = sum(ratios) / n; med = sorted(ratios)[n // 2] if n % 2 else sum(sorted(ratios)[n//2-1:n//2+1]) / 2
    lo, hi = boot(ratios)
    W = sum(x < -0.0005 for x in ratios); L = sum(x > 0.0005 for x in ratios)
    sig = "OUT of noise" if (lo > 0 or hi < 0) else "within noise"
    rows.append((d.name, n, 100 * (math.exp(med) - 1), 100 * (math.exp(mean) - 1), 100 * (math.exp(lo) - 1), 100 * (math.exp(hi) - 1), W, n - W - L, L, sum(evr) / len(evr), sig))
print("| config | n | median % | mean % | 95% CI % | W/T/L (narrower/tie/wider) | evals/s vs default | verdict |\n|---|---|---|---|---|---|---|---|")
for r in rows: print(f"| {r[0]} | {r[1]} | {r[2]:+.2f} | {r[3]:+.2f} | [{r[4]:+.2f}, {r[5]:+.2f}] | {r[6]}/{r[7]}/{r[8]} | {r[9]:.2f}x | {r[10]} |")
if base:
    print("\ndefault per-run (set, seed, width, evals):")
    for k, v in sorted(base.items()): print(k, round(v["width"], 1), v["evals"])
