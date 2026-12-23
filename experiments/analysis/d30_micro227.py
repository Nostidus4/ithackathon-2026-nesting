"""Local linearized contact test on archived 227a. Run with PYTHONPATH=experiments/v3_d30. No global optimality claim."""
from d30lib import *
from shapely.ops import nearest_points
from scipy.optimize import linprog
for mode in 'AB':
 d=json.load(open('results/bench/v3_d30/runs/227a_'+mode+'.json'))
 I=Inst(d['sid'],d['start']); it=I.items; X=extent_of(it)
 for row in d['recs']:
  if row['delta']!=.25: continue
  g,r=make_group_slab(I,it,row['xc'],row['k'])
  ps=[Polygon(i['V']) for i in it]
  tree=STRtree(ps)
  for only in [True,False]:
   for gap in [1.00101,1.00001]:
    A=[];B=[]
    ids=sorted(g);N=3*len(g)+1
    def motion(i,p):
     a=np.zeros((2,N))
     if i in g:
      off=ids.index(i)*3
      a[:,off:off+3]=[[1,0,-(p.y-it[i]['cy'])/250],[0,1,(p.x-it[i]['cx'])/250]]
     elif i in r:a[0,-1]=-1
     return a
    for i in ids:
     if only and it[i]['pid']!='piece3':continue
     for j in tree.query(ps[i],predicate='dwithin',distance=5):
      if j==i or (j in g and (only or i>j)):continue
      p,q=nearest_points(ps[i],ps[j]);dist=p.distance(q)
      normal=np.array([q.x-p.x,q.y-p.y])/dist
      A.append(normal@(motion(i,p)-motion(j,q)));B.append(dist-gap)
     for x,y in it[i]['V']:
      a=np.zeros(N);a[3*ids.index(i)+1]=1;a[3*ids.index(i)+2]=(x-it[i]['cx'])/250
      A.extend([-a,a]);B.extend([y-.002,H-.002-y])
    out=linprog([0]*(N-1)+[-1],A_ub=A,b_ub=B,bounds=[(-1,1)]*(N-1)+[(0,.25)],options={'threads':1})
    print(mode,row['xc'],'p3 only' if only else 'joint',gap,-out.fun if out.success else out.message)
    if only or not out.success: continue
    # Minimize maximum scaled motion to avoid arbitrary movement of slack pieces.
    C=np.eye(N)[:-1]
    M=np.vstack([np.column_stack([A,np.zeros(len(A))]),np.column_stack([np.vstack([C,-C]),-np.ones(2*(N-1))])])
    reg=linprog([0]*N+[1],A_ub=M,b_ub=list(B)+[0]*(2*N-2),bounds=[(-1,1)]*(N-1)+[(-out.fun,-out.fun),(0,1)],options={'threads':1})
    if reg.success:out.x=reg.x[:-1]
    for f in [1,.8,.5,.25,.1,.05,.01,0]:
     v=out.x*f
     moved=[]
     for i,t in enumerate(it):
      if i in g:
       off=ids.index(i)*3
       moved.append(Polygon(I.pose(t['pid'],t['cx']+v[off],t['cy']+v[off+1],t['th']+v[off+2]/250)))
      else: moved.append(Polygon(t['V']-[v[-1] if i in r else 0,0]))
     if any(min(moved[i].bounds[0],moved[i].bounds[1],H-moved[i].bounds[3],X-v[-1]-moved[i].bounds[2])<.002-1e-8 for i in ids): continue
     test=STRtree(moved)
     if all(len(test.query(p,predicate='dwithin',distance=gap-.00001))==1 for p in moved):
      print('  exact geometry witness mm',v[-1]);break
