"""WP1 analysis. usage: python3 wp1_analyze.py   (uses whatever configs are complete; prints markdown tables)"""
import json, re, random, os, statistics as st
B = "/Users/mac/Documents/ITHackathon/results/bench"
ub = {json.loads(l)["set"]: json.loads(l)["UB"] for l in open(f"{B}/h3e/final_S2.jsonl")}
SETS = [l.split('"')[3] for l in open(f"{B}/kas_m9/mini_new_s0/summary.jsonl") if '"set"' in l]
DIRS = {"t100_s0": f"{B}/kas_m9/mini_new_s0", **{n: f"{B}/quality/{n}" for n in ["t100_s1","t100_s2","t300_s0","t300_s1","t600_s0"]}}
def load(d):
    r = {}
    try:
        for l in open(f"{d}/summary.jsonl"):
            if "ALLDONE" in l: continue
            j = json.loads(l); v = j["rust_validate"]
            r[j["set"]] = (v["n"] if v["valid"] else 0, v["valid"] and j["rc"] == 0)
    except FileNotFoundError: pass
    return r
R = {k: load(d) for k, d in DIRS.items()}
done = {k: v for k, v in R.items() if len(v) == len(SETS)}
print("complete configs:", list(done), "| partial:", {k: len(v) for k, v in R.items() if k not in done and v})
print("\n| cfg | sum n | n/UB | invalid |\n|---|---|---|---|")
for k, v in done.items():
    print(f"| {k} | {sum(v[s][0] for s in SETS)} | {sum(v[s][0]/ub[s] for s in SETS)/len(SETS):.4f} | {sum(not v[s][1] for s in SETS)} |")
rnd = random.Random(1)
def cmp(name, a, b):  # a, b: dict set->n (per-set values)
    d = [a[s]/ub[s] - b[s]/ub[s] for s in SETS]; dn = [a[s]-b[s] for s in SETS]
    bs = sorted(st.mean(rnd.choice(d) for _ in SETS) for _ in range(10000))
    print(f"| {name} | {sum(dn):+d} | {st.mean(d):+.4f} | [{bs[250]:+.4f}, {bs[9750]:+.4f}] | {sum(x>0 for x in dn)}/{sum(x==0 for x in dn)}/{sum(x<0 for x in dn)} |")
N = lambda k: {s: done[k][s][0] for s in SETS}
def bo(*ks): return {s: max(done[k][s][0] for k in ks) for s in SETS}
print("\n| comparison (A - B) | d sum n | d n/UB | 95% boot CI | W/T/L (A/tie/B) |\n|---|---|---|---|---|")
def have(*ks): return all(k in done for k in ks)
if have("t300_s0","t100_s0"): cmp("t300_s0 - t100_s0", N("t300_s0"), N("t100_s0"))
if have("t600_s0","t100_s0"): cmp("t600_s0 - t100_s0", N("t600_s0"), N("t100_s0"))
if have("t600_s0","t300_s0"): cmp("t600_s0 - t300_s0", N("t600_s0"), N("t300_s0"))
if have("t100_s0","t100_s1","t100_s2","t300_s0"): cmp("best-of-3 t100 - t300_s0 (eq. compute)", bo("t100_s0","t100_s1","t100_s2"), N("t300_s0"))
if have("t300_s0","t300_s1","t600_s0"): cmp("best-of-2 t300 - t600_s0 (eq. compute)", bo("t300_s0","t300_s1"), N("t600_s0"))
if have("t100_s0","t100_s1"): cmp("seed noise t100_s1 - t100_s0", N("t100_s1"), N("t100_s0"))
if have("t100_s0","t100_s2"): cmp("seed noise t100_s2 - t100_s0", N("t100_s2"), N("t100_s0"))
if have("t100_s1","t100_s2"): cmp("seed noise t100_s2 - t100_s1", N("t100_s2"), N("t100_s1"))
if have("t300_s0","t300_s1"): cmp("seed noise t300_s1 - t300_s0", N("t300_s1"), N("t300_s0"))
if have("t100_s0","t100_s1"): cmp("best-of-2 t100 - t100_s0", bo("t100_s0","t100_s1"), N("t100_s0"))
# commit-time distribution (time of last commit line)
print("\n| cfg | median last-commit s | p90 | frac after 0.8T | frac after 0.5T |\n|---|---|---|---|---|")
for k, d in DIRS.items():
    if k not in done: continue
    T = float(re.match(r"t(\d+)", k).group(1)); ts = []
    for s in SETS:
        last = None
        for l in open(f"{d}/{s}.log", errors="ignore"):
            m = re.search(r"\[\s*([\d.]+)s\] commit", l)
            if m: last = float(m.group(1))
        if last is not None: ts.append(last)
    ts.sort()
    if ts: print(f"| {k} | {st.median(ts):.1f} | {ts[int(0.9*len(ts))-1]:.1f} | {sum(t>0.8*T for t in ts)/len(ts):.2f} | {sum(t>0.5*T for t in ts)/len(ts):.2f} |")
