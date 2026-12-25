import json,sys,math,random,statistics as st
base='results/bench/v5_p14_knobs/'
def load(p):
    d={}
    for l in open(p):
        r=json.loads(l); d[(r['set'],r['seed'])]=(r['sp_width'],r['evals'])
    return d
ctrl=load(base+'ctrl/results.jsonl') if len(sys.argv)<3 else load(sys.argv[2])
arms=sys.argv[1].split(',')
random.seed(1)
for a in arms:
    try: d=load(base+a+'/results.jsonl')
    except Exception as e: print(a,'missing'); continue
    ks=[k for k in d if k in ctrl]
    lr=[math.log(d[k][0]/ctrl[k][0]) for k in ks]
    er=[d[k][1]/ctrl[k][1] for k in ks]
    bs=sorted(st.median(random.choices(lr,k=len(lr))) for _ in range(5000))
    m=st.median(lr)
    print(f"{a:12s} n={len(ks)} med={math.exp(m):.4f} CI=[{math.exp(bs[125]):.4f},{math.exp(bs[4874]):.4f}] narrower={sum(x<0 for x in lr)}/{len(lr)} evals={st.median(er):.3f}")
