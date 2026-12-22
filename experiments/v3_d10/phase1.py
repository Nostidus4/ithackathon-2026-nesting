"""Phase 1: rho_col per type for all types with share>=2% in dev50 sets. usage: phase1.py out.jsonl [Wb]"""
import json,sys,os,time
from multiprocessing import Pool
from shapely.geometry import Polygon
import pat
R='/Users/mac/Documents/ITHackathon/'
def tasks():
    d=json.load(open(R+'results/dataset_analysis/dev50.json'))
    out=[]
    for row in d['baseline']:
        s=row['set']; inst=json.load(open(R+f'data/official_repo/train/{s}.json'))
        if any('radius' in pc or 'vertices' not in pc for pc in inst['pieces']): continue
        ps=[(pc['id'],pc['quantity'],Polygon(pc['vertices'])) for pc in inst['pieces']]
        Ak=sum(q*p.area for _,q,p in ps)
        for i,(pid,q,p) in enumerate(ps):
            sh=q*p.area/Ak
            if sh>=0.02: out.append((s,i,pid,q,sh,p.area))
        out=sorted(out,key=lambda x:(x[0],-x[4]))
    return out
def work(a):
    s,i,pid,q,sh,area,Wb=a
    inst=json.load(open(R+f'data/official_repo/train/{s}.json'))
    p=Polygon(inst['pieces'][i]['vertices'])
    t=time.time()
    try:
        r,info=pat.search_type(p,Wb=Wb)
        ok,md=pat.verify(pat.build(p,info,Wb),Wb) if info else (False,0)
    except Exception as e:
        return dict(set=s,idx=i,pid=pid,err=str(e))
    return dict(set=s,idx=i,pid=pid,q=q,share=sh,area=area,Wb=Wb,rho=r,info=info,verified=bool(ok),mind=md,sec=time.time()-t)
if __name__=='__main__':
    out=sys.argv[1]; Wb=float(sys.argv[2]) if len(sys.argv)>2 else 1500.0
    T=[t+(Wb,) for t in tasks()]
    done=set()
    if os.path.exists(out):
        for l in open(out): r=json.loads(l); done.add((r['set'],r['idx']))
    T=[t for t in T if (t[0],t[1]) not in done]
    print(len(T),'tasks',flush=True)
    with Pool(4) as pool, open(out,'a') as f:
        for r in pool.imap_unordered(work,T):
            f.write(json.dumps(r)+'\n'); f.flush()
