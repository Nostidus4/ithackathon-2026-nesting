"""P18 step 1: insert kit n+1 into kas final layout. usage: insert.py SET [LAYOUT_JSON] [TAG]
exact gap fill (raster FFT, rowfill.fill); pieces not fitting -> min-overlap raster position inside the sheet."""
import json, sys, time, math
sys.path.insert(0,'experiments/v5_p16_rowfill')
import rowfill as rf
from shapely.geometry import Polygon
import numpy as np, shapely
from scipy.signal import fftconvolve
s=sys.argv[1]; src=sys.argv[2] if len(sys.argv)>2 else f'results/bench/v5_all/kas/{s}.json'; tag=sys.argv[3] if len(sys.argv)>3 else 'kas'
R='results/bench/v5_p18_insert/'
inst=json.load(open(f'data/official_repo/train/{s}.json'))
pcs=inst['pieces']; polys=[Polygon(p['vertices']) for p in pcs]; qty=[p['quantity'] for p in pcs]
idx={p['id']:i for i,p in enumerate(pcs)}
kl=json.load(open(src))['placements']
sids=sorted(set(p['set_id'] for p in kl)); n=len(sids); assert sids==list(range(1,n+1)),sids[:5]
placed=[(idx[p['piece_id']],Polygon(p['vertices'])) for p in kl]
t0=time.time()
want=[(t,polys[t],qty[t]) for t in range(len(pcs))]
sp,nfail=rf.fill(placed,want,6000.0,None)
tfill=time.time()-t0
got={t:0 for t in range(len(pcs))}
for t,_ in sp: got[t]+=1
miss=[(t,qty[t]-got[t]) for t in range(len(pcs)) if qty[t]>got[t]]
tot=sum(qty); nfit=len(sp)
# min-overlap placement for missing
import os
MODE=os.environ.get('P18_MODE','overlap')
allpl=placed+sp
if MODE=='tail':
    # variant B: missing pieces go to the first free spot, extending the sheet to the right (x may exceed 6000)
    sp2,nf2=rf.fill(placed+sp,[(t,polys[t],c_) for t,c_ in miss],10000.0,None)
    sp=sp+sp2; miss=[]; tag=tag+'_tail'
    assert nf2==0
Fl=rf.Filler(allpl,6000.0); c=rf.CELL
ov_cells=[]
mo=[]
for t,cnt in sorted(miss,key=lambda x:-polys[x[0]].area):
    angs=[float(a) for a in np.arange(0,360,rf.ANG_STEP)]
    rots=[rf.rot(polys[t],a) for a in angs]; masks=[rf.mask_of(g) for g in rots]
    for _ in range(cnt):
        best=None
        for g,M in zip(rots,masks):
            if M.shape[0]>Fl.Wc or M.shape[1]>Fl.Hc: continue
            ov=fftconvolve(Fl.O,M[::-1,::-1],mode='valid')
            ix,iy=np.unravel_index(int(np.argmin(ov)),ov.shape)
            v=float(ov[ix,iy])
            if best is None or v<best[0]-1e-6: best=(v,g,ix,iy)
        v,g,ix,iy=best
        q=rf.tr(g,ix*c,iy*c)
        # clamp inside sheet
        b=q.bounds
        dx=max(0,-b[0])-max(0,b[2]-6000.0); dy=max(0,-b[1])-max(0,b[3]-1500.0)
        q=rf.tr(q,dx,dy)
        Fl.mark(q); mo.append((t,q)); ov_cells.append(v*c*c)
allpl=placed+sp+mo
plc=[dict(set_id=p['set_id'],piece_id=p['piece_id'],vertices=p['vertices']) for p in kl]
cnt={t:0 for t in range(len(pcs))}
for t,g in sp+mo:
    cnt[t]+=1
    plc.append(dict(set_id=n+1,piece_id=pcs[t]['id'],vertices=[[x,y] for x,y in list(g.exterior.coords)[:-1]]))
assert all(cnt[t]==qty[t] for t in cnt)
out=f'{R}in/{s}_{tag}_n{n+1}.json'; json.dump(dict(placements=plc),open(out,'w'))
rec=dict(set=s,tag=tag,kas_n=n,pieces_per_kit=tot,fit_no_overlap=nfit,nfail=nfail,min_overlap_area_mm2=sum(ov_cells),file=out,t_insert=time.time()-t0,t_fill=tfill)
print(json.dumps(rec),flush=True)
json.dump(rec,open(out+'.stats.json','w'))
