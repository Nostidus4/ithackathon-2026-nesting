"""P16: type-row body (P15 patterns) + small-piece gap filling by raster search + exact shapely check.
usage: rowfill.py SET N [NPERM]"""
import json, math, sys, time, os, itertools, random
import numpy as np, shapely
from shapely.geometry import Polygon
from shapely import affinity, STRtree
from scipy.signal import fftconvolve
BUF=0.5025; H=1500.0; L=6000.0
CELL=2.0; MARGIN=0.5; ANG_STEP=15
D='data/official_repo/train/'
def bufp(g, b=BUF): return g.buffer(b, join_style=2, mitre_limit=10)
def norm(g):
    x0,y0,_,_=g.bounds; return affinity.translate(g,-x0,-y0)
def rot(g,th): return norm(affinity.rotate(g,th,origin=(0,0)))
def tr(g,dx,dy): return affinity.translate(g,dx,dy)

def build_region(poly, rec, N, phase=0.0):
    th=rec['th']; po=rot(poly,th)
    if rec['pat']=='B':
        q=tr(rot(poly,th+180),rec['ox'],rec['oy']); cell=[po,q]
        u=shapely.union_all(cell); cell=[tr(g,-u.bounds[0],-u.bounds[1]) for g in cell]
    else: cell=[po]
    p,s,r,dy=rec['p'],rec['s'],rec['r'],rec['dy']
    nc=len(cell); cnt=math.ceil(N/nc)
    K=cnt//r+3
    cand=sorted(((k*p+(i*s+phase)%p,i) for i in range(r) for k in range(K)))[:cnt]
    out=[]
    for j,(x,i) in enumerate(cand):
        for c in cell: out.append(tr(c,x,i*dy))
    out=out[:N]
    x0=min(g.bounds[0] for g in out)
    return [tr(g,-x0,0) for g in out]

def flip(polys):
    xs=[g.bounds for g in polys]; X=max(b[2] for b in xs); y0=min(b[1] for b in xs); y1=max(b[3] for b in xs)
    return [affinity.affine_transform(g,[-1,0,0,-1,X,y0+y1]) for g in polys]

def slide(placed_b, region, step=30.0):
    """region: unbuffered polys at min x=0. placed_b: list of buffered polys. returns dx."""
    rb=[bufp(g) for g in region]
    if not placed_b: return 0.0, rb
    tree=STRtree(placed_b)
    mx=max(g.bounds[2] for g in placed_b)
    def feas(dx):
        sh=[tr(g,dx,0) for g in rb]
        a,b=tree.query(sh,predicate='intersects')
        return len(a)==0
    hi=mx+1.0   # feasible (bbox-disjoint)
    lo=None; d=hi
    while d>0:
        d2=max(0.0,d-step)
        if feas(d2): d=d2; hi=d2
        else: lo=d2; break
        if d2==0: break
    if lo is None: return 0.0, rb
    # bisect between lo (infeasible) and hi (feasible)
    for _ in range(14):
        m=(lo+hi)/2
        if feas(m): hi=m
        else: lo=m
    return hi, rb

def assemble(regions, order, flips_try=True):
    placed_b=[]; placed=[]  # unbuffered with (type, poly)
    for t in order:
        best=None
        for fl,ph in itertools.product([False,True] if flips_try else [False],range(len(regions[t]))):
            reg=flip(regions[t][ph]) if fl else regions[t][ph]
            dx,rb=slide(placed_b,reg)
            end=max(g.bounds[2] for g in reg)+dx
            if best is None or end<best[0]-1e-9: best=(end,dx,reg,rb)
        end,dx,reg,rb=best
        for g,b in zip(reg,rb):
            placed.append((t,tr(g,dx,0))); placed_b.append(tr(b,dx,0))
    return placed, placed_b

class Filler:
    def __init__(self, placed, Wr):
        self.c=CELL; self.Wc=int(math.ceil(Wr/CELL)); self.Hc=int(H/CELL)
        self.O=np.zeros((self.Wc,self.Hc),np.float32)
        self.placed_b=[bufp(g) for _,g in placed]
        self.polys=[]
        for _,g in placed: self.mark(g)
    def mark(self,g):
        c=self.c; b=bufp(g,1.0*2*BUF+MARGIN)
        x0,y0,x1,y1=b.bounds
        i0=max(0,int(x0/c)-1); i1=min(self.Wc,int(x1/c)+2); j0=max(0,int(y0/c)-1); j1=min(self.Hc,int(y1/c)+2)
        if i1<=i0 or j1<=j0: return (i0,i1,j0,j1)
        xs=(np.arange(i0,i1)+.5)*c; ys=(np.arange(j0,j1)+.5)*c
        X,Y=np.meshgrid(xs,ys,indexing='ij')
        m=shapely.contains_xy(b,X,Y)
        self.O[i0:i1,j0:j1][m]=1
        return (i0,i1,j0,j1)
def mask_of(g,c=CELL):
    w,h=g.bounds[2],g.bounds[3]
    mw,mh=int(math.ceil(w/c)),int(math.ceil(h/c))
    xs=(np.arange(mw)+.5)*c; ys=(np.arange(mh)+.5)*c
    X,Y=np.meshgrid(xs,ys,indexing='ij')
    return shapely.contains_xy(g,X,Y).astype(np.float32)

NUDGE=[(0,0),(.5,0),(-.5,0),(0,.5),(0,-.5),(1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1),(1.5,0),(-1.5,0),(0,1.5),(0,-1.5)]

