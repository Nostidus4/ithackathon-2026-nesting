import json,numpy as np,sys
R='results/bench/'
def load(p):
    d={}
    for l in open(p):
        l=l.strip()
        if not l.startswith('{'): continue
        x=json.loads(l)
        rv=x.get('rust_validate') or {}
        d.setdefault((x['set'],x.get('cfg')),[]).append(rv.get('n') if rv.get('valid') else 0)
    return d
dv=load(R+'dev200/s0/summary.jsonl')
F=json.load(open(R+'dev200/analysis/features.json'))
sets=sorted(s for s in F if (s,'new') in dv and (s,'base') in dv)
print('n sets',len(sets))
keys=['UB','Q','types','kitA','kit_frac','maxdim_rel','minside_max_rel','concav','big_share','maxpiece_area_share']
X=np.array([[F[s][k] for k in keys]+[F[s]['Q']/F[s]['UB'], F[s]['types']/max(F[s]['Q'],1)] for s in sets],float)
UB=np.array([F[s]['UB'] for s in sets],float)
nn=np.array([dv[(s,'new')][0] for s in sets],float);nb=np.array([dv[(s,'base')][0] for s in sets],float)
rn,rb=nn/UB,nb/UB
print('new',rn.mean(),'base',rb.mean(),'oracle',np.maximum(rn,rb).mean(),'ndiff',(nn!=nb).sum(),'newwin',(nn>nb).sum(),'basewin',(nb>nn).sum())
Xs=(X-X.mean(0))/(X.std(0)+1e-9)
y=(nn>=nb).astype(float)   # 1=choose new
w=(nn!=nb)                  # train only on non-ties
def logreg(Xt,yt,l2=1.0,it=300):
    A=np.c_[np.ones(len(Xt)),Xt];b=np.zeros(A.shape[1])
    for _ in range(it):
        p=1/(1+np.exp(-A@b));g=A.T@(p-yt)+l2*np.r_[0,b[1:]];H=(A.T*(p*(1-p)))@A+l2*np.eye(len(b))+1e-6*np.eye(len(b))
        b-=np.linalg.solve(H,g)
    return lambda Z:1/(1+np.exp(-(np.c_[np.ones(len(Z)),Z]@b)))
def tree(Xt,yt,depth=2,minleaf=3):
    def build(idx,d):
        p=yt[idx].mean() if len(idx) else .5
        if d==0 or len(idx)<2*minleaf or p in(0,1): return p
        best=None
        for j in range(Xt.shape[1]):
            for t in np.unique(Xt[idx,j])[:-1]:
                L=idx[Xt[idx,j]<=t];Rr=idx[Xt[idx,j]>t]
                if len(L)<minleaf or len(Rr)<minleaf: continue
                g=sum(len(s)*(yt[s].mean()*(1-yt[s].mean())) for s in(L,Rr))
                if best is None or g<best[0]: best=(g,j,t,L,Rr)
        if best is None: return p
        return (best[1],best[2],build(best[3],d-1),build(best[4],d-1))
    T=build(np.arange(len(yt)),depth)
    def pr(Z):
        def f(t,z): return t if not isinstance(t,tuple) else f(t[2] if z[t[0]]<=t[1] else t[3],z)
        return np.array([f(T,z) for z in Z])
    return pr
def gbm(Xt,yt,n=30,lr=.2):
    # stumps boosting on logistic loss
    F0=np.log((yt.mean()+1e-3)/(1-yt.mean()+1e-3));Fv=np.full(len(yt),F0);st=[]
    for _ in range(n):
        p=1/(1+np.exp(-Fv));r=yt-p;best=None
        for j in range(Xt.shape[1]):
            for t in np.unique(Xt[:,j])[:-1]:
                m=Xt[:,j]<=t
                if m.sum()<3 or (~m).sum()<3: continue
                a,bb=r[m].mean(),r[~m].mean();e=((r[m]-a)**2).sum()+((r[~m]-bb)**2).sum()
                if best is None or e<best[0]: best=(e,j,t,a,bb)
        _,j,t,a,bb=best;st.append((j,t,a,bb));Fv+=lr*np.where(Xt[:,j]<=t,a,bb)*4
    def pr(Z):
        f=np.full(len(Z),F0)
        for j,t,a,bb in st: f+=lr*np.where(Z[:,j]<=t,a,bb)*4
        return 1/(1+np.exp(-f))
    return pr
models={'logreg':logreg,'tree_d2':tree,'gbm_stumps':gbm}
def cv_choice(mk,Xa,ya,wa,seed,k=5):
    rng=np.random.default_rng(seed);n=len(ya);ch=np.zeros(n)
    # stratified by label among all
    folds=np.zeros(n,int)
    for c in (0,1):
        idx=np.where(ya==c)[0];rng.shuffle(idx);folds[idx]=np.arange(len(idx))%k
    for f in range(k):
        tr=(folds!=f)&wa;te=folds==f
        if tr.sum()<6 or len(np.unique(ya[tr]))<2: ch[te]=1;continue
        ch[te]=mk(Xa[tr],ya[tr])(Xa[te])>=.5
    return ch
