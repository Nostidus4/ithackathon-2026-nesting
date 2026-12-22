import json,time,sys
from shapely.geometry import Polygon
import pat
d=json.load(open('/Users/mac/Documents/ITHackathon/data/official_repo/train/set_000000.json'))
ps=[(pc['id'],pc['quantity'],Polygon(pc['vertices'])) for pc in d['pieces']]
Ak=sum(q*p.area for _,q,p in ps)
for pid,q,p in ps:
    sh=q*p.area/Ak
    if sh<0.1: continue
    t=time.time()
    r,info=pat.search_type(p)
    print(pid,round(sh,3),round(r,4),info,round(time.time()-t,1),flush=True)
    polys=pat.build(p,info,1500.0)
    print(pat.verify(polys,1500.0),len(polys))
