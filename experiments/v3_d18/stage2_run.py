"""Stage 2 runner: python stage2_run.py SET N [panel]  -> inserts small types into the Stage-1 layout, writes
results/bench/v3_d18/stage2/<set>_N<N>[_panel].json (items, width) after exact verification."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from shapely.geometry import Polygon
import stage2 as S, common as C, rowbuilder as RB
from portfolio import centred_polys
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18')
os.makedirs(R + '/stage2', exist_ok=True)
for s in sys.argv[1].split(','):
    for N in [int(x) for x in sys.argv[2].split(',')]:
        suf = '_panel' if C.MINLONG > 0 else ''
        out = f'{R}/stage2/{s}_N{N}{suf}.json'
        if os.path.exists(out): continue
        d = json.load(open(f'{R}/stage1/{s}_N{N}_portfolio_b1{suf}.json'))
        items = d['best']['items']
        r, inst, tpc = S.run_stage2(s, N, items)
        Akit = sum(Polygon(p['vertices']).area * p['quantity'] for p in inst['pieces'])
        npcs = N * sum(p['quantity'] for p in inst['pieces'])
        md, xl, yl, xh, yh = RB.verify(tpc, r['items'])
        w = xh - xl
        t0 = time.time()
        items2 = S.compact(tpc, r['items'])
        md2, xl2, yl2, xh2, yh2 = RB.verify(tpc, items2)
        w2 = xh2 - xl2
        rec = dict(set=s, N=N, panel=bool(suf), n_pieces=len(r['items']), expect=npcs, width=w, width_compacted=w2, md=md, md2=md2,
                   ymax=yh, ymin=yl, ymax2=yh2, ymin2=yl2, fails=r['fails'], stats=r['stats'], t_insert=r['time'], t_compact=time.time() - t0,
                   Alarge_width=d['best']['width'], per_kit=w / N, per_kit_compacted=w2 / N, dens=N * Akit / (1500 * w), dens_compacted=N * Akit / (1500 * w2),
                   items=r['items'], items_compacted=items2)
        json.dump(rec, open(out, 'w'))
        print(s, N, suf, 'n', rec['n_pieces'], '/', npcs, 'large', round(rec['Alarge_width']), '-> width', round(w), 'compacted', round(w2), 'per kit', round(w2 / N),
              'dens', round(rec['dens_compacted'], 3), 'md', round(md2, 3), 'fails', r['fails'], r['stats'], flush=True)
