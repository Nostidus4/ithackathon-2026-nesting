import json, sys
from common import *
sets, base = dev50()
rows = []
for s in sets:
    pcs = load_inst(s)
    b = base[s]
    A = sum(q * p.area for _, q, p in pcs)
    cv = convexity(pcs)
    npc = sum(q for _, q, _ in pcs)
    big = sorted(pcs, key=lambda t: -t[2].area)
    lg = max(pcs, key=lambda t: max(mrr_dims(t[2])))
    lo, sh = mrr_dims(lg[2])
    top3 = sum(q * p.area for _, q, p in big[:3]) / A
    rows.append(dict(set=s, n=b['n'], ub=b['ub'], util=b['util'], nub=b['nub'], A=A, cvx=cv, ratio=b['util'] / cv,
        types=len(pcs), pcs=npc, long_rel=lo / W, across_short=W / sh, across_long=W / lo, top3=top3, wkit=A / W))
rows.sort(key=lambda r: r['ratio'])
json.dump(rows, open(OUT + '/features.json', 'w'), indent=1)
import numpy as np
print('corr util~cvx', np.corrcoef([r['util'] for r in rows], [r['cvx'] for r in rows])[0, 1])
hdr = '%-11s %3s %3s %6s %6s %5s %5s %4s %4s %6s %6s %6s %5s %6s' % ('set', 'n', 'UB', 'util', 'nub', 'cvx', 'u/cvx', 'typ', 'pcs', 'lg/W', 'W/sh', 'W/lg', 'top3', 'Akit/W')
print(hdr)
def line(r): return '%-11s %3d %3d %6.3f %6.3f %5.3f %5.3f %4d %4d %6.3f %6.2f %6.2f %5.2f %6.1f' % (r['set'], r['n'], r['ub'], r['util'], r['nub'], r['cvx'], r['ratio'], r['types'], r['pcs'], r['long_rel'], r['across_short'], r['across_long'], r['top3'], r['wkit'])
print('W10'); [print(line(r)) for r in rows[:10]]
print('B5'); [print(line(r)) for r in rows[-5:]]
for name, g in (('W10', rows[:10]), ('B5', rows[-5:]), ('all', rows)):
    print(name, {k: round(float(np.mean([r[k] for r in g])), 3) for k in ('util', 'nub', 'cvx', 'ratio', 'types', 'pcs', 'long_rel', 'top3', 'wkit', 'n', 'ub')})
