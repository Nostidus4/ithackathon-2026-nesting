"""P15: best axis-aligned periodic row pattern (fits 1500 height) per large piece type. Exact on integer pitch/stagger grid."""
import json, math, sys, time, os
import numpy as np, shapely
from shapely.geometry import Polygon, MultiPolygon
from shapely import affinity
BUF=0.502; H=1500.0
D='data/official_repo/train/'
def norm(g):
    x0,y0,_,_=g.bounds; return affinity.translate(g,-x0,-y0)
def rot(poly,th):
    return norm(affinity.rotate(poly,th,origin=(0,0)))
def aligned_angles(poly):
    out=[]
    mrr=poly.minimum_rotated_rectangle; c=list(mrr.exterior.coords)
    es=[(math.hypot(c[i+1][0]-c[i][0],c[i+1][1]-c[i][1]),math.degrees(math.atan2(c[i+1][1]-c[i][1],c[i+1][0]-c[i][0]))) for i in range(2)]
    es.sort(reverse=True)
    for _,a in es[:2]: out+=[-a,90-a]
    c=list(poly.exterior.coords); e=max(range(len(c)-1),key=lambda i:math.hypot(c[i+1][0]-c[i][0],c[i+1][1]-c[i][1]))
    a=math.degrees(math.atan2(c[e+1][1]-c[e][1],c[e+1][0]-c[e][0])); out+=[-a,90-a]
    return out
def angles(poly,step):
    s=set(round(a%180,1) for a in np.arange(0,180,step))
    for a in aligned_angles(poly): s.add(round(a%180,1))
    return sorted(s)
def bufp(g):
    return g.buffer(BUF,join_style=2,mitre_limit=10)
def parts(g): return list(g.geoms) if g.geom_type=='MultiPolygon' else [g]
def mask(cell_b, dy, Dx):
    """allowed[dx+Dx] for integer dx in [-Dx,Dx]: cell_b (list of buffered polys) vs itself shifted (dx,dy)."""
    n=2*Dx+1; dxs=np.arange(-Dx,Dx+1); bad=np.zeros(n,bool)
    for A in cell_b:
        shapely.prepare(A)
        for B in cell_b:
            c=np.array(B.exterior.coords)
            st=np.repeat(c[None],n,0); st[:,:,0]+=dxs[:,None]; st[:,:,1]+=dy
            bad|=shapely.intersects(A,shapely.polygons(st))
    return ~bad
