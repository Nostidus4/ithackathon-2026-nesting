import json,sys,itertools,statistics as st
from collections import defaultdict
rows=[json.loads(l) for l in open('results/bench/race/traj/results.jsonl')]
def W(tr,t):
    w=None
    for (tt,ww) in tr:
        if tt<=t: w=ww
    return w
def rank(x):
    o=sorted(range(len(x)),key=lambda i:x[i]);r=[0]*len(x);i=0
    while i<len(o):
        j=i
        while j+1<len(o) and x[o[j+1]]==x[o[i]]: j+=1
        for q in range(i,j+1): r[o[q]]=(i+j)/2
        i=j+1
    return r
def spear(a,b):
    ra,rb=rank(a),rank(b);ma=st.mean(ra);mb=st.mean(rb)
    n=sum((x-ma)*(y-mb) for x,y in zip(ra,rb));d=(sum((x-ma)**2 for x in ra)*sum((y-mb)**2 for y in rb))**.5
    return n/d if d else float('nan')
g=defaultdict(dict)
for r in rows: g[(r['set'],r['k'])][r['seed']]=r
T0=[10,15,20,30]
print("groups",len(g),"runs",len(rows))
print("final width spread per (set,k): mean cv%, (max-min)/mean%")
fin={}
for key,d in sorted(g.items()):
    f=[W(r['trace'],80) for r in d.values()]
    fin[key]=f
    print(key,len(f),"mean %.1f cv %.2f%% range %.2f%%"%(st.mean(f),100*st.pstdev(f)/st.mean(f),100*(max(f)-min(f))/st.mean(f)))
# correlation: within-group (rank) pooled, per k
for k in (1,2):
  for t0 in T0:
    cs=[]; 
    for key,d in g.items():
        if key[1]!=k: continue
        seeds=sorted(d)
        a=[W(d[s]['trace'],t0) for s in seeds]; b=[W(d[s]['trace'],80) for s in seeds]
        if None in a: continue
        cs.append(spear(a,b))
    print("k",k,"t0",t0,"spearman per set:",["%.2f"%c for c in cs],"mean %.2f"%st.mean(cs))
# simulation: normalised by group mean of final width. Race with n seeds, choose argmin W(t0), report W(t_cont) of chosen
import random
def sim(k,n,t0,tcont,rep=4000):
    gain=[];base=[]
    for key,d in g.items():
        if key[1]!=k: continue
        seeds=sorted(d); m=st.mean(fin[key])
        for _ in range(rep//10):
            sub=random.sample(seeds,n)
            a=[W(d[s]['trace'],t0) for s in sub]
            if None in a: continue
            bi=sub[min(range(n),key=lambda i:a[i])]
            w=W(d[bi]['trace'],tcont)
            ref=W(d[random.choice(seeds)]['trace'],80)
            gain.append((ref-w)/m); 
    return 100*st.mean(gain)
random.seed(1)
print("\nGain (% of width; + = race narrower than single full-80s seed) pick best of n at t0, take chosen seed's own-time width at tcont")
for k in (1,2):
  for n in (2,4,8):
    for t0 in (10,15,20):
      out=[]
      for tc in (80,80-(n-1)*t0 if n>1 else 80):
          out.append(sim(k,n,t0,max(tc,t0)))
      print("k",k,"n",n,"t0",t0,"free-cont(tc=80) %.2f%%  equal-slot(tc=%d) %.2f%%"%(out[0],80-(n-1)*t0,out[1]))
print("\nbest-of-n at full length (4 seeds full, ceiling for 'more seeds'):")
for k in (1,2):
  for n in (1,2,4,8):
    v=[]
    for key,d in g.items():
        if key[1]!=k: continue
        f=fin[key];m=st.mean(f)
        # expected min of n of 8 by enumeration
        c=list(itertools.combinations(range(len(f)),n)); v.append(100*(st.mean(f)-st.mean(min(f[i] for i in cc) for cc in c))/m)
    print("k",k,"best-of",n,"gain vs single %.2f%%"%st.mean(v))
