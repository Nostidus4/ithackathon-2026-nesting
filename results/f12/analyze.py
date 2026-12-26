import json,sys,numpy as np
from scipy import stats
R=[json.loads(l) for l in open(sys.argv[1])]
print(len(R),"units")
for r in R: print(r['mix'],r['k'],r['seed'],'pcs',r['pieces'],'L0',round(r['L0'],1),'| B2 %.2f%% ESC %.2f%% | B2slp %.2f%% ESCslp %.2f%%'%tuple((r[a]/r['L0']-1)*100 for a in ['B2','ESC','B2_slp','ESC_slp']),'valid',all(r[a+'_valid'] for a in ['B2','ESC','B2_slp','ESC_slp']))
def cmp(a,b,name):
    d=np.array([(r[b]-r[a])/r[b]*100 for r in R])   # gain of a vs b (positive = a shorter)
    se=d.std(ddof=1)/np.sqrt(len(d)); t=stats.t.ppf(.975,len(d)-1)
    print('%-18s mean %.3f%% CI [%.3f, %.3f] wins %d ties %d losses %d'%(name,d.mean(),d.mean()-t*se,d.mean()+t*se,(d>1e-4).sum(),(abs(d)<=1e-4).sum(),(d<-1e-4).sum()))
cmp('ESC','B2','ESC vs B2'); cmp('ESC_slp','B2_slp','ESC+slp vs B2+slp'); cmp('B2_slp','B2','slp on B2'); cmp('ESC_slp','B2','ESC+slp vs B2')
tot={}
for r in R:
    for m,s in r['moves'].items():
        t=tot.setdefault(m,{'tries':0,'acc':0,'best':0,'gain_pct':0,'secs':0,'invalid':0})
        for k in t: t[k]+=s[k]
for m,t in tot.items(): print(m,t,'gain/1000s %.4f%%'%(t['gain_pct']/max(t['secs'],1)*1000))
