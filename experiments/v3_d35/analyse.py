import json, glob, collections, itertools
import numpy as np
from scipy.stats import spearmanr
R = '/Users/mac/Documents/ITHackathon'; O = R + '/results/bench/v3_d35'
MARG = ['5e-5', '1e-4', '5e-4', '7e-4', '1e-3']
P = json.load(open(O + '/plans.json'))
try: F = json.load(open(O + '/features.json'))
except Exception: F = {}
rows = []
for p in P:
    rr = {}
    for m in MARG:
        try: rr[m] = json.load(open(f'{O}/{p["tag"]}_m{m}.res.json'))
        except Exception: pass
    if len(rr) < 5: continue
    res = {m: r['residual'] for m, r in rr.items()}
    bm = min(res, key=lambda m: res[m])
    last = rr[bm]['passes'][-1] if rr[bm]['passes'] else {}
    rows.append(dict(tag=p['tag'], sid=p['sid'], n=p['n'], ex=p['ex'], res=res, best=res[bm], bm=bm, rng=max(res.values()) - min(res.values()),
                     chain_secs=[rr[m]['secs'] for m in MARG], timed_out=any(x.get('timed_out') for r in rr.values() for x in r['passes']),
                     mingap=last.get('min_gap'), L=6000 + p['ex'], c=p['ex'] - res[bm]))
print('# per-plan table (mm)')
print('set n | raw_ex | ' + ' | '.join(MARG) + ' | best(margin) | range_over_margins | c=ex-best | c%L | min_gap | chain_secs(max/sum) | to')
for r in sorted(rows, key=lambda r: (r['sid'], r['n'], r['ex'])):
    print(f"{r['sid']} n{r['n']} | {r['ex']:.1f} | " + ' | '.join(f"{r['res'][m]:.2f}" for m in MARG) + f" | {r['best']:.2f}({r['bm']}) | {r['rng']:.2f} | {r['c']:.1f} | {100*r['c']/r['L']:.2f} | {r['mingap'] if r['mingap'] is None else round(r['mingap'],3)} | {max(r['chain_secs']):.0f}/{sum(r['chain_secs']):.0f} | {r['timed_out']}")
print('\n# per (set,n) with >=2 plans')
grp = collections.defaultdict(list)
for r in rows: grp[(r['sid'], r['n'])].append(r)
for k, g in sorted(grp.items()):
    if len(g) < 2: continue
    g = sorted(g, key=lambda r: r['ex']); mn = g[0]; bestr = min(g, key=lambda r: r['best'])
    Rv = mn['best'] - bestr['best']
    rho = spearmanr([r['ex'] for r in g], [r['best'] for r in g]).correlation if len(g) >= 3 else float('nan')
    cs = [r['c'] for r in g]
    print(f"{k}: plans={len(g)} R={Rv:.2f} mm, min-ex plan(ex {mn['ex']}) res {mn['best']:.2f}, best plan (ex {bestr['ex']}) res {bestr['best']:.2f}, best==minex {bestr is mn}, spearman(ex,best)={rho:.2f}, c range {min(cs):.1f}..{max(cs):.1f} (sd {np.std(cs):.1f}), c% sd {np.std([100*r['c']/r['L'] for r in g]):.2f}")
print('\n# margin lottery: range of residual over 5 margins per plan: mean %.2f median %.2f max %.2f' % (np.mean([r['rng'] for r in rows]), np.median([r['rng'] for r in rows]), max(r['rng'] for r in rows)))
print('\n# features vs within-set-centred c')
if F:
    ok = [r for r in rows if r['tag'] in F]
    cs = {}
    for r in ok: cs.setdefault((r['sid'], r['n']), []).append(r['c'])
    cc = np.array([r['c'] - np.mean(cs[(r['sid'], r['n'])]) for r in ok]); multi = np.array([len(cs[(r['sid'], r['n'])]) > 1 for r in ok])
    print('plans', len(ok), 'in sets with >=2 plans', multi.sum())
    for f in next(iter(F.values())):
        x = np.array([F[r['tag']][f] for r in ok], float)
        a = spearmanr(x, [r['c'] for r in ok]); 
        b = spearmanr(x[multi], cc[multi]) if multi.sum() >= 4 else None
        print(f"{f}: raw-c rho={a.correlation:.2f} (n={len(ok)}); centred-within-set rho={'%.2f'%b.correlation if b else 'na'} (n={multi.sum()})")
json.dump(rows, open(O + '/rows.json', 'w'), indent=1)
