import json, os, statistics as st
R = 'results/bench/v3_d8/e1'
plan = json.load(open(f'{R}/plan.json'))
def rd(p): return [json.loads(l) for l in open(p)] if os.path.exists(p) else []
cold = rd(f'{R}/cold/results.jsonl'); warm = rd(f'{R}/warm/results.jsonl')
H = 1500.0
rows = []
for p in plan:
    c, A = p['c'], p['area']
    dens = lambda w: c * A / (H * w)
    cw = {r['seed']: r['width'] for r in cold if r['set'] == p['name']}
    ww = {r['seed']: r['width'] for r in warm if r['set'] == p['name']}
    rows.append(dict(name=p['name'], c=c, lat_inf=p['lat_inf'], lat_fin=p['lat_strip_dens'], d1=p['d1_rho'],
                     cold={s: dens(w) for s, w in cw.items()}, warm={s: dens(w) for s, w in ww.items()}))
L = ['| type | c | lattice infinite | lattice finite strip (start) | D1 cold (T per D1) | cold 20 s seed0 / seed1 | lattice-warm 20 s seed0 / seed1 |', '|---|---|---|---|---|---|---|']
f = lambda d: ' / '.join(f'{d[s]:.3f}' if s in d else '-' for s in (0, 1))
for r in rows:
    L.append(f"| {r['name'][5:]} | {r['c']} | {r['lat_inf']:.3f} | {r['lat_fin']:.3f} | {r['d1']:.3f} | {f(r['cold'])} | {f(r['warm'])} |")
pairs = [(r['warm'][s], r['cold'][s], r['lat_fin']) for r in rows for s in (0, 1) if s in r['warm'] and s in r['cold']]
if pairs:
    L.append(f"\npaired (type,seed) n={len(pairs)}: median warm {st.median(p[0] for p in pairs):.3f}, median cold {st.median(p[1] for p in pairs):.3f}, "
             f"warm>cold in {sum(p[0]>p[1]+1e-9 for p in pairs)}, warm<cold in {sum(p[0]<p[1]-1e-9 for p in pairs)}; "
             f"warm >= lattice finite-strip in {sum(p[0]>=p[2] for p in pairs)}/{len(pairs)}")
open(f'{R}/table.md', 'w').write('\n'.join(L)); print('\n'.join(L))
