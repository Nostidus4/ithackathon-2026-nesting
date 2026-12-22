import sys, time
sys.path.insert(0, '.')
from composer import *
from filler import fill
s, n = sys.argv[1], int(sys.argv[2]); ang = int(sys.argv[3])
inst, d6 = load_types(s); A = inst.A_set
lt = [t for t in d6 if d6[t]['area'] * inst.pieces[t].quantity / A >= 0.03 and d6[t]['double']]
small = [t.index for t in inst.pieces if t.index not in lt]
reg = build_regions(inst, d6, n, lt); reg.sort(key=lambda g: -g['area'] * g['N'])
placed, polys, xe, info = lay_out(reg)
print('x_end', xe, 'small types', small)
items = []
for t in small:
    pt = inst.pieces[t]; items += [dict(t=t, Pv=pt.polygon - pt.centroid, area=pt.area) for _ in range(n * pt.quantity)]
t0 = time.time()
fp, rem = fill(polys, items, xe, angles=ang)
asm = sum(i['area'] for i in items); af = sum(inst.pieces[f['t']].area for f in fp)
print('placed', len(fp), 'of', len(items), 'area frac', af / asm, 'time', time.time() - t0)
