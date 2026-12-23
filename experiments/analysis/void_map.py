import json, sys, time
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
R='/Users/mac/Documents/ITHackathon'
H=1500.0
BANDS=[0,75,150,300,600,900,1200,1350,1425,1500]
RADII=[2,5,10,20,40]
sets=json.load(open(R+'/results/dataset_analysis/dev50.json'))['sets']
util={r['set']:r['util'] for r in json.load(open(R+'/results/dataset_analysis/dev50.json'))['baseline']}

def analyse(s):
    t0=time.time()
    pl=json.load(open(f'{R}/results/bench/dev200/s0/new/{s}.json'))['placements']
    polys=[Polygon(p['vertices']) for p in pl]
    types=[p['piece_id'] for p in pl]
    nk=len({p['set_id'] for p in pl})
    xmin=min(p.bounds[0] for p in polys); X=max(p.bounds[2] for p in polys)
    ymin=min(p.bounds[1] for p in polys); ymax=max(p.bounds[3] for p in polys)
    # verification
    tree=STRtree(polys); ov=0
    for i,p in enumerate(polys):
        for j in tree.query(p):
            if j>i and p.intersection(polys[j]).area>1e-3: ov+=1
    inside = xmin>=-1e-6 and ymin>=-1e-6 and ymax<=H+1e-6 and X<=6000+1e-6
    U=unary_union(polys); rect=box(0,0,X,H); A=rect.area
    area=sum(p.area for p in polys)
    out={'set':s,'util':util[s],'n_kits':nk,'X_used':X,'density':area/A,'overlaps':ov,'inside':bool(inside)}
    # bands
    bd=[]
    for a,b in zip(BANDS[:-1],BANDS[1:]):
        bb=box(0,a,X,b); bd.append(U.intersection(bb).area/bb.area)
    out['band_density']=bd
    # x profile
    xs=np.arange(0,X,25.0); prof=[]
    for x in xs:
        bb=box(x,0,min(x+25,X),H); prof.append(U.intersection(bb).area/bb.area)
    prof=np.array(prof); out['xprof_cv']=float(prof.std()/prof.mean())
    def win(a,b):
        bb=box(max(a,0),0,min(b,X),H); return U.intersection(bb).area/bb.area
    out['left150']=win(0,150); out['right150']=win(X-150,X); out['mid']=win(150,X-150)
    # sliding 150-wide windows (step 25) interior: min and number of windows below mid-0.05
    k=6; sm=np.convolve(prof,np.ones(k)/k,'valid')
    out['win150_min']=float(sm.min()); out['win150_p10']=float(np.percentile(sm,10))
    # seam detection: autocorrelation period
    p0=prof-prof.mean(); ac=np.correlate(p0,p0,'full')[len(p0)-1:]; ac=ac/ac[0]
    lo=int(300/25); hi=min(int(X/2/25),len(ac)-1)
    if hi>lo+2:
        per=(lo+int(np.argmax(ac[lo:hi])))*25; out['ac_period']=per; out['ac_peak']=float(ac[per//25])
    # void
    V=rect.difference(U); va=V.area; out['void_area_share']=va/A
    sp={}
    for r in RADII:
        o=V.buffer(-r).buffer(r); sp[r]=o.area/va
    out['void_open_survive']=sp
    per=sum(p.length for p in polys); out['gap_loss_share']=per*0.5/A
    # concavity
    ut=[p.area for p in polys]
    kit=sum(p.area for p in polys)/nk  # per-kit area
    tarea={}
    for t,p in zip(types,polys): tarea[t]=p.area
    cls={}
    for t,a in tarea.items(): sh=a/kit; cls[t]='large' if sh>=.05 else ('medium' if sh>=.01 else 'small')
    conc={'large':0.,'medium':0.,'small':0.}
    for i,p in enumerate(polys):
        c=p.convex_hull.difference(p)
        if c.area<1e-6: continue
        cand=[j for j in tree.query(c) if j!=i]
        occ=unary_union([polys[j] for j in cand]).intersection(c).area if cand else 0
        conc[cls[types[i]]]+=(c.area-occ)
    out['unfilled_concavity_share']={k:v/A for k,v in conc.items()}
    out['unfilled_concavity_total_share']=sum(conc.values())/A
    out['secs']=time.time()-t0
    return out

res=[]
for s in sets:
    try: r=analyse(s)
    except Exception as e: print(s,'ERR',e); continue
    res.append(r); print(s,round(r['secs'],1),round(r['density'],3),r['overlaps'],r['inside'],flush=True)

def agg(rs):
    m=lambda f:float(np.mean([f(r) for r in rs]))
    a={'n':len(rs),'util':m(lambda r:r['util']),'density_in_used':m(lambda r:r['density']),'X_used':m(lambda r:r['X_used']),
       'band_density':[float(np.mean([r['band_density'][i] for r in rs])) for i in range(9)],
       'left150':m(lambda r:r['left150']),'right150':m(lambda r:r['right150']),'mid':m(lambda r:r['mid']),
       'xprof_cv':m(lambda r:r['xprof_cv']),'win150_min':m(lambda r:r['win150_min']),'win150_p10':m(lambda r:r['win150_p10']),
       'void_share':m(lambda r:r['void_area_share']),
       'void_open_survive':{str(k):m(lambda r:r['void_open_survive'][k]) for k in RADII},
       'gap_loss_share':m(lambda r:r['gap_loss_share']),
       'unfilled_concavity':{k:m(lambda r:r['unfilled_concavity_share'][k]) for k in ['large','medium','small']},
       'unfilled_concavity_total':m(lambda r:r['unfilled_concavity_total_share'])}
    bw=np.array(a['band_density']); w=np.array([75,75,150,300,300,300,150,75,75.])
    bulk=(bw[3:6]*w[3:6]).sum()/w[3:6].sum()
    wall=(bw[[0,1,2,6,7,8]]*w[[0,1,2,6,7,8]]).sum()/w[[0,1,2,6,7,8]].sum()
    a['bulk_density_300_1200']=float(bulk); a['wall150_density']=float(wall)
    a['wall_excess_loss_pp']=float((bulk-wall)*300/1500*100)
    X=a['X_used']; a['end_loss_pp']=float(max(0,(a['mid']-(a['left150']+a['right150'])/2)*300/X)*100)
    vs=a['void_share']; sv=a['void_open_survive']
    a['narrow_lt20_pp']=float(vs*(1-sv['10'])*100); a['narrow_lt4_pp']=float(vs*(1-sv['2'])*100)
    a['wide_ge40_pp']=float(vs*sv['20']*100); a['wide_ge80_pp']=float(vs*sv['40']*100)
    a['gap_pp']=a['gap_loss_share']*100; a['void_pp']=vs*100
    a['concavity_pp']=a['unfilled_concavity_total']*100
    d=a['density_in_used']
    a['bound_a_wall_to_bulk']=float(d+a['wall_excess_loss_pp']/100)
    a['bound_b_fill_wide40']=float(d+a['wide_ge40_pp']/100)
    a['bound_ab_naive_sum']=float(d+(a['wall_excess_loss_pp']+a['wide_ge40_pp'])/100)
    return a
order=sorted(res,key=lambda r:r['util'])
out={'per_set':[{k:v for k,v in r.items()} for r in res],'all50':agg(res),'bottom10':agg(order[:10]),'top10':agg(order[-10:]),
     'bottom10_sets':[r['set'] for r in order[:10]],'top10_sets':[r['set'] for r in order[-10:]]}
json.dump(out,open(R+'/results/dataset_analysis/void_map.json','w'),indent=1)
for k in ['all50','bottom10','top10']:
    print(k,json.dumps(out[k],indent=0))
