import json, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../results/bench/v3_d18')
gls = {}
for l in open(f'{R}/gls_large/results.jsonl'):
    d = json.loads(l); gls[(d['set'].replace('d18lg_', ''), d['k'])] = d['width']
suffix = sys.argv[1] if len(sys.argv) > 1 else 'portfolio_b1'
rows = []; wins = {2: 0, 4: 0}; n = {2: 0, 4: 0}
print('| set | N | large area share/kit | GLS width | GLS dens | rows width | rows dens | best variant | ratio rows/GLS |')
print('|---|---|---|---|---|---|---|---|---|')
for s in C.SETS:
    inst = C.load(s); lt, A = C.large_types(inst)
    from shapely.geometry import Polygon
    Al1 = sum(Polygon(inst['pieces'][i]['vertices']).area * inst['pieces'][i]['quantity'] for i in lt)
    for N in (2, 4):
        fn = f'{R}/stage1/{s}_N{N}_{suffix}.json'
        if not os.path.exists(fn): continue
        d = json.load(open(fn)); b = d['best']
        g = gls[(s, N)]; Al = N * Al1
        gd = Al / (1500 * g); rd = b['dens']
        n[N] += 1; wins[N] += rd >= gd
        print(f"| {s} | {N} | {Al1 / A:.2f} | {g:.0f} | {gd:.3f} | {b['width']:.0f} | {rd:.3f} | {b['mode']}/{b['tilts']}/rs{int(b['roof_slack'])} | {b['width'] / g:.3f} |")
print('rows >= GLS:', wins, 'of', n)
