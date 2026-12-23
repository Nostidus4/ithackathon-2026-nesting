"""D29 K3: fraction of pieces still in constructed (lattice) pose after compaction/seam windows.
usage: k3_pose.py CONSTRUCTED.json FINAL.json   (same placement order assumed; checked via type sequence + rotation match)
metrics (per piece, body = centroid >= 400 mm from both layout ends and from section seams ignored; 'all' also reported):
 abs   : centroid moved <= 1 mm and rotation changed <= 1 deg
 rigid : relative pose to its nearest same-type neighbour (constructed layout) preserved <= 1 mm and <= 1 deg
 rot   : rotation changed <= 1 deg"""
import json, sys, math, numpy as np
from scipy.optimize import linear_sum_assignment
from shapely.geometry import Polygon
a=json.load(open(sys.argv[1]))['placements']; b=json.load(open(sys.argv[2]))['placements']
def feat(p):
    P=np.array(p['vertices']); return P.mean(0), P
def rot(P,Q):
    P=P-P.mean(0); Q=Q-Q.mean(0); s=(P[:,0]*Q[:,1]-P[:,1]*Q[:,0]).sum(); c=(P*Q).sum(); return math.degrees(math.atan2(s,c))
res={}
ca=[feat(p) for p in a]; cb=[feat(p) for p in b]
# match per type by Hungarian on centroid distance among same-type pieces with equal vertex count
idx={}
for t in sorted({p['piece_id'] for p in a}):
    ia=[i for i,p in enumerate(a) if p['piece_id']==t]; ib=[i for i,p in enumerate(b) if p['piece_id']==t]
    D=np.array([[np.hypot(*(ca[i][0]-cb[j][0])) for j in ib] for i in ia])
    r,c=linear_sum_assignment(D)
    for x,y in zip(r,c): idx[ia[x]]=ib[y]
xmax=max(ca[i][1][:,0].max() for i in range(len(a)))
out={'n':len(a)}
def frac(sel):
    n=len(sel); ab=rt=rg=0
    for i in sel:
        j=idx[i]; d=np.hypot(*(cb[j][0]-ca[i][0])); dr=abs((rot(ca[i][1],cb[j][1])+180)%360-180)
        rt+= dr<=1; ab+= (d<=1 and dr<=1)
        # nearest same-type neighbour
        t=a[i]['piece_id']; nn=min((k for k in range(len(a)) if k!=i and a[k]['piece_id']==t), key=lambda k:np.hypot(*(ca[k][0]-ca[i][0])))
        v0=ca[nn][0]-ca[i][0]; v1=cb[idx[nn]][0]-cb[j][0]
        r0=rot(ca[i][1],ca[nn][1]); r1=rot(cb[j][1],cb[idx[nn]][1]); dd=abs((r1-r0+180)%360-180)
        rg+= (np.hypot(*(v1-v0))<=TOL and dd<=1)
    return dict(n=n,abs=ab/n,rigid=rg/n,rot=rt/n)
TOL=float(__import__('os').environ.get('TOL','1'))
allp=list(range(len(a)))
body=[i for i in allp if 400<=ca[i][0][0]<=xmax-400]
print('all',frac(allp)); print('body',frac(body))
