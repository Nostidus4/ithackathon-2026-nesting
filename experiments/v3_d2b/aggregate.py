import json, sys, statistics as st, collections
R = "/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2b"
D2 = "/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2/blk/results.jsonl"
tag = sys.argv[1] if len(sys.argv) > 1 else ""
full40 = {(d["set"], d["seed"]): d["width"] for d in map(json.loads, open(D2))}
big = {}
for d in map(json.loads, open(D2)):
    if d["set"].startswith("v3d2_") and d["set"].endswith("_t3") or False: big[(d["set"][5:-3], d["seed"])] = d["width"]
joint = {(d["set"], d["seed"]): d["width"] for d in map(json.loads, open(f"{R}/joint70/results.jsonl"))}
ab = collections.defaultdict(dict)
for l in open(f"{R}/ab{tag}.jsonl"):
    d = json.loads(l)
    if d["ok"]: ab[(d["set"], d["seed"])][d["mode"]] = d["width"]
rows = []
for (s, sd), v in sorted(ab.items()):
    wb = json.loads(next(l for l in open(f"{R}/ab{tag}.jsonl") if f'"{s}"' in l and f'"seed": {sd}' in l))["w_big"]
    j = joint.get((s, sd)); f = full40.get((s, sd))
    A, B = v.get("A"), v.get("B")
    best = min(x for x in (A, B) if x)
    rows.append(dict(set=s, seed=sd, w_big=wb, w_full40=f, w_joint70=j, wA=A, wB=B, best=best,
                     rA=A / j if A and j else None, rB=B / j if B and j else None, rbest=best / j if j else None,
                     rbest40=best / f if f else None, sA=A / wb - 1 if A else None))
print("set seed w_big w_full40 w_joint70 | wA wB | A/j B/j best/j best/full40 | sA")
for r in rows:
    print(f"{r['set']} {r['seed']} {r['w_big']:.0f} {r['w_full40']:.0f} {r['w_joint70']:.0f} | {r['wA']:.0f} {r['wB']:.0f} | {r['rA']:.3f} {r['rB']:.3f} {r['rbest']:.3f} {r['rbest40']:.3f} | {r['sA']:+.3f}")
def med(k): return st.median([r[k] for r in rows if r[k] is not None])
print(f"n={len(rows)} median A/j {med('rA'):.4f} B/j {med('rB'):.4f} best/j {med('rbest'):.4f} best/full40 {med('rbest40'):.4f} median s_A {med('sA'):+.4f}")
# per-set min over seeds
ps = collections.defaultdict(list)
for r in rows: ps[r["set"]].append(r)
m = {k: st.median([min(x[k] for x in v) / min(x["w_joint70"] for x in v) for v in ps.values()]) for k in ("wA", "wB", "best")}
print("per-set (min over seeds) median ratio to joint70:", {k: round(x, 4) for k, x in m.items()})
json.dump(rows, open(f"{R}/summary{tag}.json", "w"), indent=1)
