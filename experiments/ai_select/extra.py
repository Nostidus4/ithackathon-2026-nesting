import sys;sys.argv=['x']
exec(open('experiments/ai_select/select.py').read().split("# task 3")[0].split("models={")[0])
import numpy as np
w_=w
# full-data tree root splits
for j,k in enumerate(keys+['Q/UB','types/Q']):
    a=X[w_&(y==1),j];b=X[w_&(y==0),j]
    print(k,'new-win mean %.3f base-win mean %.3f'%(a.mean(),b.mean()))
tr=tree(Xs[w_],y[w_]);
import numpy as np
# print root split by brute force
best=None
for j in range(Xs.shape[1]):
    for t in np.unique(X[w_,j])[:-1]:
        m=X[w_,j]<=t;yy=y[w_]
        e=sum(len(s)*s.mean()*(1-s.mean()) for s in (yy[m],yy[~m]) if len(s))
        if best is None or e<best[0]:best=(e,j,t,yy[m].mean(),yy[~m].mean(),m.sum())
print('root',best[1:],(keys+['Q/UB','types/Q'])[best[1]])
# same-config oracle gain in mini
def mini(d): return {s:v[0] for (s,_),v in load(R+'kas_m9/'+d+'/summary.jsonl').items()}
M={k:mini(k) for k in['mini_new_s0','mini_new_s1','mini_base_s0','mini_base_s1']}
ms=sorted(M['mini_new_s0']);U=np.array([F[s]['UB'] for s in ms],float)
g=lambda k:np.array([M[k][s] for s in ms])/U
print('oracle gain new0 vs new1 %.4f ; base0 vs base1 %.4f ; new0 vs base0 %.4f ; new1 vs base1 %.4f'%tuple(np.maximum(g(a),g(b)).mean()-(g(a).mean()) for a,b in [('mini_new_s0','mini_new_s1'),('mini_base_s0','mini_base_s1'),('mini_new_s0','mini_base_s0'),('mini_new_s1','mini_base_s1')]))
