"""Large pieces of a good marker of another, similar order give the places for this order (matched by shape); small pieces go to the emptiest places.
For record search only: it needs a well searched similar order. Measured gain over a search from nothing: +0.55 points [0.25, 0.85], similar orders."""
import random
import numpy as np, shapely
from shapely import affinity as af
from shapely.geometry import Polygon
from scipy.optimize import linear_sum_assignment
from scipy.signal import fftconvolve
from server import swap
C = {}                                    # order name -> (order, planner)


def centred(v):
    g=Polygon(v).buffer(0); b=g.bounds; return af.translate(g,-(b[0]+b[2])/2,-(b[1]+b[3])/2)
def bigs(o,s):
    G=[(k,centred(p["vertices"]),int(p["quantity"])) for k,p in enumerate(o.by_size[s])]; t=max(g.area for _,g,_ in G); return [(k,g) for k,g,q in G if g.area>.25*t for _ in range(q)]
def match(o,s,oo,ss):
    """copies of large pieces of (oo,ss) -> (piece index in (o,s), turn); None when the numbers differ."""
    A,B=bigs(o,s),bigs(oo,ss)
    if len(A)!=len(B): return None
    k=np.sqrt(sum(g.area for _,g in A)/sum(g.area for _,g in B)); f=lambda x,y,t: (lambda z: x.intersection(z).area/x.union(z).area)(af.rotate(af.scale(y,k,k,origin=(0,0)),t,origin=(0,0)))
    M=np.array([[[f(x,y,t) for t in(0,180)] for _,x in A] for _,y in B]); i,j=linear_sum_assignment(-M.max(2)); out={}
    for a,b in zip(i,j): out.setdefault(B[a][0],[]).append((A[b][0],180*int(M[a,b].argmax()),float(M[a,b].max())))
    return out
H=8.
def mask(g):
    x0,y0,x1,y1=g.bounds; X,Y=np.meshgrid(np.arange(x0+H/2,x1+H,H),np.arange(y0+H/2,y1+H,H)); return shapely.contains_xy(g,X,Y).astype(np.float32),x0,y0
def build(tgt,src,n,cs,seed):
    o,p=C[tgt]; oo,pp=C[src]; r=random.Random(seed); S,SS=list(o.sizes),list(oo.sizes); a=swap._nth(pp.items(n,())); it=p.items(n,()); idx={k:i for i,k in enumerate(swap._nth(it))}
    mt={ss:match(o,s,oo,ss) for s,ss in zip(S,SS)}
    if any(v is None for v in mt.values()): return None
    ln=lambda o_,s: np.mean([g.bounds[2] for _,g in bigs(o_,s)]); kx=np.average([ln(o,s)/ln(oo,ss) for s,ss in zip(S,SS)],weights=[max(1e-9,v) for v in n]); ky=o.W/oo.W
    cnt={}; P=[]
    for i,d,x,y in cs["placed"]:
        ss,k=a[int(i)]
        if k not in mt[ss]: continue
        q=cnt.get((ss,k),0); cnt[ss,k]=q+1; j,t,_=mt[ss][k][q%len(mt[ss][k])]; s=S[SS.index(ss)]; b=swap._box(oo.by_size[ss][k]["vertices"],d,x,y); D=(int(round(d))+t)%360; v=swap._box(o.by_size[s][j]["vertices"],D)
        P.append([s,j,float(D),kx*(b[0]+b[1])/2-(v[0]+v[1])/2,ky*(b[2]+b[3])/2-(v[2]+v[3])/2])
    for q in P: B=swap._box(o.by_size[q[0]][q[1]]["vertices"],*q[2:]); q[4]+=max(0,.01-B[2])-max(0,B[3]-o.W+.01)
    L0=kx*cs["L"]; L=float(p.A@np.array(n))/o.W/.9
    if L<L0:                                                  # loose start: push the frame together, the engine separates the overlaps
        for q in P: q[3]*=L/L0
    nx,ny=int(L/H)+2,int(o.W/H); occ=np.zeros((ny,nx),np.float32); XX,YY=np.meshgrid((np.arange(nx)+.5)*H,(np.arange(ny)+.5)*H)
    for s,j,d,x,y in P: g=Polygon(o.by_size[s][j]["vertices"]).buffer(0); g=af.translate(af.rotate(g,180,origin=(0,0)) if d==180 else g,x,y); occ+=shapely.contains_xy(g,XX,YY)
    have={}; 
    for s,j,*_ in P: have[s,j]=have.get((s,j),0)+1
    rest=[(s,j) for (s,j),i in idx.items() for _ in range(len(it[i].slots)-have.get((s,j),0))]; ar={k:Polygon(o.by_size[k[0]][k[1]]["vertices"]).area for k in set(rest)}; rest.sort(key=lambda k:-ar[k]*r.uniform(.9,1.1))
    for s,j in rest:
        best=None
        for d in (0,180):
            g=Polygon(o.by_size[s][j]["vertices"]).buffer(0); g=af.rotate(g,180,origin=(0,0)) if d else g; m,x0,y0=mask(g)
            if m.shape[0]>ny: m=m[:ny]
            c=fftconvolve(occ,m[::-1,::-1],mode="valid"); c=np.maximum(c.round(),0)+1e-4*np.arange(c.shape[1]); u=np.unravel_index(c.argmin(),c.shape)
            if best is None or c[u]<best[0]: best=(c[u],u,d,m,x0,y0)
        _,u,d,m,x0,y0=best; occ[u[0]:u[0]+m.shape[0],u[1]:u[1]+m.shape[1]]+=m; q=[s,j,float(d),u[1]*H-x0,u[0]*H-y0]; B=swap._box(o.by_size[s][j]["vertices"],*q[2:]); q[4]+=max(0,.01-B[2])-max(0,B[3]-o.W+.01); P.append(q)
    return [(idx[s,j],d,x,y) for s,j,d,x,y in P],L,float(np.maximum(occ-1,0).sum()*H*H/1e2)