def realized(ch): return np.where(ch==1,rn,rb).mean()
out={}
rng=np.random.default_rng(0)
for name,mk in models.items():
    reps=[realized(cv_choice(mk,Xs,y,w,s)) for s in range(10)]
    # bootstrap CI over sets of paired gain vs always-new using one repeat's choices (avg over reps -> use rep0 choice mean)
    ch=cv_choice(mk,Xs,y,w,0);gain=np.where(ch==1,rn,rb)-rn
    bs=[gain[rng.integers(0,len(gain),len(gain))].mean() for _ in range(2000)]
    # permutation: shuffle labels (ties kept as is), 100 perms x 1 cv
    perm=[]
    for i in range(100):
        yp=y.copy();wi=np.where(w)[0];yp[wi]=rng.permutation(y[wi])
        perm.append(realized(cv_choice(mk,Xs,yp,w,i)))
    perm=np.array(perm);m=np.mean(reps)
    out[name]=dict(cv_mean=m,cv_sd=np.std(reps),gain_vs_new_ci=[np.percentile(bs,2.5),np.percentile(bs,97.5)],perm_mean=perm.mean(),perm_p=float((perm>=m).mean()),acc_nontie=float(((cv_choice(mk,Xs,y,w,0)==y)[w]).mean()))
    print(name,out[name])
# task 3 : seed noise on mini
def mini(d):
    return {s:v[0] for (s,_),v in load(R+'kas_m9/'+d+'/summary.jsonl').items()}
M={k:mini(k) for k in['mini_new_s0','mini_new_s1','mini_base_s0','mini_base_s1']}
ms=sorted(set.intersection(*[set(v) for v in M.values()]))
a=lambda k:np.array([M[k][s] for s in ms],float)
nn0,nn1,bb0,bb1=a('mini_new_s0'),a('mini_new_s1'),a('mini_base_s0'),a('mini_base_s1')
print('mini sets',len(ms))
sn=(nn0!=nn1).mean();sb=(bb0!=bb1).mean()
cross=[(nn0!=bb0).mean(),(nn0!=bb1).mean(),(nn1!=bb0).mean(),(nn1!=bb1).mean()]
# sign flips: does the winner flip across seed pairing?
sg=lambda x,y_:np.sign(x-y_)
s00,s11,s01,s10=sg(nn0,bb0),sg(nn1,bb1),sg(nn0,bb1),sg(nn1,bb0)
flip=((s00*s11)<0).mean()
sameconf=(np.sign(s00)==np.sign(s11)).mean()
meanabs_same=(np.abs(nn0-nn1).mean()+np.abs(bb0-bb1).mean())/2
meanabs_cross=np.mean([np.abs(nn0-bb0).mean(),np.abs(nn1-bb1).mean(),np.abs(nn0-bb1).mean(),np.abs(nn1-bb0).mean()])
# mean-over-seeds based consistent diff
dn=(nn0+nn1)/2-(bb0+bb1)/2
UBm=np.array([F[s]['UB'] if s in F else np.nan for s in ms])
noise=dict(n=len(ms),same_new=sn,same_base=sb,cross=cross,cross_mean=float(np.mean(cross)),mean_abs_same=meanabs_same,mean_abs_cross=meanabs_cross,
 winner_agree_seedpairs=float(sameconf),winner_flip=float(flip),
 s0_new_gt=int((s00>0).sum()),s0_base_gt=int((s00<0).sum()),s1_new_gt=int((s11>0).sum()),s1_base_gt=int((s11<0).sum()),
 mean_new=float((nn0+nn1).mean()/2),mean_base=float((bb0+bb1).mean()/2),
 corr_diff_s0_s1=float(np.corrcoef(nn0-bb0,nn1-bb1)[0,1]),
 ub_found=int(np.isfinite(UBm).sum()))
if np.isfinite(UBm).all():
    o=lambda x:x/UBm
    noise['ratio']=dict(new_s0=o(nn0).mean(),new_s1=o(nn1).mean(),base_s0=o(bb0).mean(),base_s1=o(bb1).mean(),
      oracle_s0=np.maximum(o(nn0),o(bb0)).mean(),oracle_s1=np.maximum(o(nn1),o(bb1)).mean(),
      # best-of-2-seeds per config (seed-selection upper bound) vs per-config-oracle
      bo2_new=np.maximum(o(nn0),o(nn1)).mean(),bo2_base=np.maximum(o(bb0),o(bb1)).mean(),oracle4=np.maximum.reduce([o(nn0),o(nn1),o(bb0),o(bb1)]).mean())
    # oracle selected on seed0, realized on seed1 (honest oracle)
    pick=(nn0>=bb0)
    noise['ratio']['oracle_s0_realized_s1']=np.where(pick,o(nn1),o(bb1)).mean()
    pick=(nn1>=bb0*0+bb1)
    noise['ratio']['oracle_s1_realized_s0']=np.where(pick,o(nn0),o(bb0)).mean()
print(json.dumps(noise,indent=1,default=float))
# dev200: simulated noise-level oracle gain inflation: expected "oracle" from pure noise
json.dump(dict(models=out,noise=noise,dev=dict(new=rn.mean(),base=rb.mean(),oracle=np.maximum(rn,rb).mean())),open(R+'ai_select/result.json','w'),indent=1,default=float)
