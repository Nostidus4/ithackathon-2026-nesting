import sys, json
sys.path.insert(0, '.')
from composer import *
base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
out = []
for s in SETS:
    n = base[s]['n']
    inst, sol, L, info, yr = compose(s, n, T=20)
    print(s, 'n_base', n, 'ub', base[s]['ub'], 'length', round(L), 'ratio', round(L/6000, 3), flush=True)
    for i in info: print('   ', {k: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for k, v in i.items()}, flush=True)
    out.append(dict(set=s, n=n, length=L, info=info))
json.dump(out, open('../../results/bench/v3_d7/iter0.json', 'w'), default=float)
