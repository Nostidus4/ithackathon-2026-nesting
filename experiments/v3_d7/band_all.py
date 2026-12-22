import sys, json, time
sys.path.insert(0, '.')
from bandlay import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
smin = float(sys.argv[1]) if len(sys.argv) > 1 else 0.03
T = int(sys.argv[2]) if len(sys.argv) > 2 else 30
out = []
for s in SETS:
    n = base[s]['n']
    inst, d6 = load_types(s); A = inst.A_set
    q = {t.index: t.quantity for t in inst.pieces}
    lt = [t.index for t in inst.pieces if t.index in d6 and d6[t.index]['double'] and t.area * t.quantity / A >= smin]
    Ll, _ = lp_length(inst, d6, lt, {t: q[t] for t in lt}, 0)
    inst, sol, st, res = compose_band(s, n, T=T, share_min=smin)
    r = dict(set=s, n=n, ub=base[s]['ub'], L_total=st['length'], L_band=st['x_band'], L_lp_band=Ll * n, w_strip=st['w_strip'], strip_dens=st['strip_dens'], ymax=st['ymax'],
             sec=[dict(len=x['len'], height=x['height'], bands=x['bands'], seam=x['seam_gain']) for x in st['sections']])
    print(s, 'n', n, 'length %.0f (band %.0f vs LP %.0f, strip %.0f dens %.3f) ymax %.0f' % (r['L_total'], r['L_band'], r['L_lp_band'], r['w_strip'], r['strip_dens'] or 0, r['ymax']), flush=True)
    out.append(r)
json.dump(out, open(f'../../results/bench/v3_d7/band_all_s{smin}.json', 'w'), default=float)
