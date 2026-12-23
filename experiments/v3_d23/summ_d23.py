"""usage: python summ_d23.py ROOT BASEARM ARM [ARM..]  -- paired log-ratio of width vs BASEARM per (set,seed); counters from logs."""
import json, sys, math, random, re, glob, pathlib
root = pathlib.Path(sys.argv[1]); base = sys.argv[2]
def load(n):
    p = root / n / "results.jsonl"
    return {(l["set"], l["seed"]): l for l in map(json.loads, p.read_text().splitlines())} if p.exists() else {}
def boot(x, B=10000):
    r = random.Random(1); m = len(x)
    ms = sorted(sum(r.choice(x) for _ in range(m)) / m for _ in range(B)); return ms[int(.025*B)], ms[int(.975*B)]
b = load(base)
print("| arm | n | median ratio | geo-mean ratio | 95% CI (mean) | W/T/L @0.5% band | evals/s ratio |")
print("|---|---|---|---|---|---|---|")
for a in sys.argv[3:]:
    r = load(a); x = []; ev = []
    for k, v in r.items():
        if k in b: x.append(math.log(v["width"]/b[k]["width"])); ev.append(v["evals"]/b[k]["evals"])
    if not x: continue
    n = len(x); s = sorted(x); med = s[n//2] if n % 2 else (s[n//2-1]+s[n//2])/2
    lo, hi = boot(x); W = sum(t < -0.005 for t in x); L = sum(t > 0.005 for t in x)
    print(f"| {a} | {n} | {math.exp(med):.4f} | {math.exp(sum(x)/n):.4f} | [{math.exp(lo):.4f}, {math.exp(hi):.4f}] | {W}/{n-W-L}/{L} | {math.exp(sum(math.log(e) for e in ev)/n):.2f} |")
for a in sys.argv[3:]:
    t = [0]*7
    for f in glob.glob(str(root / a / "logs" / "*.log")):
        for l in open(f):
            m = re.search(r'STRUCTLOG compress lns_expl (\d+)/(\d+) lns_cmpr (\d+)/(\d+) raster calls (\d+) cands (\d+) ok (\d+) build_ms ([\d.]+) struct_attempt_ms ([\d.]+)', l)
            if m:
                for i in range(7): t[i] += int(m.group(i+1))
                t.append(0)
    if sum(t):
        print(f"{a}: lns_expl ok/tried {t[0]}/{t[1]}, lns_cmpr ok/tried {t[2]}/{t[3]}, raster calls {t[4]} cands {t[5]} ok {t[6]}")
