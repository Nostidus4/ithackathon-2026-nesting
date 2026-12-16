import json, statistics as st, os, collections
R="/Users/mac/Documents/ITHackathon"; O=f"{R}/results/bench/rot"
sets=open(f"{R}/experiments/rot/sets.txt").read().split()
rows={}
for l in open(f"{O}/runs.jsonl"):
    r=json.loads(l); rows[(r["cfg"],r["set"])]=r
def nval(r):
    v=r.get("validate") or {}
    return (v.get("n") or v.get("n_sets") or 0) if (v.get("valid", v.get("ok", True))) else 0
cfgs=["free","r4","r8","r16","r2"]
print("raw validate keys sample:", next(iter(rows.values())).get("validate"))
N={c:{s:nval(rows[(c,s)]) for s in sets if (c,s) in rows} for c in cfgs}
print("| cfg | sets | sum n | W/T/L vs free |\n|---|---|---|---|")
for c in cfgs:
    ss=[s for s in N[c] if s in N["free"]]
    w=sum(N[c][s]>N["free"][s] for s in ss); l=sum(N[c][s]<N["free"][s] for s in ss)
    print(f"| {c} | {len(ss)} | {sum(N[c][s] for s in ss)} | {w}/{len(ss)-w-l}/{l} |")
print("\nper set n:"); print("set",*cfgs)
for s in sets: print(s,*[N[c].get(s) for c in cfgs])
# blocks
for nm in ("free","r2"):
    p=f"{O}/blk_{nm}/results.jsonl"
    if not os.path.exists(p): continue
    g=collections.defaultdict(list)
    for l in open(p):
        r=json.loads(l); g[(r["set"],r["k"])].append(r["width"])
    print(f"\nblk {nm}: best width per (set,k) = min over seeds"); 
    for k in sorted(g): print(k, round(min(g[k]),1), "mean", round(st.mean(g[k]),1), "n", len(g[k]))
