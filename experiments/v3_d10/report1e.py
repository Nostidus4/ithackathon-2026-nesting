import json,sys,numpy as np
from collections import defaultdict
R='/Users/mac/Documents/ITHackathon/'
f=sys.argv[1] if len(sys.argv)>1 else R+'.claude/worktrees/v3-d10/results/bench/v3_d10/phase1_1500.jsonl'
rs=[json.loads(l) for l in open(f)]
rs=[r for r in rs if 'rho' in r and r.get('verified')]
base={b['set']:b for b in json.load(open(R+'results/dataset_analysis/dev50.json'))['baseline']}
by=defaultdict(list)
for r in rs: by[r['set']].append(r)
rows=[]
for s,L in by.items():
    for thr in (0.0,0.84,0.86):
        acc=0;tot=0
        for r in L:
            if r['rho']>=thr: acc+=r['share']/r['rho']; tot+=r['share']
        est=1/(acc+(1-tot)/0.83)
        if thr==0: e0=est
        if thr==0.84: e84=est
        if thr==0.86: e86=est
    rows.append((s,base[s]['util'],e0,e84,e86,tot))
print('set base_util est_all est_thr.84 est_thr.86 | rho by type')
for s,bu,a,b,c,t in rows:
    print(s,round(bu,3),round(a,3),round(b,3),round(c,3),[ (round(r['share'],2),round(r['rho'],3)) for r in by[s]])
E=np.array([[r[1],r[2],r[3],r[4]] for r in rows])
print('N sets',len(rows),'mean base util',E[:,0].mean().round(4),'mean est(all col)',E[:,1].mean().round(4),'est thr.84',E[:,2].mean().round(4),'thr.86',E[:,3].mean().round(4))
m=E[:,1:].max(axis=1)
print('best-of est>=0.87:',(m>=0.87).sum(),'>=0.89:',(m>=0.89).sum(),'>base:',(m>E[:,0]).sum())
print('rho by size class:')
for lo,hi in ((0.02,0.05),(0.05,0.15),(0.15,0.3),(0.3,1)):
    v=[r['rho'] for r in rs if lo<=r['share']<hi]
    if v: print(f' share[{lo},{hi}) n={len(v)} mean rho {np.mean(v):.3f} p10 {np.percentile(v,10):.3f} p90 {np.percentile(v,90):.3f}')
