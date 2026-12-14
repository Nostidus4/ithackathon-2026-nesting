"""Does real assemble (slide vs whole union) beat the pairwise-DP extent for the n+1 sequence?"""
import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
T=json.load(open(f"{OUT}/targets.json")); out={}
for s in SETS:
    if "excess" not in T[s] or T[s]["excess"]>120: continue
    inst=load_instance(inst_path(s))
    L=load_blocks(s,inst,[(1,80,sd) for sd in range(4)]+[(2,80,sd) for sd in range(2)])
    off=offsets(inst,L); r=min_extent(L,off,inst.UB_area+2); n=T[s]["n"]
    e,seq=r[n+1]; sol=h3.assemble(inst,L,seq); lo,hi=xrange_(inst,sol)
    out[s]=dict(dp_ext=e,real_ext=hi-lo); print(s,round(e,1),round(hi-lo,1),flush=True)
json.dump(out,open(f"{OUT}/asm_check.json","w"))
