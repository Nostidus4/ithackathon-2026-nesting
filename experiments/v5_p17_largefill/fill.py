"""P17 step 3-4: fill smalls into kas large-only layout. usage: fill.py SET"""
import json, sys, time, subprocess, os
sys.path.insert(0,'experiments/v5_p16_rowfill')
import rowfill as rf
from shapely.geometry import Polygon
import numpy as np, shapely
from shapely import STRtree
s=sys.argv[1]; R='results/bench/v5_p17_largefill/'
kn=int([l.split(',')[-1] for l in open('results/bench/v5_all/summary.csv') if l.startswith(s+',')][0])
inst=json.load(open(f'data/official_repo/train/{s}.json'))
pcs=inst['pieces']; polys=[Polygon(p['vertices']) for p in pcs]; qty=[p['quantity'] for p in pcs]
A=[g.area*q for g,q in zip(polys,qty)]
large=[i for i,a in enumerate(A) if a/sum(A)>=0.05]; small=[i for i in range(len(pcs)) if i not in large]
idx={p['id']:i for i,p in enumerate(pcs)}
kl=json.load(open(f'{R}kas/{s}.json'))['placements']
nl=len(set(p['set_id'] for p in kl))
sids=sorted(set(p['set_id'] for p in kl))
K='kas/target/release/kas'
res=dict(set=s,kas_n=kn,n_large=nl,tries=[])
t0=time.time(); final=None
for n in range(nl,kn-1,-1):
    keep=set(sids[:n])
    placed=[(idx[p['piece_id']],Polygon(p['vertices'])) for p in kl if p['set_id'] in keep]
    tf=time.time()
    smalls=[(t,polys[t],n*qty[t]) for t in small]
    sp,nfail=rf.fill(placed,smalls,6000.0,None)
    allpl=placed+sp
    gs=[g for _,g in allpl]; b=shapely.bounds(np.array(gs))
    inside=bool((b[:,0]>=-1e-9).all() and (b[:,1]>=-1e-9).all() and (b[:,3]<=1500+1e-9).all() and (b[:,2]<=6000+1e-9).all())
    tot=sum(x[2] for x in smalls)
    rec=dict(n=n,small_placed=len(sp),small_total=tot,frac=len(sp)/tot if tot else 1.0,nfail=nfail,inside=inside,fill_time=time.time()-tf)
    ok = nfail==0 and inside
    if ok:
        # build layout with consistent set ids: large kept with original set ids remapped 1..n; smalls j//qty+1
        remap={sid:i+1 for i,sid in enumerate(sids[:n])}
        plc=[dict(set_id=remap[p['set_id']],piece_id=p['piece_id'],vertices=p['vertices']) for p in kl if p['set_id'] in keep]
        cnt={t:0 for t in small}
        for t,g in sp:
            j=cnt[t]; cnt[t]+=1
            plc.append(dict(set_id=j//qty[t]+1,piece_id=pcs[t]['id'],vertices=[[x,y] for x,y in list(g.exterior.coords)[:-1]]))
        out=f'{R}out/{s}_n{n}.json'; json.dump(dict(placements=plc),open(out,'w'))
        r=subprocess.run([K,'validate','--instance',f'data/official_repo/train/{s}.json','--output',out,'--json'],capture_output=True,text=True)
        try: v=json.loads(r.stdout)
        except Exception: v=dict(raw=r.stdout[-300:]+r.stderr[-300:])
        rec['validate']={k:v.get(k) for k in ('valid','n_errors','min_gap','n')} if 'valid' in v else v
        rec['validate_full_keys']=list(v.keys())
        res['tries'].append(rec)
        if v.get('valid'): final=n; break
    else: res['tries'].append(rec)
res['n_final']=final; res['fill_total_time']=time.time()-t0
print(json.dumps(res),flush=True)
