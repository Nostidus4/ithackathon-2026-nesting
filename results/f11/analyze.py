import json,sys,numpy as np
from scipy import stats
R=[json.loads(l) for l in open(sys.argv[1])]
print(len(R),"units")
for r in R: print(r['mix'],r['k'],r['rep'],'T',r['T'],'pool',round(r['pool_best'],1),' '.join(f"{a}:{(r[a]/r['pool_best']-1)*100:+.2f}%" for a in ['A','B1','B2','C']),'inv',r['invalid'],'kid est',[round(k['est_len']/r['pool_best'],3) for k in r['kids']][:6],'valid',all(r[a+'_valid'] for a in ['A','B1','B2','C']))
g={a:np.array([(r['pool_best']-r[a])/r['pool_best']*100 for r in R]) for a in ['A','B1','B2','C']}
for a,v in g.items(): print(a,'mean gain %.3f%%'%v.mean(),'wins vs pool',(v>1e-6).sum())
for o in ['A','B1','B2']:
    d=g['C']-g[o]; se=d.std(ddof=1)/np.sqrt(len(d)); t=stats.t.ppf(.975,len(d)-1)
    print('C-%s mean %.3f%% CI [%.3f, %.3f] C wins %d ties %d losses %d'%(o,d.mean(),d.mean()-t*se,d.mean()+t*se,(d>1e-6).sum(),(abs(d)<=1e-6).sum(),(d<-1e-6).sum()))
