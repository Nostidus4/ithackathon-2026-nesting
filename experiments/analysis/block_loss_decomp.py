"""Block-interior void decomposition (extends loss_decomposition / void_map).  Light CPU, single thread.
Per layout (whole sheet up to X_used; block seams are not separated here), the sheet area [0,Xu]x[0,1500] is split into
 piece | (1) gap overhead (0.5 mm band around every piece) | (2) wall strips (<30 mm from y=0,1500 or x=0)
 | (3) unusable fragmentation (rest of void where no kit piece fits at any sampled rotation)
 | (4) fillable void (union of positions where some kit piece type fits, free rotation sampled)
 and cross-cut (5) share of (3)+(4) lying in concave pockets (hull(piece)-piece).
Two raster variants (strict = conservative, loose = optimistic) bracket the raster error (res 2 mm).
usage: block_loss_decomp.py LAYOUT.json SET_ID TAG
"""
import os
os.environ.setdefault('OMP_NUM_THREADS','1'); os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import json, sys, math, collections
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.signal import fftconvolve
from shapely.geometry import Polygon, box
from shapely.affinity import rotate, translate
from shapely.ops import unary_union

R='/Users/mac/Documents/ITHackathon'; W=1500.0; RES=2.0; WALL=30.0
ROTS=[0,30,60,90,120,150,180,210,240,270,300,330]

def rast(poly, shape, ox=0.0, any_touch=False):
    img=Image.new('L',(shape[1],shape[0]),0); d=ImageDraw.Draw(img)
    geoms=getattr(poly,'geoms',[poly])
    for g in geoms:
        if g.is_empty or not isinstance(g,Polygon): continue
        pts=[((x-ox)/RES,y/RES) for x,y in g.exterior.coords]
        d.polygon(pts,fill=1,outline=1 if any_touch else 0)
        for h in g.interiors: d.polygon([((x-ox)/RES,y/RES) for x,y in h.coords],fill=0)
    return np.array(img,bool)

