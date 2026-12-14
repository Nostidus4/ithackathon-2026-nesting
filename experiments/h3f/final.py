"""usage: final.py VARIANT   VARIANT in {rot, rotwarm, rotfresh}.  Builds composed layouts (blocks + rot180 copies, DP), validates exact + oracle(+repair).
rot      : H3e library (T80 seeds 0,1 for k=1,2 -> one entry per seed, both orientations)   [same compute as H3e]
rotfresh : rot + extra targeted seeds (results/bench/h3f/tblocks.jsonl, fresh+warm)        [extra compute, ceiling]"""
import sys, time; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
var = sys.argv[1]; tag = f"final_{var}"; os.makedirs(f"{OUT}/{tag}", exist_ok=True)
base = {json.loads(l)["set"]: json.loads(l) for l in open(f"{OUT_E}/final_S2.jsonl")}
tb = collections.defaultdict(list)
if var in ("rotfresh","rotwarm") and os.path.exists(f"{OUT}/tblocks.jsonl"):
    for l in open(f"{OUT}/tblocks.jsonl"):
        d = json.loads(l)
        if d["ok"] and (var == "rotfresh" or d["kind"] == "warm"): tb[d["set"]].append(d)
rows = []
for s in SETS:
    inst = load_instance(inst_path(s)); t0 = time.time()
    L = load_blocks(s, inst, [(k, 80, sd) for k in (1, 2) for sd in (0, 1)])
    for d in tb[s]:
        key = f"{s}_{d['kind']}_k{d['k']}_T{d['T']}_s{d['seed']}"
        sol = Solution([Placement(*p) for p in json.load(open(f"{OUT}/blocks/{key}.json"))])
        a, b = xrange_(inst, sol); L[f"X{d['kind']}{d['seed']}k{d['k']}"] = (shifted(sol, -a), d["k"], b - a)
    lib = with_rot(inst, L)
    off = offsets(inst, lib)
    r = min_extent(lib, off, inst.UB_area + 2)
    n = max(K for K, (e, _) in r.items() if e <= 6000.0); seq = r[n][1]
    sol = fix_y(inst, h3.assemble(inst, lib, seq)); tcomp = time.time() - t0
    f = finalize(inst, sol)
    out = fix_y(inst, sol.complete_sets(inst)); j = out.to_json_dict(inst)
    json.dump(j, open(f"{OUT}/{tag}/{s}.json", "w"))
    o = oracle_check_many([(inst, j)])[0]
    row = dict(set=s, UB=inst.UB_area, n_dp=n, seq=seq, t_compose=round(tcomp, 1), n=f["n"], exact=f["valid"], fits=f["fits"], xmax=f["xmax"],
               h3e_n=base[s]["n"], oracle_raw=o["valid"], ext_n1=r[n+1][0] if n+1 in r else None)
    final_ok = f["valid"] and f["fits"] and o["valid"]
    if not o["valid"] and f["valid"] and f["fits"]:
        fx, rep = repair(inst, j); e2 = validate(inst, fx, method="exact"); o2 = oracle_check_many([(inst, fx)])[0]
        row.update(rep_ok=rep["ok"], exact_after=e2["valid"], oracle_after=o2["valid"]); final_ok = e2["valid"] and o2["valid"]
        if final_ok: json.dump(fx, open(f"{OUT}/{tag}/{s}_repaired.json", "w"))
    row["exact_method"] = validate(inst, j, method="exact")["valid"]; row["final_ok"] = bool(final_ok)
    print(json.dumps({k: v for k, v in row.items() if k != "seq"}), flush=True); rows.append(row)
with open(f"{OUT}/{tag}.jsonl", "w") as fo:
    for r in rows: fo.write(json.dumps(r) + "\n")
m = len(rows)
print("n/UB %s %.4f  h3e %.4f" % (var, sum((r["n"] if r["final_ok"] else 0) / r["UB"] for r in rows) / m, sum(r["h3e_n"] / r["UB"] for r in rows) / m))
d = [(r["n"] if r["final_ok"] else 0) - r["h3e_n"] for r in rows]
print("+1:", sum(x >= 1 for x in d), "-1:", sum(x <= -1 for x in d), "invalid exact:", sum(not r["exact"] for r in rows), "oracle raw invalid:", sum(not r["oracle_raw"] for r in rows), "final not ok:", sum(not r["final_ok"] for r in rows), "max t_compose", max(r["t_compose"] for r in rows))
