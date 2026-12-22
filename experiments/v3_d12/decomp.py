import json, re
from collections import defaultdict
from common import *
import numpy as np
feats = json.load(open(OUT + '/features.json'))
def excess(s):
    for l in open(f'{BASE}/{s}.log'):
        m = re.search(r'excess=([\d.]+) mm', l)
        if m: ex = float(m.group(1))
    return ex
def groups(kit_ext, tol):
    ks = sorted(kit_ext.items(), key=lambda kv: kv[1][0])
    gs = []; cur = [ks[0]]; mx = ks[0][1][1]
    for k, (a, b) in ks[1:]:
        if a < mx - tol: cur.append((k, (a, b))); mx = max(mx, b)
        else: gs.append(cur); cur = [(k, (a, b))]; mx = b
    gs.append(cur); return gs
rows = []
sel = feats[:10] + feats[-5:]
for r in sel:
    s = r['set']; polys = layout_polys(f'{BASE}/{s}.json')
    n = r['n']; A = r['A']
    ext = defaultdict(lambda: [1e9, -1e9]); ymax = 0
    for sid, pid, p in polys:
        b = p.bounds; e = ext[sid]; e[0] = min(e[0], b[0]); e[1] = max(e[1], b[2])
    used = max(e[1] for e in ext.values()); x0 = min(e[0] for e in ext.values())
    used_len = used - x0
    dens = n * A / (used_len * W)
    gs = groups(ext, 100.0)
    ksz = [len(g) for g in gs]
    gw = [max(e[1] for _, e in g) - min(e[0] for _, e in g) for g in gs]
    wpk = used_len / n
    need = L / (r['n'] + 1)
    ex = excess(s)
    rows.append(dict(set=s, n=n, ub=r['ub'], util=r['util'], used=used_len, dens=dens, tail_pct=100 * (L - used_len) / L,
        tail_in_kits=(L - used_len) / wpk, wpk=wpk, need_np1=need, gap_np1=wpk - need, rel=100 * (wpk - need) / need, excess_np1=ex,
        blocks=ksz, bw_per_kit=[round(w / k) for w, k in zip(gw, ksz)], A_over_W=A / W, ideal_dens_loss=1 - dens))
json.dump(rows, open(OUT + '/decomp.json', 'w'), indent=1)
print('%-11s %2s %2s %5s %6s %5s %5s %6s %6s %6s %6s %7s' % ('set', 'n', 'UB', 'util', 'used', 'dens', 'tail%', 'tailKit', 'w/kit', 'need', 'rel%', 'excessN1'))
for i, r in enumerate(rows):
    if i == 10: print('--B5')
    print('%-11s %2d %2d %5.3f %6.0f %5.3f %5.1f %6.2f %6.0f %6.0f %6.2f %7.1f  blocks=%s bw/kit=%s' % (r['set'], r['n'], r['ub'], r['util'], r['used'], r['dens'], r['tail_pct'], r['tail_in_kits'], r['wpk'], r['need_np1'], r['rel'], r['excess_np1'], r['blocks'], r['bw_per_kit']))
for nm, g in (('W10', rows[:10]), ('B5', rows[10:])):
    print(nm, {k: round(float(np.mean([x[k] for x in g])), 3) for k in ('dens', 'tail_pct', 'tail_in_kits', 'rel', 'excess_np1')})
