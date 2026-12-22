"""usage: pair.py ROOT BASE CFG [CFG...] : paired width-per-kit ratio of each CFG vs BASE (same set,seed), + mean evals/s."""
import json, sys, math, random, pathlib
root = pathlib.Path(sys.argv[1])
def load(n):
    p = root / n / "results.jsonl"
    return {(l["set"], l["seed"]): l for l in map(json.loads, p.read_text().splitlines())} if p.exists() else {}
base = load(sys.argv[2])
def boot(x, B=10000):
    r = random.Random(1); m = len(x); s = sorted(sum(r.choice(x) for _ in range(m)) / m for _ in range(B)); return s[int(.025*B)], s[int(.975*B)]
print(f"base {sys.argv[2]}: n={len(base)} evals/s={sum(v['evals']/v['wall'] for v in base.values())/max(1,len(base))/1e3:.0f}k")
print("| cfg | n | median % | mean % | 95% CI % | W/T/L | evals/s (k) | verdict |\n|---|---|---|---|---|---|---|---|")
for c in sys.argv[3:]:
    r = load(c); x = []
    for k, v in r.items():
        b = base.get(k)
        if b: x.append(math.log((v["width"]/v["k"])/(b["width"]/b["k"])))
    if not x: continue
    n = len(x); s = sorted(x); med = s[n//2] if n % 2 else (s[n//2-1]+s[n//2])/2; mean = sum(x)/n; lo, hi = boot(x)
    W = sum(a < -5e-4 for a in x); L = sum(a > 5e-4 for a in x)
    e = sum(v['evals']/v['wall'] for v in r.values())/len(r)/1e3
    f = lambda a: 100*(math.exp(a)-1)
    print(f"| {c} | {n} | {f(med):+.2f} | {f(mean):+.2f} | [{f(lo):+.2f}, {f(hi):+.2f}] | {W}/{n-W-L}/{L} | {e:.0f} | {'OUT of noise' if lo>0 or hi<0 else 'within noise'} |")
