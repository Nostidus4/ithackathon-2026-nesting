"""Statistics of issue #80 from results/f20/runs.jsonl (all runs of f20_limit.py, without coordinates): python finals/experiments/f20_stats.py
95 % t intervals over orders (n = orders), after averaging the seeds of each order."""
import json,glob,os,numpy as np
from scipy.stats import t as td
R={}
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../results/f20/runs.jsonl')):
    r=json.loads(l); R.setdefault((r['key'],r['start'],r['T'],r['seed']),r) if r.get('valid') else print('failed',r['key'],r['start'],r['seed'])
R=list(R.values()); O=['228','9968','V3207-BLUE','232161','Z80252']; print(len(R),'valid runs; worst overlap',max(r['overlap'] for r in R),'outside',max(r['outside'] for r in R))
def ci(x,l=''):
    x=np.array(x,float); x=x[~np.isnan(x)]; n=len(x); h=td.ppf(.975,n-1)*x.std(ddof=1)/n**.5; print(f'{l:46s} n={n} {x.mean():+.2f} [{x.mean()-h:+.2f}; {x.mean()+h:+.2f}]',np.round(x,2))
# best known 4-set marker per order over every real-piece run
best={}
for r in R:
    p=r['key'].split('/')
    if len(p)==2 or p[2]=='none0' or p[2].startswith('st'): best[r['name']]=max(best.get(r['name'],(0,0)),(round(r['util'],2),r['src']))
print('best known k4',best)
def e(o,kind,start,T,f=np.mean):
    v=[100*(r['L']/r['L_known']-1) for r in R if r['key']==f'{o}/k4/{kind}' and r['start']==start and r['T']==T]; return f(v) if v else np.nan
for kind in ('none0','own199','own90','own92','cut95'):
    for st,T in (('fresh',240),('fresh',960),('big',240),('pin',240)):
        x=[e(o,kind,st,T) for o in O]
        if np.sum(~np.isnan(x))>1: ci(x,f'{kind} {st} T{T} longer than known %')
        elif np.sum(~np.isnan(x)): print(kind,st,T,np.round(x,2))
own=lambda st,T:[np.nanmean([e(o,'own90',st,T),e(o,'own92',st,T)]) if not (np.isnan(e(o,'own90',st,T)) and np.isnan(e(o,'own92',st,T))) else np.nan for o in O]
ci(own('fresh',240),'own90/92 fresh'); ci(own('pin',240),'own90/92 pin') if not np.isnan(own('pin',240)).all() else None
for k in ('none0','own199','cut95'):
    d=[e(o,k,'fresh',240)-e(o,k,'pin',240) for o in O]
    if np.sum(~np.isnan(d))>1: ci(d,f'{k}: fresh minus pin (structure part)')
ci([e(o,'own199','fresh',240)-e(o,'none0','fresh',240) for o in O],'own199 minus control, fresh 240'); ci([e(o,'own199','fresh',240)-e(o,'own199','fresh',960) for o in O],'own199 240 minus 960')
# rigorous on real pieces: 8 / 12 sets against 2 / 3 copies of the best 4-set marker
B=[r for r in R if r['src'].startswith('f20-b')]; u=lambda o,t,f='util':np.mean([r[f] for r in B if r['key']==f'{o}/k4'+t] or [np.nan])
for t in ('/sets8','/sets12'): ci([best[o][0]-u(o,t) for o in O],f'{t}: points below copies of best k4')
import collections
def pair(t):
    out=[]
    for o in O:
        a={r['seed']:r for r in B if r['key']==f'{o}/k4'}; b={r['seed']:r for r in B if r['key']==f'{o}/k4{t}'}; s=set(a)&set(b); out.append(np.mean([b[i]['util']-a[i]['util'] for i in s]) if s else np.nan)
    return out
for t in ('/hull','/nosmall','/small2','/w110','/w150','/rot15','/sets1','/sets2','/sets8','/sets12'): ci(pair(t),f'B {t} minus base, points ({len({r["seed"] for r in B if r["key"].endswith(t)})} seeds)')
ci([np.mean([100*r['area_orig']/(r['L']*r['W']) for r in B if r['key']==f'{o}/k4/hull'])-u(o,'') for o in O],'B hull, original area')
