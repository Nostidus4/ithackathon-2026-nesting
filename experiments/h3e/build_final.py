"""Build composed layouts for config [(1,80,S),(2,80,S)], validate exact + oracle (+repair). usage: build_final.py S"""
import sys, json, time, os
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3e")
from analyze import *
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
S = int(sys.argv[1]); tag = f"final_S{S}"
os.makedirs(f"{OUT}/{tag}", exist_ok=True)
R = load()
p3 = {json.loads(l)["set"]: json.loads(l) for l in open(f"{ROOT}/results/bench/h3/p3.jsonl")}
rows = []
for s in SETS:
    inst = load_instance(inst_path(s))
    t0 = time.time()
    n, seq, lib = n_for(inst, s, [(1, 80, S), (2, 80, S)], R)
    sol = fix_y(inst, h3.assemble(inst, lib, seq))
    t_comp = time.time() - t0
    f = finalize(inst, sol)
    row = dict(set=s, UB=inst.UB_area, n_dp=n, seq=seq, t_compose=round(t_comp, 1), n=f["n"], exact=f["valid"], fits=f["fits"], min_gap=f["min_gap"], xmax=f["xmax"],
               p3_n=p3[s]["final_n"], p3_H3a=p3[s]["H3a"]["n"])
    out = sol.complete_sets(inst) if False else fix_y(inst, sol.complete_sets(inst))
    j = out.to_json_dict(inst)
    json.dump(j, open(f"{OUT}/{tag}/{s}.json", "w"))
    o = oracle_check_many([(inst, j)])[0]
    row["oracle_raw"] = o["valid"]
    final_ok = f["valid"] and f["fits"] and o["valid"]
    if not o["valid"] and f["valid"] and f["fits"]:
        fx, rep = repair(inst, j)
        e2 = validate(inst, fx, method="exact"); o2 = oracle_check_many([(inst, fx)])[0]
        row.update(rep_ok=rep["ok"], exact_after=e2["valid"], oracle_after=o2["valid"], max_disp=rep["max_displacement"])
        final_ok = e2["valid"] and o2["valid"]
        if final_ok: json.dump(fx, open(f"{OUT}/{tag}/{s}_repaired.json", "w"))
    ex = validate(inst, j, method="exact")
    row["exact_method"] = ex["valid"]
    row["final_ok"] = bool(final_ok)
    print(json.dumps(row), flush=True); rows.append(row)
with open(f"{OUT}/{tag}.jsonl", "w") as fo:
    for r in rows: fo.write(json.dumps(r) + "\n")
m = len(rows)
print("n/UB h3e %.4f  p3 %.4f  H3a %.4f" % (sum((r["n"] if r["final_ok"] else 0) / r["UB"] for r in rows) / m, sum(r["p3_n"] / r["UB"] for r in rows) / m, sum(r["p3_H3a"] / r["UB"] for r in rows) / m))
d = [(r["n"] if r["final_ok"] else 0) - r["p3_n"] for r in rows]
print("+2:", sum(x >= 2 for x in d), "+1:", sum(x == 1 for x in d), "0:", sum(x == 0 for x in d), "-1:", sum(x == -1 for x in d), "<-1:", sum(x < -1 for x in d))
print("invalid exact:", sum(not r["exact"] for r in rows), "oracle raw invalid:", sum(not r["oracle_raw"] for r in rows), "final not ok:", sum(not r["final_ok"] for r in rows))
