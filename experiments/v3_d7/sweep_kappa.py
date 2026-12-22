import sys, json
sys.path.insert(0, '.')
from bandlay import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
SETS = sys.argv[3].split(',') if len(sys.argv) > 3 else ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
smin = float(sys.argv[1]); kap = [float(x) for x in sys.argv[2].split(',')]
for s in SETS:
    n = base[s]['n']; inst, d6 = load_types(s); A = inst.A_set
    lt = [t.index for t in inst.pieces if t.index in d6 and d6[t.index]['double'] and t.area * t.quantity / A >= smin]
    a_small = sum(t.area * t.quantity for t in inst.pieces if t.index not in lt) * n
    est_small = a_small / (0.83 * H)
    row = []
    for k in kap:
        placed, polys, xe, info, need = build_band_part(inst, d6, lt, n, kappa=k)
        row.append('k%.1f band %.0f (+small %.0f = %.0f, ratio %.3f, nsec %d)' % (k, xe, est_small, xe + est_small, (xe + est_small) / 6000, len(info)))
    print(s, 'n', n, ' | '.join(row), flush=True)