def best_pitch(masks,dy,Dx,r,lb,pmax):
    """masks: dict di->allowed array; return (p,s) minimal integer p with some s, or None."""
    dis=sorted(masks)
    for p in range(max(lb,1),pmax+1):
        ks=[k for k in range(1,Dx//p+2) if k*p<=Dx]
        if any(not masks[0][Dx+k*p] or not masks[0][Dx-k*p] for k in ks): continue
        s=np.arange(p); ok=np.ones(p,bool)
        for di in dis:
            if di==0: continue
            for k in range(-(Dx//p+2),Dx//p+3):
                idx=k*p+di*s
                inr=np.abs(idx)<=Dx
                m=np.ones(p,bool); m[inr]=masks[di][idx[inr]+Dx]
                ok&=m
            if not ok.any(): break
        if ok.any(): return p,int(np.argmax(ok))
    return None
def eval_cell(cell_o, area_cell, ncopy, log):
    """cell_o: list of original polys (normalised, min x=min y=0 for union). returns best (density,r,p,s)."""
    u=shapely.union_all(cell_o); w=u.bounds[2]; h=u.bounds[3]
    if h>H: return None
    cell_b=[bufp(g) for g in cell_o]
    Dx=int(w+4); best=None
    rmax=1 if h>H/2 else 1
    r=1
    rs=[]
    while True:
        if r==1: dy=0
        else:
            dy=(H-h)/(r-1)
            if dy<0.3*h: break
        rs.append((r,dy)); r+=1
        if r>12: break
    cache={}
    for r,dy in rs:
        masks={0:None}
        masks[0]=mask(cell_b,0,Dx)
        if r>1:
            di=1
            while di<r and di*dy<h+2:
                masks[di]=mask(cell_b,di*dy,Dx); di+=1
        lb=int(math.ceil(r*area_cell/H))  # density<=1
        if best: lb=max(lb,int(math.ceil(r*area_cell/H/ (1.0))) )
        pmax=Dx+2 if best is None else int(r*area_cell/H/best[0])  # only improve
        res=best_pitch(masks,dy,Dx,r,lb,pmax)
        if res:
            p,s=res; d=r*area_cell/(p*H)
            if best is None or d>best[0]: best=(d,r,p,s,dy)
    return best
def run_type(poly,step=15,bstep_oy=5):
    A=poly.area; out=None
    for th in angles(poly,step):
        po=rot(poly,th)
        # pattern A
        b=eval_cell([po],A,1,None)
        if b and (out is None or b[0]>out['dens']): out=dict(dens=b[0],pat='A',th=th,r=b[1],p=b[2],s=b[3],dy=b[4],cell=[po])
        # pattern B
        p2=rot(poly,th+180); w=po.bounds[2]; h=po.bounds[3]
        bb=bufp(po); 
        for fy in np.linspace(-0.25,0.25,bstep_oy):
            oy=fy*h; 
            ox_ok=[]
            for ox in range(-int(w),int(w)+1,2):
                q=affinity.translate(p2,ox,oy)
                if not bb.intersects(bufp(q)): ox_ok.append(ox)
            if not ox_ok: continue
            def wid(ox):
                q=affinity.translate(p2,ox,oy); return max(po.bounds[2],q.bounds[2])-min(0,q.bounds[0])
            cands=sorted(ox_ok,key=wid)[:2]
            for ox in cands:
                q=affinity.translate(p2,ox,oy); cell=[po,q]
                u=shapely.union_all(cell); cell=[affinity.translate(g,-u.bounds[0],-u.bounds[1]) for g in cell]
                b=eval_cell(cell,2*A,2,None)
                if b and (out is None or b[0]>out['dens']): out=dict(dens=b[0],pat='B',th=th,r=b[1],p=b[2],s=b[3],dy=b[4],cell=cell,ox=ox,oy=oy)
    return out
def validate(out,L=6000):
    cell=out['cell']; p,s,r,dy=out['p'],out['s'],out['r'],out['dy']
    polys=[]
    for i in range(r):
        for k in range(-3,L//p+4):
            for g in cell:
                q=affinity.translate(g,k*p+i*s%p if False else k*p+(i*s),i*dy)
                x0,y0,x1,y1=q.bounds
                if x0>=0 and x1<=L: polys.append(q)
    # i*s offset shifts; shift all so x>=0 handled by bounds filter
    inside=all(q.bounds[1]>=-1e-9 and q.bounds[3]<=H+1e-9 for q in polys)
    t=shapely.STRtree(polys); md=1e9
    for i,q in enumerate(polys):
        for j in t.query(q.buffer(2)):
            if j>i: md=min(md,q.distance(polys[j]))
    return md,inside,len(polys)
def main(setname,ti,step,res):
    d=json.load(open(D+setname+'.json'))
    pc=d['pieces'][ti]; poly=Polygon(pc['vertices']); 
    t=time.time(); out=run_type(poly,step)
    rec=dict(set=setname,type=ti,area=poly.area,qty=pc['quantity'],time=time.time()-t)
    if out:
        rec.update({k:out[k] for k in ['dens','pat','th','r','p','s','dy']})
        if 'ox' in out: rec['ox']=out['ox']; rec['oy']=out['oy']
        if os.environ.get('VAL'):
            md,ins,n=validate(out); rec.update(minDist=md,inside=ins,nval=n)
    return rec
if __name__=='__main__':
    print(main(sys.argv[1],int(sys.argv[2]),float(sys.argv[3]),None))
