"""Build single-type synthetic instances (v3d1_<set>_t<i>) into the train dir (gitignored) and the run list."""
import json, math, sys
TR = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
def area(v):
    return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v))))/2
d = json.load(open("/Users/mac/Documents/ITHackathon/results/dataset_analysis/dev50.json"))
base = sorted(d["baseline"], key=lambda r: r["util"])
sel = base[2::5][:10]
plan = []
for r in sel:
    inst = json.load(open(f"{TR}/{r['set']}.json"))
    pcs = inst["pieces"]
    A = sum(area(p["vertices"])*p["quantity"] for p in pcs)
    for i, p in enumerate(pcs):
        if "vertices" not in p: print("skip non-polygon", r["set"], i); continue
        a = area(p["vertices"]); share = a*p["quantity"]/A
        c = min(150, max(1, math.ceil(450*1500*0.85/a)))
        name = f"v3d1_{r['set']}_t{i}"
        json.dump({"L": inst["L"], "W": inst["W"], "pieces": [{"id": p["id"], "quantity": c, "vertices": p["vertices"]}]}, open(f"{TR}/{name}.json", "w"))
        plan.append(dict(set=r["set"], type=i, name=name, area=a, q=p["quantity"], share=share, c=c, base_util=r["util"], A=A))
json.dump(plan, open("results/bench/v3_d1/plan.json", "w"), indent=1)
print(len(sel), "sets", len(plan), "types", "seeds-2 candidates", sum(1 for x in plan if x["share"] >= .08))
