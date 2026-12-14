"""Equal-compute (4 jobs x T80) library comparison, offline DP on stored H3e (k1,k2 x seeds 0,1) and Q4 (fresh k3,k4) blocks."""
import sys, json, statistics as st
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/q4")
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3f")
from q4eval import *
LIBS = {
 "A k1s0,k2s0,k1s1,k2s1 (ACC-2 jobs)": ["k1T80s0","k2T80s0","k1T80s1","k2T80s1"],
 "B k1s0,k2s0,k3,k4": ["k1T80s0","k2T80s0","Qfresh3","Qfresh4"],
 "C k2s0,k2s1,k3,k4": ["k2T80s0","k2T80s1","Qfresh3","Qfresh4"],
 "D k1s0,k2s0,k2s1,k3": ["k1T80s0","k2T80s0","k2T80s1","Qfresh3"],
 "E k1s0,k2s0,k1s1,k3": ["k1T80s0","k2T80s0","k1T80s1","Qfresh3"],
 "F k1s0,k2s0,k2s1,k4": ["k1T80s0","k2T80s0","k2T80s1","Qfresh4"],
 "G k1s0,k2s0,k3 (3 jobs)": ["k1T80s0","k2T80s0","Qfresh3"],
 "H k1s0,k2s0,k1s1,k2s1,k3,k4 (6 jobs)": ["k1T80s0","k2T80s0","k1T80s1","k2T80s1","Qfresh3","Qfresh4"],
}
res = {}
for s in SETS:
    inst = load_instance(inst_path(s)); L = lib_for(s, inst, [("fresh",3),("fresh",4)])
    if L is None: continue
    if s == SETS[0]: print("names", list(L))
    row = dict(UB=inst.UB_area)
    for name, keys in LIBS.items():
        sub = {}
        for key in keys:
            cand = [n for n in L if n.endswith(key) or n == key]
            if not cand: sub = None; break
            sub[cand[0]] = L[cand[0]]
        if sub is None: continue
        lib = with_rot(inst, sub); off = offsets(inst, lib); r = min_extent(lib, off, inst.UB_area + 2)
        row[name] = max(K for K, (e, _) in r.items() if e <= 6000.0)
    res[s] = row
print("n sets", len(res))
base = None
for name in LIBS:
    ss = [s for s in res if name in res[s]]
    if len(ss) < len(res): print(name, "missing"); continue
    m = st.mean(res[s][name] / res[s]["UB"] for s in ss); sn = sum(res[s][name] for s in ss)
    ref = "A k1s0,k2s0,k1s1,k2s1 (ACC-2 jobs)"
    d = [res[s][name] - res[s][ref] for s in ss]
    print(f"{name:42s} n/UB {m:.4f} sum {sn} | vs A +{sum(x>0 for x in d)}/-{sum(x<0 for x in d)}")
json.dump(res, open("/Users/mac/Documents/ITHackathon/results/bench/kas_m9/eqcompute.json","w"))
