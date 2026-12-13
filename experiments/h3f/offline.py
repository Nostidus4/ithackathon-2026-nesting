"""Offline library-richness DP.  Output results/bench/h3f/offline.json"""
import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
def best_per_k(lib, S_names):  # best-of seeds => single entry per k (H3e baseline)
    out = {}
    for n in S_names:
        k = lib[n][1]
        if k not in out or lib[n][2] < lib[out[k]][2]: out[k] = n
    return {f"b{k}": lib[v] for k, v in out.items()}
VAR = {
 "A_h3e": lambda L: best_per_k(L, [n for n in L if n.endswith("T80s0") or n.endswith("T80s1")]),
 "B_allT80": lambda L: {n: v for n, v in L.items() if "T80" in n and n[:2] in ("k1","k2")},
 "C_allT": lambda L: {n: v for n, v in L.items() if n[:2] in ("k1","k2")},
 "D_C+k34": lambda L: dict(L),
 "E_T80s01+k34": lambda L: {n: v for n, v in L.items() if n.endswith("T80s0") or n.endswith("T80s1") or n.startswith("p3")},
}
spec = [(1,T,sd) for T in (80,) for sd in range(4)] + [(1,T,sd) for T in (10,20) for sd in range(4)] + [(1,40,0),(1,40,1)] + \
       [(2,T,sd) for T in (20,40,80) for sd in range(2)] + [("p3",3),("p3",4)]
res = {}
for s in SETS:
    inst = load_instance(inst_path(s)); L = load_blocks(s, inst, spec)
    row = dict(UB=inst.UB_area)
    for vn, f in VAR.items():
        lib = f(L); off = offsets(inst, lib)
        r = min_extent(lib, off, inst.UB_area + 2)
        n = max(K for K, (e, _) in r.items() if e <= 6000.0)
        row[vn] = dict(n=n, ext_n=r[n][0], ext_n1=r[n+1][0] if n+1 in r else None, nlib=len(lib))
    res[s] = row
    print(s, row["UB"], {v: (row[v]["n"], round(row[v]["ext_n1"] or 0)) for v in VAR}, flush=True)
json.dump(res, open(f"{OUT}/offline.json", "w"))
for v in VAR: print(v, "n/UB %.4f" % (sum(res[s][v]["n"]/res[s]["UB"] for s in SETS)/len(SETS)), "sum n", sum(res[s][v]["n"] for s in SETS))
