"""D29 step 0: for each large type in the solver layouts, orientation relation to the nearest same-type neighbour.
Rotation recovered by vertex-correspondence Procrustes (no flip). Aggregate numbers only."""
import os
os.environ.setdefault('OMP_NUM_THREADS','1')
import json, math, numpy as np
from shapely.geometry import Polygon
R='/Users/mac/Documents/ITHackathon'
BUN=R+'/results/bench/int100_t300/bundle'
def ang(Pv, Qv):
    P=np.array(Pv); Q=np.array(Qv)
    if P.shape!=Q.shape: return None
    P=P-P.mean(0); Q=Q-Q.mean(0)
    a=(P[:,0]*Q[:,1]-P[:,1]*Q[:,0]).sum(); b=(P*Q).sum()
    return math.degrees(math.atan2(a,b))
tot={}
for sid in ['596','227','295','441','232']:
    inst=json.load(open(f'{R}/data/official_repo/train/set_{int(sid):06d}.json'))
    pl=json.load(open(f'{BUN}/set_{int(sid):06d}.json'))['placements']
    ref={p['id']:p['vertices'] for p in inst['pieces']}
    area={p['id']:Polygon(p['vertices']).area*p['quantity'] for p in inst['pieces']}
    kit=sum(area.values()); large=[t for t in area if area[t]/kit>=0.08]
    print(sid,'large',large,'kits',len({p['set_id'] for p in pl}))
    for t in large:
        items=[(Polygon(p['vertices']),ang(ref[t],p['vertices'])) for p in pl if p['piece_id']==t]
        n=len(items); cnt={'anti':0,'par':0,'other':0}
        # nearest neighbour by polygon distance
        for i,(g,a) in enumerate(items):
            d=[(g.distance(h),j) for j,(h,_) in enumerate(items) if j!=i]
            if not d: continue
            _,j=min(d); da=abs((items[j][1]-a+180)%360-180)
            k='anti' if abs(da-180)<=5 else 'par' if da<=5 else 'other'
            cnt[k]+=1
        # angle histogram: fraction in each of the two modal angles (mod 180)
        angs=np.array([a for _,a in items])%180
        h,_=np.histogram(angs,bins=36,range=(0,180))
        # also: max over pairings of antiparallel pieces overall (all-pairs 180+-5 vs 0+-5)
        full=np.array([a for _,a in items])
        nn=sum(cnt.values())
        print(f'  {t} n={n} nearest-neighbour: anti {cnt["anti"]/nn:.2f} par {cnt["par"]/nn:.2f} other {cnt["other"]/nn:.2f}; '
              f'frac pieces with rot in (180+-5 of mode)={np.mean(np.abs((full-np.median(full[:1])+180)%360-180)<5):.2f}; angles(deg)={sorted(np.round(full).astype(int).tolist())[:20]}')
