"""Q1: per-set area accounting for small weak sets. Output: results/dataset_analysis/small_weak_areas.csv"""
import json, math, sys, csv
import numpy as np
D='data/official_repo/train/%s.json'
SETS=['set_000096','set_000040','set_000056','set_000049','set_000048','set_000083','set_000033','set_000044']
N={'set_000096':6,'set_000040':7,'set_000056':7,'set_000049':8,'set_000048':8,'set_000083':8,'set_000033':8,'set_000044':9}
def area(p):
    p=np.array(p);x,y=p[:,0],p[:,1]
    return abs(np.dot(x,np.roll(y,-1))-np.dot(y,np.roll(x,-1)))/2
def minheight(p):
    p=np.array(p);best=1e9;bw=None
    for a in np.linspace(0,math.pi,721):
        c,s=math.cos(a),math.sin(a);y=p[:,0]*s+p[:,1]*c;x=p[:,0]*c-p[:,1]*s
        h=y.max()-y.min()
        if h<best:best=h;bw=x.max()-x.min()
    return best,bw
rows=[]
for s in SETS:
    d=json.load(open(D%s));A=0;npc=0;big=[]
    for q in d['pieces']:
        a=area(q['vertices']);A+=a*q['quantity'];npc+=q['quantity']
        h,w=minheight(q['vertices']);big.append((a,q['quantity'],h,w))
    big.sort(reverse=True);n=N[s];cap=9e6/A
    top=big[0]
    rows.append(dict(set=s,n=n,A_kit=round(A),types=len(d['pieces']),pieces_per_kit=npc,cap=round(cap,3),
      util_n=round(n*A/9e6,4),dens_np1=round((n+1)*A/9e6,4),dens_np2=round((n+2)*A/9e6,4),
      largest_area_pct=round(100*top[0]/A,1),largest_minheight=round(top[2],0),largest_w_at_minh=round(top[3],0),
      top3_minh=[round(b[2]) for b in big[:3]],top3_area_pct=[round(100*b[0]/A,1) for b in big[:3]],top3_qty=[b[1] for b in big[:3]]))
for r in rows:print(r)
with open('results/dataset_analysis/small_weak_areas.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
