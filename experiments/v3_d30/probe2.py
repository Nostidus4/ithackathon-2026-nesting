import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30run import *
import d30lib
inst=Inst('000227','results/bench/v3_d30/ctrl/c227a_5.json'); items=inst.items; X=extent_of(items); rng=random.Random(3)
d=float(sys.argv[1]); xc=3700.0; k=8
grp,right=make_group_slab(inst,items,xc,k)
print('small types (qty*area):',sorted(inst.small),' old:',sorted(inst.small_old))
print('group',[(items[i]['pid']) for i in grp])
polys={i:(Polygon(items[i]['V']+np.array([20.0,0])) if i in right else Polygon(items[i]['V'])) for i in range(len(items)) if i not in grp}
need={}
for i in grp: need[items[i]['pid']]=need.get(items[i]['pid'],0)+1
gx0=min(items[i]['V'][:,0].min() for i in grp); gx1=max(items[i]['V'][:,0].max() for i in grp)
win=(max(0,gx0-100),min(X-d,gx1-d+100))
angles={pid:cluster_angles(inst,items,pid,[items[i]['th'] for i in grp if items[i]['pid']==pid],rng) for pid in need}
cands=gen_candidates(inst,items,grp,list(polys.values()),win,X-d,angles,rng,delta_hint=0.25)
orig={pid:[(items[i]['cx'],items[i]['cy'],items[i]['th']) for i in grp if items[i]['pid']==pid] for pid in need}
for pid,l in cands.items():
    far=[c for c in l if all(math.hypot(c[0]-o[0],c[1]-o[1])>20 or abs((c[2]-o[2]+math.pi)%(2*math.pi)-math.pi)>math.radians(15) for o in orig[pid])]
    print(pid,'need',need[pid],'cands',len(l),'far',len(far),'area',round(inst.area[pid]),'qty',inst.qty[pid])
for nf,tl in [(0,20),(1,20),(2,20)]:
    st,ch,stats=solve_cpsat(cands,need,tl,2,orig=orig,nfar=nf)
    print('nfar',nf,st,stats)
print('--- identity check')
fx=Fixed(list(polys.values()))
for i in grp:
    it=items[i]; P=Polygon(it['V']); inc=any(abs(c[0]-it['cx'])<1e-6 and abs(c[1]-it['cy'])<1e-6 for c in cands[it['pid']])
    print(it['pid'],'ok',fx.ok(P,X-d),'in cands',inc)
for i in grp:
    it=items[i]
    if it['pid']=='piece0':
        P=Polygon(it['V']); print('bounds',P.bounds, 'X',X)
        print([ (round(P.distance(q),4)) for q in polys.values() if P.distance(q)<2])
