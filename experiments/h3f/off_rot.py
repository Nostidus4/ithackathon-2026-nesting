import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
from offline_lib import best_per_k
res={}
for s in SETS:
    inst=load_instance(inst_path(s))
    L0=load_blocks(s,inst,[(1,80,sd) for sd in range(4)]+[(2,80,sd) for sd in range(2)])
    row={}
    for nm,lib in (("noRot",L0),("rot180",with_rot(inst,L0))):
        off=offsets(inst,lib); r=min_extent(lib,off,inst.UB_area+2)
        n=max(K for K,(e,_) in r.items() if e<=6000)
        row[nm]=dict(n=n,ext_n1=r[n+1][0] if n+1 in r else None,seq1=r[n+1][1] if n+1 in r else None)
    res[s]=dict(UB=inst.UB_area,**row); print(s,inst.UB_area,row["noRot"]["n"],round(row["noRot"]["ext_n1"]),row["rot180"]["n"],round(row["rot180"]["ext_n1"]),flush=True)
json.dump(res,open(f"{OUT}/off_rot.json","w"))
for v in ("noRot","rot180"): print(v,"%.4f"%(sum(res[s][v]["n"]/res[s]["UB"] for s in SETS)/30),sum(res[s][v]["n"] for s in SETS))
