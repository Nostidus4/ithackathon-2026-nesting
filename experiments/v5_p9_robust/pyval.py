import json,sys,math
from shapely.geometry import Polygon,Point,box
from shapely.strtree import STRtree
inst=json.load(open(sys.argv[1])); out=json.load(open(sys.argv[2]))
L,W=inst['L'],inst['W']; types={str(p['id']):p for p in inst['pieces']}
EPS=1e-6; errs=[]; geoms=[]; sets={}
for k,pl in enumerate(out['placements']):
    t=types.get(str(pl['piece_id']))
    if t is None: errs.append('unknown piece');continue
    sets.setdefault(pl['set_id'],{}).setdefault(str(pl['piece_id']),0); sets[pl['set_id']][str(pl['piece_id'])]+=1
    if 'radius' in t:
        c=pl['center']; g=Point(c).buffer(t['radius'],resolution=256); r=t['radius']
        if c[0]-r<-EPS or c[1]-r<-EPS or c[0]+r>L+EPS or c[1]+r>W+EPS: errs.append(f'circle out {k}')
    else:
        v=pl['vertices']; iv=t['vertices']
        if len(v)!=len(iv): errs.append('nverts');continue
        g=Polygon(v)
        # congruence: compare pairwise edge-length / dist-from-first
        n=len(v)
        for i in range(n):
            for j in range(i+1,n,max(1,n//20)):
                d1=math.dist(v[i],v[j]); d2=math.dist(iv[i],iv[j])
                if abs(d1-d2)>2e-6: errs.append(f'shape distort {k} {abs(d1-d2):.2e}'); break
            else: continue
            break
        if not g.is_valid: errs.append(f'invalid poly {k}')
        b=g.bounds
        if b[0]<-EPS or b[1]<-EPS or b[2]>L+EPS or b[3]>W+EPS: errs.append(f'out {k} {b}')
    geoms.append(g)
need={p:q for p,q in ((str(p['id']),p['quantity']) for p in inst['pieces'])}
for s,c in sets.items():
    if c!=need: errs.append(f'incomplete set {s}')
tree=STRtree(geoms); mind=1e9
for i,g in enumerate(geoms):
    for j in tree.query(g.buffer(3)):
        if j<=i: continue
        d=g.distance(geoms[j]); mind=min(mind,d)
        if d<1-1e-6-2e-4*(1 if isinstance(g,Polygon) and len(g.exterior.coords)>100 else 0): errs.append(f'gap {i},{j} d={d:.6f}')
print(json.dumps(dict(n=len(sets),mind=None if mind>1e8 else round(mind,6),errs=errs[:5],nerr=len(errs))))
