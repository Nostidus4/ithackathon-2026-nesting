import json, glob, sys, numpy as np, collections
OUT = 'results/bench/v3_d6'
D1 = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d1/results/bench/v3_d1/results.json'
d1 = json.load(open(D1))
sets = {s['set']: s for s in d1['sets']}
WDS = ['300', '600', '1200', '6000']
types = {}
for f in glob.glob(OUT + '/types/*.json'):
    r = json.load(open(f)); types[r['name']] = r


def tinfo(r):
    A = r['area']
    s_inf = max([l['dens'] for l in r['single']] or [0]); d_inf = max([l['dens'] for l in r['double']] or [0])
    strip = {}
    for w in WDS:
        best = 0
        for l in r['single'] + r['double']:
            best = max(best, l['strip'][w]['n'] * A / (int(w) * 1500))
        strip[w] = best
    sstrip = {w: max([l['strip'][w]['n'] * A / (int(w) * 1500) for l in r['single']] or [0]) for w in WDS}
    return dict(single_inf=s_inf, double_inf=d_inf, inf=max(s_inf, d_inf), strip=strip, single_strip=sstrip)


def adaptive_w(share):
    w = 6000 * share
    return '300' if w < 600 else '600' if w < 1200 else '1200' if w < 6000 else '6000'


def harm(share, rho):
    return 1.0 / sum(s / max(r, 1e-9) for s, r in zip(share, rho))


rows = []; trows = []
for sname in sorted(sets):
    ts = [types[t['name']] for t in d1['types'] if t['set'] == sname and t['name'] in types]
    tot = sum(t['share'] for t in ts)
    if not ts: continue
    sh = [t['share'] / tot for t in ts]
    inf = [tinfo(t) for t in ts]
    for t, i in zip(ts, inf):
        trows.append(dict(set=sname, name=t['name'], share=t['share'], sparrow=t['rho'], **i))
    row = dict(set=sname, ntypes=len(ts), cover=tot, rho_mix=sets[sname]['rho_mix'], sparrow_homog=harm(sh, [t['rho'] for t in ts]),
               d1_homog=sets[sname]['rho_homog'],
               lat_inf=harm(sh, [i['inf'] for i in inf]),
               single_inf=harm(sh, [i['single_inf'] for i in inf]),
               strip600=harm(sh, [i['strip']['600'] for i in inf]),
               strip300=harm(sh, [i['strip']['300'] for i in inf]),
               strip1200=harm(sh, [i['strip']['1200'] for i in inf]),
               strip6000=harm(sh, [i['strip']['6000'] for i in inf]),
               single_strip600=harm(sh, [i['single_strip']['600'] for i in inf]),
               strip_adapt=harm(sh, [i['strip'][adaptive_w(s)] for s, i in zip(sh, inf)]),
               best_of=harm(sh, [max(i['strip'][w] for w in ('600', '1200', '6000')) for i in inf]))
    rows.append(row)
keys = ['rho_mix', 'd1_homog', 'sparrow_homog', 'single_inf', 'lat_inf', 'single_strip600', 'strip300', 'strip600', 'strip1200', 'strip6000', 'strip_adapt', 'best_of']
lines = ['| set | #types | ' + ' | '.join(keys) + ' |', '|' + '---|' * (len(keys) + 2)]
for r in rows:
    lines.append(f"| {r['set']} | {r['ntypes']} | " + ' | '.join(f"{r[k]:.3f}" for k in keys) + ' |')
lines.append('| **median** | | ' + ' | '.join(f"{np.median([r[k] for r in rows]):.3f}" for k in keys) + ' |')
lines.append('')
med = lambda k: np.median([r[k] for r in rows])
lines.append(f"median delta vs rho_mix: " + ', '.join(f"{k}: {med(k)-med('rho_mix'):+.3f}" for k in keys if k != 'rho_mix'))
# per size class
cls = [('<1%', 0, .01), ('1-3%', .01, .03), ('3-8%', .03, .08), ('8-15%', .08, .15), ('>=15%', .15, 2)]
lines += ['', '| size class | #types | median sparrow rho_t (D1) | median single_inf | median double_inf | median lat_inf | median strip300 | median strip600 | median strip6000 |', '|---|---|---|---|---|---|---|---|---|']
for n, lo, hi in cls:
    g = [t for t in trows if lo <= t['share'] < hi]
    if not g: continue
    m = lambda f: np.median([f(t) for t in g])
    lines.append(f"| {n} | {len(g)} | {m(lambda t: t['sparrow']):.3f} | {m(lambda t: t['single_inf']):.3f} | {m(lambda t: t['double_inf']):.3f} | {m(lambda t: t['inf']):.3f} | {m(lambda t: t['strip']['300']):.3f} | {m(lambda t: t['strip']['600']):.3f} | {m(lambda t: t['strip']['6000']):.3f} |")
txt = '\n'.join(lines)
open(OUT + '/table.md', 'w').write(txt)
json.dump(dict(sets=rows, types=trows), open(OUT + '/summary.json', 'w'), indent=1)
print(txt)
print(len(types), 'types done of', len(d1['types']))
