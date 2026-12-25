import json, os, math, random, statistics as st, sys
import numpy as np
sys.path.insert(0, os.path.abspath('../../src'))
from nesting.instance import load_instance
from nesting.validate import validate
R = os.path.abspath('../../results/bench/v5_p2_dimer'); E = R + '/e2'
TR = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
SEL = json.load(open(R + '/selected.json'))
def rd(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
A = {(r['set'], r['seed']): r for r in rd(E + '/A/results.jsonl')}
B = {(r['set'], r['seed']): r for r in rd(E + '/B/results.jsonl')}
C = {(r['set'], r['seed']): r for r in rd(E + '/C/results.jsonl')}
keys = sorted(set(A) & set(B) & set(C))
def boot(x, n=10000, rng=random.Random(1)):
    ms = sorted(st.median(rng.choices(x, k=len(x))) for _ in range(n)); return ms[int(.025*n)], ms[int(.975*n)]
def fname(arm, s, sd):
    k = f'{s}_k2_T60_s{sd}'
    return {'A': f'{E}/A/blocks/{k}.json', 'B': f'{E}/B/blocks/{k}_dimer.json', 'C': f'{E}/C/blocks/{k}.json'}[arm], \
           {'A': f'{E}/A/official/{k}.json', 'B': f'{E}/B/official/{k}_dimer.json', 'C': f'{E}/C/official/{k}.json'}[arm]
def retention(rows, types):
    tot = a = 0
    for ti in types:
        P = [(r[2], r[3], r[4]) for r in rows if r[1] == ti]
        if len(P) < 2: continue
        for i, (th, x, y) in enumerate(P):
            _, j = min((math.hypot(x2-x, y2-y), j) for j, (_, x2, y2) in enumerate(P) if j != i)
            rel = math.degrees(P[j][0] - th) % 360; tot += 1
            if abs(rel - 180) <= 2: a += 1
    return tot, a
ret = {x: [0, 0] for x in 'ABC'}; retall = {x: [0, 0] for x in 'ABC'}
val = {x: dict(n=0, ok=0, mingap=1e9, bad=[]) for x in 'ABC'}
L = ['| set | seed | sel types | A prod w | B dimer w | C free w | B/A | B/C | C/A |', '|---|---|---|---|---|---|---|---|---|']
rBA, rBC, rCA = [], [], []
cache = {}
for (s, sd) in keys:
    ba, bc, ca = B[(s, sd)]['width']/A[(s, sd)]['width'], B[(s, sd)]['width']/C[(s, sd)]['width'], C[(s, sd)]['width']/A[(s, sd)]['width']
    rBA.append(ba); rBC.append(bc); rCA.append(ca)
    L.append(f"| {s[4:]} | {sd} | {SEL[s]} | {A[(s,sd)]['width']:.1f} | {B[(s,sd)]['width']:.1f} | {C[(s,sd)]['width']:.1f} | {ba:.4f} | {bc:.4f} | {ca:.4f} |")
    inst = cache.setdefault(s, load_instance(f'{TR}/{s}.json'))
    tot = sum(q['quantity']*0 for q in [])  # placeholder
    big = [i for i, v in enumerate(json.load(open(f'{TR}/{s}.json'))['pieces']) if i in SEL[s]]
    for x in 'ABC':
        bf, of = fname(x, s, sd)
        rows = json.load(open(bf)); t, a = retention(rows, big); ret[x][0] += t; ret[x][1] += a
        out = json.load(open(of))
        v = validate(inst, out)
        val[x]['n'] += 1; val[x]['ok'] += int(v['valid'] and v.get('n') == 2)
        if v.get('min_gap_found') is not None: val[x]['mingap'] = min(val[x]['mingap'], v['min_gap_found'])
        if not (v['valid'] and v.get('n') == 2): val[x]['bad'].append((s, sd, v.get('error_codes')))
def summ(name, x):
    lo, hi = boot(x); return f'{name}: n={len(x)} median {st.median(x):.4f} CI95 [{lo:.4f}, {hi:.4f}] mean {st.mean(x):.4f} narrower {sum(v<1 for v in x)}/{len(x)}', st.median(x), hi
L.append('')
for nm, x in (('B/A (gate: seeded vs production default)', rBA), ('B/C (seeded vs matched free-rotation default)', rBC), ('C/A (free vs production orient schedule)', rCA)):
    t, m, hi = summ(nm, x); L.append(t)
    if nm.startswith('B/'):
        L.append(f'  verdict: ' + ('GO' if m <= 0.990 and hi < 1.0 else 'KILL' if m >= 0.997 else 'INCONCLUSIVE'))
L.append('')
for x in 'ABC':
    t, a = ret[x]; L.append(f'retention arm {x}: selected-type pieces {t}, nearest same-type nbr at rel rot 180+-2: {a/max(t,1):.3f}')
for x in 'ABC':
    v = val[x]; L.append(f"validation arm {x}: {v['ok']}/{v['n']} valid (official validator, 2 complete kits), min gap found {v['mingap']:.6f}, bad {v['bad']}")
txt = '\n'.join(L); open(R + '/table.md', 'w').write(txt); print(txt)
