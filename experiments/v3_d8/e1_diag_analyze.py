import json,os,statistics as st
O='results/bench/v3_d8/e1'
plan={p['name']:p for p in json.load(open(f'{O}/plan.json'))}
def rd(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
def dens(r): p=plan[r['set']]; return p['c']*p['area']/(1500*r['width'])
def at(tr,t):
    w=None
    for a,b in tr:
        if a<=t: w=b
    return w
arms=['cold','warm','warm_f0.1','warm_f0']
L=['| type | lattice finite (start) | cold | warm explore 0.5 | warm explore 0.1 | warm compress-only | f0: width at 0.05/1/5 s (seed 0) |','|---|---|---|---|---|---|---|']
allr={a:[] for a in arms}
for n,p in plan.items():
    row=[n[5:], f"{p['lat_strip_dens']:.3f}"]
    for arm in arms:
        rs=sorted([r for r in rd(f'{O}/{arm}/results.jsonl') if r['set']==n],key=lambda r:r['seed'])
        row.append('/'.join(f"{dens(r):.3f}" for r in rs)); allr[arm]+=[dens(r) for r in rs]
    r=[r for r in rd(f'{O}/warm_f0/results.jsonl') if r['set']==n and r['seed']==0]
    row.append('/'.join(str(round(at(r[0]['trace'],t))) for t in (0.05,1,5)) if r else '')
    L.append('| '+' | '.join(row)+' |')
L.append('| median | | '+' | '.join(f"{st.median(allr[a]):.3f}" for a in arms)+' | |')
open(f'{O}/table_diag.md','w').write('\n'.join(L)); print('\n'.join(L))
