import json, numpy as np
R = list(json.load(open('../../results/bench/v3_d7c/finite_0.json')).values())
W = ['6000x1500','3000x1500','1500x1500','6000x750','6000x500']
print(len(R),'types')
base = {r['set']: r for r in json.load(open('/Users/mac/Documents/ITHackathon/results/dataset_analysis/dev50.json'))['baseline']}
cls = [('3-8%',.03,.08),('8-15%',.08,.15),('15-30%',.15,.30),('>=30%',.30,2)]
print('| class | #types | inf | D6 strip6000 | '+' | '.join(W)+' |'); print('|'+'---|'*(4+len(W)))
def row(n,g):
    a=lambda f: np.mean([f(t) for t in g])
    print(f"| {n} | {len(g)} | {a(lambda t:t['inf']):.3f} | {a(lambda t:t['d6strip']['6000']):.3f} | "+' | '.join(f"{a(lambda t:t[w]['dens']):.3f}" for w in W)+' |')
for n,lo,hi in cls: row(n,[t for t in R if lo<=t['share']<hi])
row('all (mean)',R)
print()
print('| set | #types | covered share | util base | inf | '+' | '.join(W)+' |'); print('|'+'---|'*(5+len(W)))
for s in sorted({t['set'] for t in R}):
    g=[t for t in R if t['set']==s]; sh=np.array([t['share'] for t in g]); w=sh/sh.sum()
    aw=lambda f: float(np.sum(w*np.array([f(t) for t in g])))
    print(f"| {s} | {len(g)} | {sh.sum():.2f} | {base[s]['util']:.3f} | {aw(lambda t:t['inf']):.3f} | "+' | '.join(f"{aw(lambda t:t[x]['dens']):.3f}" for x in W)+' |')
print('n types >=0.88 at 6000x1500:', sum(t['6000x1500']['dens']>=0.88 for t in R), ' >=0.836:', sum(t['6000x1500']['dens']>=0.836 for t in R))
print('max', max((t['6000x1500']['dens'],t['set'],t['type']) for t in R))
print('mean D7 single (0.649) vs here', np.mean([t['6000x1500']['dens'] for t in R]))
