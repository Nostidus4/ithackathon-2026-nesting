"""Paired analysis V5-P1. usage: .venv/bin/python experiments/v5_p1_narrow/analyze.py
Ratio = width(nonarrow)/width(control) per (set,k,seed); median + bootstrap 95% CI; validation against TRUE polygons."""
import json, math, random, pathlib, sys
sys.path.insert(0, 'experiments/v3_d16')
import vr
from shapely.geometry import Polygon
root = pathlib.Path('results/bench/v5_p1_narrow')
CONC = "000339 000043 000890 000450 000444 000832 000547 000768 000902 000422 000290 000200".split()
CONV = "000882 000589 000874 000266".split()
def load(a): return {(l['set'], l['k'], l['seed']): l for l in map(json.loads, (root/a/'results.jsonl').read_text().splitlines())}
C, N = load('control'), load('nonarrow')
def boot(x, B=10000):
    r = random.Random(1); m = len(x); ms = sorted(sum(r.choice(x) for _ in range(m))/m for _ in range(B)); return ms[int(.025*B)], ms[int(.975*B)]
def med(x): x = sorted(x); n = len(x); return x[n//2] if n % 2 else (x[n//2-1]+x[n//2])/2
def convexity(s):
    inst = json.load(open(f'{vr.TRAIN}/set_{s}.json')); cs = []
    for p in inst['pieces']:
        g = Polygon(p['vertices']) if 'vertices' in p else None
        if g is None: return float('nan')
        cs.append(g.area / g.convex_hull.area)
    return sum(cs)/len(cs)
def grp(name, sets):
    rs = []
    for k in sorted(C):
        if k[0][4:] in sets and k in N: rs.append(math.log(N[k]['width']/C[k]['width']))
    if not rs: return None
    lo, hi = boot(rs); print(f"{name}: n={len(rs)} median ratio {math.exp(med(rs)):.4f} mean {math.exp(sum(rs)/len(rs)):.4f} CI95(mean) [{math.exp(lo):.4f},{math.exp(hi):.4f}] W/L {sum(x<-5e-4 for x in rs)}/{sum(x>5e-4 for x in rs)}")
    return math.exp(med(rs))
print('| set | group | conv | ctrl w (s0,s1) | nonarrow w (s0,s1) | ratio s0 | ratio s1 | mean ratio |\n|---|---|---|---|---|---|---|---|')
pts = []
for s in CONC + CONV:
    key = f'set_{s}'; row = []
    for a in (C, N): row.append([a.get((key, 2, sd), {}).get('width') for sd in (0, 1)])
    rt = [(n/c if n and c else None) for c, n in zip(*row)]; ok = [r for r in rt if r]
    cv = convexity(s); m = sum(ok)/len(ok) if ok else None
    if m: pts.append((cv, math.log(m)))
    f = lambda v: ('%.1f' % v) if v else '-'
    print(f"| {s} | {'conc' if s in CONC else 'conv'} | {cv:.3f} | {f(row[0][0])},{f(row[0][1])} | {f(row[1][0])},{f(row[1][1])} | {rt[0] and round(rt[0],4)} | {rt[1] and round(rt[1],4)} | {m and round(m,4)} |")
print(); a = grp('concave', CONC); b = grp('convex', CONV)
if len(pts) > 3:
    xs, ys = zip(*pts); mx, my = sum(xs)/len(xs), sum(ys)/len(ys)
    r = sum((x-mx)*(y-my) for x, y in pts)/math.sqrt(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys)); print(f'corr(per-set log ratio, mean convexity) = {r:+.3f} (n={len(pts)})')
cr = [N[k]['evals']/C[k]['evals'] for k in C if k in N]; print('evals ratio nonarrow/control mean', round(sum(cr)/len(cr), 3))
print('\nVALIDATION (true polygons, shapely):')
bad = 0
for arm in ('control', 'nonarrow'):
    for f in sorted((root/arm/'official').glob('*.json')):
        s = f.name.split('_')[1]; v = vr.validate(str(f), 'set_' + s)
        if not (v['counts_ok'] and v['n_viol'] == 0 and v['min_dist'] >= 1-1e-6 and v['inside'] and v['within_L']): bad += 1; print('FAIL', arm, f.name, v)
        else: mins = globals().setdefault('mins', {}); mins.setdefault(arm, []).append(v['min_dist'])
print('failures:', bad, {a: (len(m), min(m)) for a, m in globals().get('mins', {}).items()})
