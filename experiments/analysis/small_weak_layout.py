"""Per-kit x-extents of a kas output: clusters of kits with overlapping x-intervals ~ blocks; seams; tail slack; density.
usage: small_weak_layout.py SET OUT.json  (uses data/official_repo/train)"""
import json,sys
from shapely.geometry import Polygon
s,f=sys.argv[1],sys.argv[2]
inst=json.load(open(f'data/official_repo/train/{s}.json'));A=0
for q in inst['pieces']: A+=Polygon(q['vertices']).area*q['quantity']
out=json.load(open(f));kits={}
for p in out['placements']:
    pg=Polygon(p['vertices']);k=kits.setdefault(p['set_id'],[1e9,-1e9,0]);b=pg.bounds
    k[0]=min(k[0],b[0]);k[1]=max(k[1],b[2]);k[2]+=pg.area
ks=sorted(kits.items(),key=lambda kv:kv[1][0]);n=len(ks)
xmax=max(v[1] for _,v in ks);xmin=min(v[0] for _,v in ks)
cl=[];
for kid,(a,b,ar) in ks:
    if cl and a<cl[-1][1]-0.0: cl[-1][1]=max(cl[-1][1],b);cl[-1][2].append(kid)
    else: cl.append([a,b,[kid]])
print(f'{s} n={n} A_kit={A:.0f} used_len={xmax-xmin:.1f} tail_slack={6000-xmax:.1f} xmin={xmin:.1f} density_in_used={n*A/((xmax-xmin)*1500):.4f} util={n*A/9e6:.4f}')
print(' per-kit extents (xmin,xmax,width):',[ (round(a),round(b),round(b-a)) for _,(a,b,_) in ks])
print(' clusters (x-overlap groups): n_kits, width:',[(len(c[2]),round(c[1]-c[0])) for c in cl],' gaps between clusters:',[round(cl[i+1][0]-cl[i][1],1) for i in range(len(cl)-1)])
print(f' width per kit within used length = {(xmax-xmin)/n:.0f} mm; ideal at density 0.85: {A/(0.85*1500):.0f} mm; kit area/1500 = {A/1500:.0f} mm')
