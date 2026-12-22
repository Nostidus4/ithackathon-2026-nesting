import json, math, sys, statistics as st, collections
D = sys.argv[1]; OUT = "results/bench/v3_d1"
TR = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
plan = json.load(open(f"{OUT}/plan.json"))
def rd(p):
    try: return [json.loads(l) for l in open(p)]
    except FileNotFoundError: return []
W = 1500.0
best = {}; runs = []
for sub in ("s0", "s1"):
    for r in rd(f"{D}/{sub}/results.jsonl"):
        runs.append(dict(name=r["set"], seed=r["seed"], width=r["width"]))
        if r["set"] not in best or r["width"] < best[r["set"]][0]: best[r["set"]] = (r["width"], r["seed"])
mix = {}
for r in rd(f"{D}/mix/results.jsonl"): mix[r["set"]] = r
def cls(s):
    return "<1%" if s < .01 else "1-3%" if s < .03 else "3-8%" if s < .08 else "8-15%" if s < .15 else ">=15%"
rows = []
for p in plan:
    if p["name"] not in best: continue
    w, sd = best[p["name"]]
    p["rho"] = p["c"]*p["area"]/(W*w); p["width"] = w; p["seed"] = sd; rows.append(p)
res = []
for s in sorted({p["set"] for p in plan}):
    ts = [p for p in plan if p["set"] == s]
    if any("rho" not in p for p in ts) or s not in mix: continue
    h = 1/sum(p["share"]/p["rho"] for p in ts)
    A = ts[0]["A"]; m = mix[s]; rm = 2*A/(W*m["width"])
    res.append(dict(set=s, base_util=ts[0]["base_util"], ntypes=len(ts), rho_homog=h, rho_mix=rm, delta=h-rm, mix_width=m["width"]))
json.dump(dict(sets=res, types=rows, runs=runs), open(f"{OUT}/results.json", "w"), indent=1)
L = ["| set | base util | #types | rho_mix(k=2) | rho_homog | delta |", "|---|---|---|---|---|---|"]
for r in res: L.append(f"| {r['set']} | {r['base_util']:.3f} | {r['ntypes']} | {r['rho_mix']:.3f} | {r['rho_homog']:.3f} | {r['delta']:+.3f} |")
if res:
    L.append(f"| **median** | | | {st.median(r['rho_mix'] for r in res):.3f} | {st.median(r['rho_homog'] for r in res):.3f} | **{st.median(r['delta'] for r in res):+.3f}** |")
    L.append(f"| mean | | | {st.mean(r['rho_mix'] for r in res):.3f} | {st.mean(r['rho_homog'] for r in res):.3f} | {st.mean(r['delta'] for r in res):+.3f} |")
L += ["", "| size class (area share of kit) | #types | median rho_t | min | max | median c |", "|---|---|---|---|---|---|"]
g = collections.defaultdict(list)
for p in rows: g[cls(p["share"])].append(p)
for c in ["<1%", "1-3%", "3-8%", "8-15%", ">=15%"]:
    v = g.get(c, [])
    if v: L.append(f"| {c} | {len(v)} | {st.median(x['rho'] for x in v):.3f} | {min(x['rho'] for x in v):.3f} | {max(x['rho'] for x in v):.3f} | {st.median(x['c'] for x in v):.0f} |")
# seed spread
by = collections.defaultdict(list)
for r in runs: by[r["name"]].append(r["width"])
sp = [abs(v[0]-v[1])/min(v) for v in by.values() if len(v) == 2]
if sp: L.append(f"\nSeed spread of strip width (types with 2 seeds, n={len(sp)}): median {st.median(sp)*100:.1f}%, max {max(sp)*100:.1f}%")
open(f"{OUT}/table.md", "w").write("\n".join(L)); print("\n".join(L))
