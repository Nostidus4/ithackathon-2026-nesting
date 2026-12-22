import json,sys,statistics as st,collections
RAW=sys.argv[1]; BASE=sys.argv[2]
rows=[json.loads(l) for l in open(RAW+'/results.jsonl')]
base={r['set']:r for r in json.load(open(BASE))['baseline']}
W=collections.defaultdict(dict)  # (set,proto)->{(k,seed):width}
for r in rows: W[(r['set'],r['T'],r['k'])][r['seed']]=r['width']
sets=sorted({r['set'] for r in rows})
def best_n(widths):  # widths {k:w}; unbounded knapsack over kits, sheet 6000
    L=6000; dp=[0]*(L+1)
    for x in range(1,L+1):
        dp[x]=dp[x-1]
        for k,w in widths.items():
            if w<=x: dp[x]=max(dp[x],dp[int(x-w)]+k)  # floor-width conservative below
    return dp[L]
def n_for(widths):
    L=6000; import math
    # conservative integer DP on ceil widths
    c={k:math.ceil(w) for k,w in widths.items()}
    dp=[0]*(L+1)
    for x in range(1,L+1):
        dp[x]=dp[x-1]
        for k,w in c.items():
            if w<=x: dp[x]=max(dp[x],dp[x-w]+k)
    return dp[L]
out=[]
for proto,Ts in (('eq_compute',{2:60,4:120,8:240,12:360}),('eq_wall',{2:240,4:240,8:240,12:240})):
    print('\n##',proto,'width/kit (mm) mean over seeds; ratio vs k=2; n_seeds')
    print('set | ub n_base | k2 k4 k8 k12 | r4 r8 r12 | n(k<=4) n(all) ')
    R={4:[],8:[],12:[]}
    for s in sets:
        m={}
        for k,T in Ts.items():
            v=list(W[(s,T,k)].values())
            if v: m[k]=(sum(v)/len(v),len(v))
        if 2 not in m: continue
        pk=lambda k: f"{m[k][0]/k:.1f}({m[k][1]})" if k in m else '-'
        rr={k:m[k][0]/k/(m[2][0]/2) for k in (4,8,12) if k in m}
        for k,v in rr.items(): R[k].append(v)
        w={k:m[k][0] for k in m}
        n4=n_for({k:v for k,v in w.items() if k<=4}); na=n_for(w)
        print(f"{s} | {base[s]['ub']} {base[s]['n']} | {pk(2)} {pk(4)} {pk(8)} {pk(12)} | "+" ".join(f"{rr[k]:.3f}" if k in rr else '-' for k in (4,8,12))+f" | {n4} {na}")
    print('median ratio:',{k:round(st.median(v),4) for k,v in R.items() if v})
