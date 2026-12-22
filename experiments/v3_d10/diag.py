import json,sys
from shapely.geometry import Polygon
from collections import defaultdict
s=sys.argv[1]; tag=sys.argv[2] if len(sys.argv)>2 else 't84'
R='/Users/mac/Documents/ITHackathon/'
o=json.load(open(R+f'.claude/worktrees/v3-d10/results/bench/v3_d10/out/{s}_{tag}.json'))
ph={}
for l in open(R+'.claude/worktrees/v3-d10/results/bench/v3_d10/phase1_1500.jsonl'):
    r=json.loads(l)
    if r['set']==s: ph[r['pid']]=r
g=defaultdict(list)
for p in o['placements']: g[p['piece_id']].append(Polygon(p['vertices']))
for pid,l in sorted(g.items(), key=lambda kv:min(q.bounds[0] for q in kv[1])):
    x0=min(q.bounds[0] for q in l);x1=max(q.bounds[2] for q in l);A=sum(q.area for q in l)
    ideal=A/(ph[pid]['rho']*1500) if pid in ph else None
    print('ideal_len',round(ideal) if ideal else None,'actual',round(x1-x0),end=' | ')
    print(pid,len(l),round(x0),round(x1),'dens own span',round(A/((x1-x0)*1500),3),'rho',round(ph[pid]['rho'],3) if pid in ph else None,'share',round(ph[pid]['share'],3) if pid in ph else None)
tot=sum(q.area for l in g.values() for q in l); xm=max(q.bounds[2] for l in g.values() for q in l)
print('total density',round(tot/(xm*1500),4),'len',round(xm))
