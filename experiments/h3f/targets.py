import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
import collections
res={}
for s in SETS:
    inst=load_instance(inst_path(s))
    L=load_blocks(s,inst,[(1,80,sd) for sd in range(4)]+[(2,80,sd) for sd in range(2)])
    off=offsets(inst,L); r=min_extent(L,off,inst.UB_area+2)
    n=max(K for K,(e,_) in r.items() if e<=6000)
    if n+1>inst.UB_area: res[s]=dict(n=n,skip="at UB"); continue
    e,seq=r[n+1]; cnt=collections.Counter(seq)
    # dominant by total width
    dom=max(cnt,key=lambda b:cnt[b]*L[b][2]); k=L[dom][1]
    res[s]=dict(n=n,UB=inst.UB_area,excess=e-6000,seq=dict(cnt),dom=dom,dom_k=k,dom_cnt=cnt[dom],dom_w=L[dom][2],
                need_per_block=(e-6000)/cnt[dom],need_pct=(e-6000)/cnt[dom]/L[dom][2]*100,
                best_w={f"k{kk}":min(v[2] for nm,v in L.items() if v[1]==kk) for kk in (1,2)})
    print(s,json.dumps(res[s]),flush=True)
json.dump(res,open(f"{OUT}/targets.json","w"))