def analyse(layout,sid,tag):
    inst=json.load(open(f'{R}/data/official_repo/train/set_{sid}.json'))
    orig={p['id']:Polygon(p['vertices']) for p in inst['pieces']}
    P=json.load(open(layout))['placements']
    polys=[Polygon(p['vertices']) for p in P]; tid=[p['piece_id'] for p in P]
    Xu=max(p.bounds[2] for p in polys); Xu=math.ceil(Xu/RES)*RES
    nx,ny=int(Xu/RES),int(W/RES)
    D=box(0,0,Xu,W); area=Xu*W
    U=unary_union(polys); pa=U.area
    gap=unary_union([p.buffer(0.5) for p in polys]).intersection(D).area-pa
    # type data
    q0={t:Polygon(np.array(g.exterior.coords)-np.array(g.centroid.coords[0])) for t,g in orig.items()}
    minw={}
    for t,g in q0.items():
        h=g.convex_hull; c=np.array(h.exterior.coords); w=1e9
        for i in range(len(c)-1):
            e=c[i+1]-c[i]; n=np.array([-e[1],e[0]]); n/=np.linalg.norm(n)+1e-12
            pr=c@n; w=min(w,pr.max()-pr.min())
        minw[t]=w
    amin=min(g.area for g in q0.values()); wmin=min(minw.values())
    res={'set':sid,'tag':tag,'Xu':Xu,'n_pieces':len(P),'util_xu':pa/area,'gap':gap/area,'minw_mm':wmin,'amin_mm2':amin}
    out={}
    for variant in ('strict','loose'):
        strict=variant=='strict'
        occ=rast(U.buffer(1.0),(ny,nx),0,any_touch=strict)       # pieces + 1 mm: forbidden for another piece's body
        occ=occ[::-1] if False else occ
        # F (free for piece bodies)
        F=~occ
        # free void (V1) = not within 0.5 of piece
        occ5=rast(U.buffer(0.5),(ny,nx),0,any_touch=strict)
        V1=~occ5
        yy=(np.arange(ny)+0.5)*RES; xx=(np.arange(nx)+0.5)*RES
        wallm=((yy[:,None]<WALL)|(yy[:,None]>W-WALL)|(xx[None,:]<WALL))&np.ones((ny,nx),bool)
        Vw=V1&wallm; Vr=V1&~wallm
        # fillable: positions of each piece type/rot inside F (and inside D)
        edt=ndimage.distance_transform_edt(F|False)*RES  # includes border? treat outside as free: pad
        Fp=np.pad(F,1,constant_values=True); Fp[0,:]=True
        edt=ndimage.distance_transform_edt(Fp)[1:-1,1:-1]*RES
        cand=edt>=wmin/2*0.98
        lab,nl=ndimage.label(ndimage.binary_dilation(cand,iterations=int(max(wmin,40)/RES)))
        fill=np.zeros((ny,nx),bool); fits=collections.Counter(); placed=collections.Counter(); gain=0.0
        notFg=(~F).astype(np.float32)
        for sl in ndimage.find_objects(lab):
            y0,y1=max(0,sl[0].start-120),min(ny,sl[0].stop+120); x0,x1=max(0,sl[1].start-120),min(nx,sl[1].stop+120)
            notF=notFg[y0:y1,x0:x1]; Fc=notF<0.5
            if not (cand[y0:y1,x0:x1]).any(): continue
            for t,g in sorted(q0.items(),key=lambda kv:-kv[1].area):
                for th in ROTS:
                    Fc=notF<0.5
                    r=rotate(g,th,origin=(0,0)); b=r.bounds
                    h=int(math.ceil((b[3]-b[1])/RES))+2; w=int(math.ceil((b[2]-b[0])/RES))+2
                    if h>Fc.shape[0] or w>Fc.shape[1]: continue
                    img=Image.new('L',(w,h),0); d=ImageDraw.Draw(img)
                    d.polygon([((x-b[0])/RES+1,(y-b[1])/RES+1) for x,y in r.exterior.coords],fill=1,outline=1 if strict else 0)
                    m=np.array(img,np.float32)
                    if m.sum()<3: continue
                    cc=fftconvolve(notF,m[::-1,::-1],mode='valid')
                    ok=cc<0.5
                    if not ok.any(): continue
                    fits[t]+=1
                    pos=np.zeros(Fc.shape,np.float32); pos[:ok.shape[0],:ok.shape[1]]=ok
                    fill[y0:y1,x0:x1]|=fftconvolve(pos,m,mode='full')[:Fc.shape[0],:Fc.shape[1]]>0.5
                    # greedy placement of copies (bbox exclusion, conservative)
                    okc=ok.copy()
                    while okc.any():
                        iy,ix=np.argwhere(okc)[0]
                        gain+=g.area; placed[t]+=1
                        okc[max(0,iy-h):iy+h,max(0,ix-w):ix+w]=False
                        notF[iy:iy+h,ix:ix+w]=np.maximum(notF[iy:iy+h,ix:ix+w],ndimage.binary_dilation(m>0,iterations=1).astype(np.float32))
        fill&=Vr
        frag=Vr&~fill
        # pockets
        hull_minus=unary_union([p.convex_hull.difference(p) for p in polys])
        Pk=rast(hull_minus,(ny,nx),0,any_touch=False)
        # fragmentation by local width (inscribed diameter inside V1)
        e1=ndimage.distance_transform_edt(np.pad(V1,1,constant_values=False))[1:-1,1:-1]*RES*2
        px=RES*RES/area
        o={'wall':Vw.sum()*px,'fill':fill.sum()*px,'frag':frag.sum()*px,
           'frag_lt10':(frag&(e1<10)).sum()*px,'frag_10_40':(frag&(e1>=10)&(e1<40)).sum()*px,'frag_ge40':(frag&(e1>=40)).sum()*px,
           'fill_ge40':(fill&(e1>=40)).sum()*px,
           'pocket_frag':(frag&Pk).sum()*px,'pocket_fill':(fill&Pk).sum()*px,'void_in_pockets_total':(Vr&Pk).sum()*px,
           'V1_total':V1.sum()*px,'greedy_gain':gain/area,'gain_capped':sum(min(placed[t],tid.count(t))*q0[t].area for t in placed)/area,'fit_kit_share':sum(tid.count(t)*q0[t].area for t in fits)/pa,'nfit_inst':sum(tid.count(t) for t in fits),'greedy_placed':dict(placed),'nfit_types':len(fits),'fit_types':dict(fits)}
        # type attribution of non-wall void with e1>=10 (medium+): nearest piece ids
        own=np.full((ny,nx),-1,np.int32)
        for i,p in enumerate(polys):
            m=rast(p,(ny,nx),0)
            own[m]=i
        # nearest-owner via EDT on non-piece
        dist,idx=ndimage.distance_transform_edt(own<0,return_indices=True)
        nearest=own[idx[0],idx[1]]
        tarr=np.array([sorted(q0).index(t) for t in tid]); types=sorted(q0)
        seg=(Vr&(e1>=10))
        ids=nearest[seg]
        # attribute to pair: two largest-contact neighbours per void component
        comp,nc=ndimage.label(seg)
        pair=collections.Counter(); typ=collections.Counter(); typ_fill=collections.Counter()
        for k,sl in enumerate(ndimage.find_objects(comp),1):
            mm=comp[sl]==k; a=mm.sum()*px
            c=collections.Counter(tid[i] for i in nearest[sl][mm])
            top=[t for t,_ in c.most_common(2)]
            for t,n in c.items(): typ[t]+=a*n/mm.sum()
            pair[tuple(sorted(top))]+=a
        o['type_void']=dict(typ); o['pair_void']={'|'.join(k):v for k,v in pair.most_common(8)}
        o['type_area_share']={t:float(sum(polys[i].area for i in range(len(P)) if tid[i]==t)/area) for t in set(tid)}
        out[variant]=o
    res.update(out); return res

if __name__=='__main__':
    r=analyse(sys.argv[1],sys.argv[2],sys.argv[3])
    json.dump(r,open(f'{R}/results/dataset_analysis/block_loss_out/{sys.argv[2]}_{sys.argv[3]}.json','w'))
    s=r['strict'];l=r['loose']
    print(sys.argv[2],f"util {r['util_xu']:.3f} gap {r['gap']:.3f} wall {s['wall']:.3f} frag {s['frag']:.3f}-{l['frag']:.3f} fillregion {s['fill']:.3f}-{l['fill']:.3f} gaincap {s['gain_capped']:.4f}-{l['gain_capped']:.4f} fitkitshare {s['fit_kit_share']:.3f}-{l['fit_kit_share']:.3f} pk {s['pocket_frag']+s['pocket_fill']:.3f}")
