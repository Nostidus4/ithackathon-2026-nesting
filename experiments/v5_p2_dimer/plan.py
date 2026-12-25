import json, sys
from shapely.geometry import Polygon
D='/Users/mac/Documents/ITHackathon/data/official_repo/train/'
SETS="000339 000043 000890 000450 000444 000832 000547 000768 000902 000422 000290 000200".split()
plan=[]
for s in SETS:
    inst=json.load(open(f'{D}set_{s}.json'))
    pcs=inst['pieces']
    A=[Polygon(p['vertices']).area*p['quantity'] for p in pcs]; tot=sum(A)
    for i,p in enumerate(pcs):
        P=Polygon(p['vertices']); sh=A[i]/tot
        print(s,i,'q',p['quantity'],'share %.3f'%sh,'nv',len(p['vertices']),'convex %.3f'%(P.area/P.convex_hull.area))
        if sh>=0.05:
            plan.append(dict(set='set_'+s,type=i,name=f'v5p2_set_{s}_t{i}',area=P.area,q=p['quantity'],share=sh))
json.dump(plan,open('/Users/mac/Documents/ITHackathon/.claude/worktrees/probes/experiments/v5_p2_dimer/plan.json','w'))
print(len(plan))
