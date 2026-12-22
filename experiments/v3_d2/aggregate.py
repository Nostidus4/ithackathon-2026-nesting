"""Aggregate Step A (+B if fill.jsonl exists) -> table. usage: aggregate.py"""
import json, statistics as st, os
OUT = "/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/results/bench/v3_d2"
inst = json.load(open(f"{OUT}/instances.json"))
rows = {}
for l in open(f"{OUT}/blk/results.jsonl"):
    r = json.loads(l); rows.setdefault(r["set"], {})[r["seed"]] = r["width"]
def inst_key(s, t):  # which blk set name carries (s, thr)
    d = inst[s]; v = d[t]
    if "file" not in v: return None
    for t2 in ("1", "3", "8"):
        if "file" in d[t2] and d[t2]["n_keep"] == v["n_keep"]: return d[t2]["file"]
fills = {}
if os.path.exists(f"{OUT}/fill.jsonl"):
    for l in open(f"{OUT}/fill.jsonl"):
        r = json.loads(l); fills.setdefault((r["set"], r["thr"]), []).append(r)
res = []
for s in inst:
    wf = rows.get(s, {})
    if len(wf) < 2: continue
    wfull = min(wf.values())
    for t in ("1", "3", "8"):
        v = inst[s][t]; k = inst_key(s, t)
        if k is None or k not in rows or len(rows[k]) < 2: continue
        wb = min(rows[k].values())
        r = dict(set=s, thr=t, share_small=v["share_small"], w_full=wfull, w_big=wb, cost_small=(wfull - wb) / wfull,
                 w_full_seeds=wf, w_big_seeds=rows[k])
        fl = fills.get((s, t))
        if fl:
            imp = []
            for f in fl:
                wbs = rows[k][int(f["seed"])] if int(f["seed"]) in rows[k] else f["w_big"]
                un = f["area_small"] - f["area_placed"]
                imp.append((f["w_big"] + un / (2 * f["ak"]) * wfull, f["frac_area_placed"], f["w_big"]))
            b = min(imp)
            r.update(implied=b[0], implied_ratio=b[0] / wfull, frac_placed=b[1], w_big_fill=b[2])
        res.append(r)
json.dump(res, open(f"{OUT}/summary.json", "w"), indent=1)
print("set thr share w_full w_big cost | frac_placed implied/w_full")
for r in res:
    print(r["set"], r["thr"], f'{r["share_small"]:.3f} {r["w_full"]:.0f} {r["w_big"]:.0f} {r["cost_small"]:+.3f}',
          f'| {r.get("frac_placed",float("nan")):.2f} {r.get("implied_ratio",float("nan")):.3f}')
for t in ("1", "3", "8"):
    x = [r for r in res if r["thr"] == t]
    if x:
        print(f"thr {t}%: n={len(x)} median share {st.median(r['share_small'] for r in x):.3f} median cost {st.median(r['cost_small'] for r in x):+.3f} mean cost {st.mean(r['cost_small'] for r in x):+.3f}",
              (f"median implied {st.median(r['implied_ratio'] for r in x if 'implied_ratio' in r):.3f}" if any('implied_ratio' in r for r in x) else ""))
