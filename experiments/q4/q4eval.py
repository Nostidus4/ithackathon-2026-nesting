"""Q4 evaluation. usage: q4eval.py table | dp | final VARIANT
table: width/kit of k=1,2 (H3e T80 s0) vs k=3,4 fresh and hier2.
dp   : offline DP n/UB for library variants (no rot / rot180) -> results/bench/q4/dp.json
final: assemble best DP layout for VARIANT, exact validate + oracle (+repair)."""
import sys, os, json, math, statistics as st, collections, time
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3f")
from lib import *
from offline_lib import best_per_k
OUTQ = f"{ROOT}/results/bench/q4"
REC = [json.loads(l) for l in open(f"{OUTQ}/q4.jsonl")]
RQ = {(r["set"], r["kind"], r["k"]): r for r in REC if r["ok"]}
E = collections.defaultdict(dict)
for l in open(f"{OUT_E}/blocks.jsonl"):
    d = json.loads(l)
    if d["ok"]: E[(d["set"], d["k"], d["T"])][d["seed"]] = d["width"]


def qblock(s, inst, kind, k):
    f = f"{OUTQ}/blocks/{s}_{kind}_k{k}_T80_s0.json"
    if not os.path.exists(f): return None
    sol = Solution([Placement(*p) for p in json.load(open(f))])
    a, b = xrange_(inst, sol)
    return (shifted(sol, -a), k, b - a)


def lib_for(s, inst, extra):
    L = load_blocks(s, inst, [(k, 80, sd) for k in (1, 2) for sd in (0, 1)])
    for (kind, k) in extra:
        b = qblock(s, inst, kind, k)
        if b is None: return None
        L[f"Q{kind}{k}"] = b
    return L


VARIANTS = {
    "H3e": ([], False), "H3f_rot": ([], True),
    "+k3": ([("fresh", 3)], False), "+k3_rot": ([("fresh", 3)], True),
    "+k3k4": ([("fresh", 3), ("fresh", 4)], False), "+k3k4_rot": ([("fresh", 3), ("fresh", 4)], True),
    "+hier2": ([("hier", 2)], False), "+hier2_rot": ([("hier", 2)], True),
    "+all_rot": ([("fresh", 3), ("fresh", 4), ("hier", 2)], True),
}