def fill(placed, smalls, Wr, log):
    """smalls: list of (type, poly, count). returns list of (type,poly) placed, nfail"""
    Fl=Filler(placed,Wr); c=CELL
    pb=list(Fl.placed_b); tree=STRtree(pb)
    out=[]; nfail=0
    order=sorted(smalls,key=lambda x:-x[1].area)
    for t,poly,cnt in order:
        angs=sorted(set(float(a) for a in np.arange(0,360,ANG_STEP)))
        rots=[rot(poly,a) for a in angs]
        masks=[mask_of(g) for g in rots]
        # drop empty masks
        Fs=[]
        for g,M in zip(rots,masks):
            mw,mh=M.shape
            if mw>Fl.Wc or mh>Fl.Hc: Fs.append(None); continue
            F=fftconvolve(Fl.O,M[::-1,::-1],mode='valid')<0.5
            Fs.append(F)
        for copy in range(cnt):
            done=False; tries=0
            while not done and tries<400:
                best=None
                for a,F in enumerate(Fs):
                    if F is None: continue
                    colany=F.any(axis=1)
                    if not colany.any(): continue
                    ix=int(np.argmax(colany)); iy=int(np.argmax(F[ix]))
                    sc=(ix+masks[a].shape[0])*c+0.001*iy
                    if best is None or sc<best[0]: best=(sc,a,ix,iy)
                if best is None: break
                _,a,ix,iy=best; tries+=1
                g=rots[a]; ok=None
                for dxn,dyn in NUDGE:
                    x=ix*c+dxn; y=iy*c+dyn
                    if x<0 or y<0 or y+g.bounds[3]>H: continue
                    q=tr(g,x,y); qb=bufp(q)
                    if len(tree.query(qb,predicate='intersects'))==0:
                        ok=(q,qb); break
                if ok is None:
                    Fs[a][ix,iy]=False; continue
                q,qb=ok; done=True
                out.append((t,q)); pb.append(qb); tree=STRtree(pb)
                i0,i1,j0,j1=Fl.mark(q)
                # update windows
                for a2,F in enumerate(Fs):
                    if F is None: continue
                    mw,mh=masks[a2].shape
                    xa=max(0,i0-mw+1); xb=min(F.shape[0],i1); ya=max(0,j0-mh+1); yb=min(F.shape[1],j1)
                    if xb<=xa or yb<=ya: continue
                    crop=Fl.O[xa:xb+mw-1,ya:yb+mh-1]
                    F[xa:xb,ya:yb]=fftconvolve(crop,masks[a2][::-1,::-1],mode='valid')<0.5
            if not done: nfail+=1
        del Fs
    return out,nfail

def main(setname,n,nperm=10):
    t0=time.time()
    inst=json.load(open(D+setname+'.json'))
    rows=[r for r in json.load(open('results/bench/v5_p15_rows/rows.json')) if r['set']==setname]
    pcs=inst['pieces']; polys=[Polygon(p['vertices']) for p in pcs]; qty=[p['quantity'] for p in pcs]
    large={r['type']:r for r in rows}
    NPH=int(os.environ.get('NPH','8'))
    regions={t:[build_region(polys[t],large[t],n*qty[t],large[t]['p']*k/NPH) for k in range(NPH)] for t in large}
    types=sorted(large)
    rnd=random.Random(0)
    orders=[sorted(types,key=lambda t:-polys[t].area*qty[t]),sorted(types,key=lambda t:polys[t].area*qty[t])]
    allp=list(itertools.permutations(types)) if len(types)<=5 else None
    while len(orders)<nperm:
        o=types[:]; rnd.shuffle(o)
        if o not in orders: orders.append(o)
        if allp and len(orders)>=min(nperm,len(allp)): break
    best=None
    for o in orders:
        placed,pb=assemble(regions,o)
        ln=max(g.bounds[2] for _,g in placed)
        if best is None or ln<best[0]: best=(ln,o,placed)
    body_len,order,placed=best
    tbody=time.time()-t0
    smalls=[(t,polys[t],n*qty[t]) for t in range(len(pcs)) if t not in large]
    Wr=min(10000.0,max(7500.0,body_len+1500))
    small_pl,nfail=fill(placed,smalls,Wr,None)
    allpl=placed+small_pl
    final_len=max(g.bounds[2] for _,g in allpl)
    inside_body=sum(1 for _,g in small_pl if g.bounds[2]<=body_len+1e-6)
    # kits
    cnt={t:0 for t in range(len(pcs))}; plc=[]
    for t,g in allpl:
        j=cnt[t]; cnt[t]+=1
        v=list(g.exterior.coords)[:-1]
        plc.append(dict(set_id=j//qty[t]+1,piece_id=pcs[t]['id'],vertices=[[x,y] for x,y in v]))
    # own check
    gs=[g for _,g in allpl]; tree=STRtree(gs); md=1e9
    for i,g in enumerate(gs):
        for j in tree.query(g.buffer(3)):
            if j>i: md=min(md,g.distance(gs[j]))
    b=shapely.bounds(np.array(gs)); inside=bool((b[:,0]>=-1e-9).all() and (b[:,1]>=-1e-9).all() and (b[:,3]<=H+1e-9).all() and (b[:,2]<=L+1e-9).all())
    complete=all(cnt[t]==n*qty[t] for t in cnt)
    rec=dict(set=setname,n=n,nlarge=len(large),body_len=body_len,final_len=final_len,nsmall=len(small_pl),
             small_total=sum(s[2] for s in smalls),small_inside_body=inside_body,nfail=nfail,
             own_min_dist=md,own_inside_sheet=inside,complete=complete,order=order,time_body=tbody,time=time.time()-t0)
    od='results/bench/v5_p16_rowfill/'
    json.dump(dict(placements=plc),open(f'{od}{setname}_n{n}.json','w'))
    json.dump(rec,open(f'{od}{setname}_n{n}.stats.json','w'))
    print(json.dumps(rec))
if __name__=='__main__':
    main(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 10)
