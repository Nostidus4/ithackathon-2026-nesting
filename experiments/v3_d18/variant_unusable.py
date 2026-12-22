"""Iteration 3: score pockets by 'area no small piece can use' (gaps thinner than gmin count fully, thicker ones at weight lam)."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portfolio as P
vs = [dict(mode='both', tilts=P.T2, tname='T2', roof_slack=rs, beam=1) for rs in (40.0, 150.0)] + [dict(mode='upright', tilts=P.T2, tname='T2', roof_slack=40.0, beam=1)]
out = {}
for s, N in [('000583', 2), ('000583', 4), ('000408', 2), ('000278', 2), ('000888', 2)]:
    for name, ex in (('base', {}), ('unusable', dict(lam=0.5, gmin=60.0)), ('beam3', None)):
        if ex is None:
            vv = [dict(v, beam=3) for v in vs[:2]]; ex = {}
        else: vv = vs
        best, table = P.portfolio(s, N, extra=ex, vs=vv)
        w = best['width'] if best else None
        out[f'{s}_N{N}_{name}'] = dict(width=w, table=[(t['mode'], t['roof_slack'], round(t.get('width', 0))) for t in table])
        print(s, N, name, None if w is None else round(w), out[f'{s}_N{N}_{name}']['table'], flush=True)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18/variants_iter3.json'), 'w'))
