import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
res={}
for T in (20,40,80):
  for S in (1,2):
    tot=0; ex={}
    for s in SETS:
        inst=load_instance(inst_path(s))
        L=load_blocks(s,inst,[(k,T,sd) for k in (1,2) for sd in range(S)])
        from offline_lib import best_per_k
        lib=best_per_k(L,list(L)); off=offsets(inst,lib); r=min_extent(lib,off,inst.UB_area+2)
        n=max(K for K,(e,_) in r.items() if e<=6000); tot+=n/inst.UB_area
        ex[s]=(n, r[n+1][0]-6000 if n+1 in r else None, r[n+1][1] if n+1 in r else None)
    res[f"T{T}S{S}"]=ex; print(T,S,"%.4f"%(tot/len(SETS)),sum(v[0] for v in ex.values()),flush=True)
json.dump(res,open(f"{OUT}/offT.json","w"))
