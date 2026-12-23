"""D29 step 1: build constructed large-only layouts (double-lattice sections, one per type) for set 596 / 227 and write
them in the solver layout JSON.  Reuses experiments/analysis/large_density_constructive.py (M2).  Outputs under results/bench/v3_d29 only.
usage: gen.py INST K [budget] [seeds]"""
import os, sys, json, random
os.environ.setdefault('OMP_NUM_THREADS','1')
R='/Users/mac/Documents/ITHackathon'; OUT=R+'/results/bench/v3_d29'
os.environ['M2_TMP']=OUT
sys.path.insert(0,R+'/experiments/analysis')
import large_density_constructive as M
from shapely import affinity
inst, k = sys.argv[1], int(sys.argv[2]); budget=int(sys.argv[3]) if len(sys.argv)>3 else 200; seeds=int(sys.argv[4]) if len(sys.argv)>4 else 3
pcs=M.load(inst); tot=sum(g.area*q for g,q in pcs)
types=[i for i,(g,q) in enumerate(pcs) if g.area*q/tot>=0.08]
best={ti: sorted(json.load(open(f'{OUT}/res_{inst}_{ti}.json'))['refined'], key=lambda x:-x['rho_strip_x']) for ti in types}
bb=None
for s in range(seeds):
    b=M.block(inst,types,best,k,budget=budget,seed=s)
    print(inst,k,'seed',s,'L',round(b['L'],1),'viol',b['violations'],'mind',round(b['min_dist'],3),'order',b['order'],flush=True)
    if bb is None or b['L']<bb['L']: bb=b
placed=bb['placed']
x0=min(g.bounds[0] for g in placed)
placed=[affinity.translate(g,-x0,0) for g in placed]
# map placed pieces back to types: sections are appended in order of bb['order'] with q*k pieces each
pl=[]; i=0
for ti in bb['order']:
    q=pcs[ti][1]; n=q*k
    sec=sorted(placed[i:i+n],key=lambda g:g.bounds[0]); i+=n
    for j,g in enumerate(sec):
        pl.append(dict(set_id=j//q+1,piece_id=f'piece{json.load(open(f"{R}/data/official_repo/train/set_{int(inst):06d}.json"))["pieces"][ti]["id"][5:]}' ,vertices=[list(c) for c in g.exterior.coords[:-1]]))
json.dump({'placements':pl},open(f'{OUT}/lay/c_{inst}_k{k}.json','w'))
print('FINAL',inst,k,'L',round(bb['L'],2),'order',bb['order'],'choice',bb['choice'],'sections',{t:round(v,1) for t,v in bb['sections'].items()})