def get_lib(s, inst, vn):
    extra, rot = VARIANTS[vn]
    L = lib_for(s, inst, extra)
    if L is None: return None
    if vn == "H3e":
        L = best_per_k(L, [n for n in L if n.endswith("s0") or n.endswith("s1")])
        return L
    return with_rot(inst, L) if rot else L


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "table":
        def rel(kind, k, name):
            v = []
            for s in SETS:
                r = RQ.get((s, kind, k))
                b1 = E[(s, 1, 80)].get(0); b2 = E[(s, 2, 80)].get(0)
                if r and b1 and b2: v.append((r["width"] / k, b1, b2 / 2, s))
            return v
        print("kind k  n | mean width/kit | vs k1 T80 s0 | vs k2 T80 s0 (median ratio, #narrower) | wall mean | load mean")
        for kind, k in (("fresh", 3), ("fresh", 4), ("hier", 2)):
            v = rel(kind, k, None)
            if not v: continue
            rs = [w / b1 for w, b1, b2, s in v]; r2 = [w / b2 for w, b1, b2, s in v]
            rr = [r for r in REC if r["kind"] == kind and r["k"] == k and r["ok"]]
            ld = [float(r["uptime"].split("averages:")[1].split()[0].strip(",")) for r in rr]
            print(f"{kind} {k} {len(v)} | {st.mean(x[0] for x in v):.1f} | median {st.median(rs):.4f} narrower {sum(x < 1 for x in rs)}/{len(rs)} | median {st.median(r2):.4f} narrower {sum(x < 1 for x in r2)}/{len(r2)} | {st.mean(r['wall'] for r in rr):.1f}s | {st.mean(ld):.1f}")
        # fresh k=2 T80 s0 vs k=1 T80 s0 reference
        v = [(E[(s, 2, 80)][0] / 2) / E[(s, 1, 80)][0] for s in SETS if 0 in E[(s, 2, 80)] and 0 in E[(s, 1, 80)]]
        print(f"ref k2/k1 T80 s0 median {st.median(v):.4f}, narrower {sum(x < 1 for x in v)}/{len(v)}")
    elif mode == "dp":
        res = {}
        for s in SETS:
            inst = load_instance(inst_path(s)); row = dict(UB=inst.UB_area)
            for vn in VARIANTS:
                lib = get_lib(s, inst, vn)
                if lib is None: continue
                off = offsets(inst, lib); r = min_extent(lib, off, inst.UB_area + 2)
                n = max(K for K, (e, _) in r.items() if e <= 6000.0)
                row[vn] = dict(n=n, ext_n1=r[n + 1][0] if n + 1 in r else None)
            res[s] = row
            print(s, row["UB"], {v: row[v]["n"] for v in VARIANTS if v in row}, flush=True)
        json.dump(res, open(f"{OUTQ}/dp.json", "w"))
        print("variant  nsets  mean n/UB  sum n | vs H3e: +1/-1 | vs H3f_rot: +1/-1")
        for vn in VARIANTS:
            ss = [s for s in SETS if vn in res[s]]
            if len(ss) < len(SETS): continue
            m = st.mean(res[s][vn]["n"] / res[s]["UB"] for s in ss); sn = sum(res[s][vn]["n"] for s in ss)
            d1 = [res[s][vn]["n"] - res[s]["H3e"]["n"] for s in ss]; d2 = [res[s][vn]["n"] - res[s]["H3f_rot"]["n"] for s in ss]
            print(f"{vn:11s} {len(ss)} {m:.4f} {sn} | {sum(x > 0 for x in d1)}/{sum(x < 0 for x in d1)} | {sum(x > 0 for x in d2)}/{sum(x < 0 for x in d2)}")
    elif mode == "final":
        from nesting.oracle import oracle_check_many
        from nesting.oracle_repair import repair
        vn = sys.argv[2]; tag = f"final_{vn}"; os.makedirs(f"{OUTQ}/{tag}", exist_ok=True)
        rows = []
        for s in SETS:
            inst = load_instance(inst_path(s)); t0 = time.time()
            lib = get_lib(s, inst, vn)
            off = offsets(inst, lib); r = min_extent(lib, off, inst.UB_area + 2)
            n = max(K for K, (e, _) in r.items() if e <= 6000.0); seq = r[n][1]
            sol = fix_y(inst, h3.assemble(inst, lib, seq)); tc = time.time() - t0
            f = finalize(inst, sol)
            out = fix_y(inst, sol.complete_sets(inst)); j = out.to_json_dict(inst)
            json.dump(j, open(f"{OUTQ}/{tag}/{s}.json", "w"))
            o = oracle_check_many([(inst, j)])[0]
            row = dict(set=s, UB=inst.UB_area, n_dp=n, n=f["n"], exact=f["valid"], fits=f["fits"], oracle_raw=o["valid"], t_compose=round(tc, 1))
            ok = f["valid"] and f["fits"] and o["valid"]
            if not o["valid"] and f["valid"] and f["fits"]:
                fx, rep = repair(inst, j); e2 = validate(inst, fx, method="exact"); o2 = oracle_check_many([(inst, fx)])[0]
                row.update(rep_ok=rep["ok"], exact_after=e2["valid"], oracle_after=o2["valid"]); ok = e2["valid"] and o2["valid"]
                if ok: json.dump(fx, open(f"{OUTQ}/{tag}/{s}_repaired.json", "w"))
            row["exact_method"] = validate(inst, j, method="exact")["valid"]; row["final_ok"] = bool(ok)
            print(json.dumps(row), flush=True); rows.append(row)
        with open(f"{OUTQ}/{tag}.jsonl", "w") as fo:
            for r in rows: fo.write(json.dumps(r) + "\n")
        print("n/UB %s %.4f" % (vn, sum((r["n"] if r["final_ok"] else 0) / r["UB"] for r in rows) / len(rows)),
              "invalid exact", sum(not r["exact"] for r in rows), "oracle raw invalid", sum(not r["oracle_raw"] for r in rows), "final not ok", sum(not r["final_ok"] for r in rows))
