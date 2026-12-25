import json,glob,sys,collections,statistics as st
R='/Users/mac/Documents/ITHackathon/results/bench/ceiling_probe'
D='/Users/mac/Documents/ITHackathon/data/official_repo/train'
def area(p):
    v=p['vertices'];return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v))))/2
def akit(s):
    d=json.load(open(f'{D}/{s}.json'));return sum(area(p)*p['quantity'] for p in d['pieces'])
rows=collections.defaultdict(list);TR=[]
for f in glob.glob(R+'/*/results.jsonl'):
    tag=f.split('/')[-2]
    for l in open(f):
        r=json.loads(l);rows[('gap001' if tag.startswith('gap001') else 'gap1',r['T'],r['set'])].append((r['seed'],r['width'],r['k']))
        tr=r['trace'];off=r['width']-r['sp_width']
        def wat(t):
            c=[w for tt,w in tr if tt<=t];return (c[-1]+off) if c else float('nan')
        TR.append((tag,r['set'],r['seed'],r['T'],[round(wat(r['T']*f)/r['k'],1) for f in (.25,.5,.75,1.0)],round(r['t_last_improve'],1)))
A={}
for (tag,T,s),v in sorted(rows.items()):
    A.setdefault(s,akit(s))
    ws=[w for _,w,_ in v];k=v[0][2]
    d=lambda w:k*A[s]/(1500*w)
    print(f"{tag:8s} T={T:4d} {s} k={k} n={len(ws)} width/kit best={min(ws)/k:7.2f} mean={st.mean(ws)/k:7.2f} sd={(st.pstdev(ws)/k if len(ws)>1 else 0):5.2f} dens best={d(min(ws)):.4f} mean={d(st.mean(ws)):.4f} kits_best~{int(6000//(min(ws)/k))}")

print('\nTRACE width/kit at 25/50/75/100% of T, last-improve time')
for x in sorted(TR):print(*x)
