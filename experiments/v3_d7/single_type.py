import sys, json
sys.path.insert(0, '.')
from bandlay import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
rows = []
for s in SETS:
    n = base[s]['n']; inst, d6 = load_types(s); A = inst.A_set
    lt = [t.index for t in inst.pieces if t.index in d6 and d6[t.index]['double'] and t.area * t.quantity / A >= 0.03]
    for t in lt:
        best = None
        for kappa in (1.0, 0.5):
            try:
                placed, polys, xe, info, need = build_band_part(inst, d6, [t], n, kappa=kappa)
            except Exception as e:
                continue
            a = inst.pieces[t].area * n * inst.pieces[t].quantity
            eff = a / (xe * H)
            if best is None or eff > best[0]: best = (eff, xe, len(info), kappa)
        eff, xe, ns, kp = best
        lat_inf = max(l['dens'] for l in d6[t]['double'])
        print(s, 'type', t, 'share %.3f' % (inst.pieces[t].area * inst.pieces[t].quantity / A), 'lat_inf %.3f' % lat_inf, 'eff_single_section %.3f (x %.0f, nsec %d, kappa %.1f)' % (eff, xe, ns, kp), 'base_util %.3f' % base[s]['util'], flush=True)
        rows.append(dict(set=s, t=t, eff=eff, x=xe, lat_inf=lat_inf, base=base[s]['util']))
json.dump(rows, open('../../results/bench/v3_d7/single_type.json', 'w'), default=float)
import numpy as np
print('types', len(rows), 'with eff>=0.88:', sum(r['eff'] >= 0.88 for r in rows), 'eff>base+0.03:', sum(r['eff'] > r['base'] + 0.03 for r in rows), 'mean eff %.3f' % np.mean([r['eff'] for r in rows]))
