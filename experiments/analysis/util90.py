"""Run from repository root with .venv/bin/python experiments/analysis/util90.py."""
import csv
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import mean

import numpy as np
import shapely as sh

DATA = Path('results/dataset_analysis')
BENCH = Path('results/bench/dev200/s0/new')
S = 6000 * 1500


def measure(s, row):
    items = json.loads((BENCH / f'{s}.json').read_text())['placements']
    n = len({p['set_id'] for p in items})
    a = float(row['set_area'])
    types = np.array([p['piece_id'] for p in items])
    polys = np.array([sh.Polygon(p['vertices']) for p in items])
    assert abs(sum(sh.area(polys)) - n*a) < 0.01
    hulls = sh.convex_hull(polys)
    union = sh.union_all(hulls).area
    total = sum(sh.area(hulls))
    # Per-host incursion, counting a guest in two host hulls twice.
    i, j = sh.STRtree(polys).query(hulls, predicate='intersects')
    i, j = i[i != j], j[i != j]
    areas = sh.area(sh.intersection(hulls[i], polys[j]))
    cross = sum(areas[types[i] != types[j]])
    pairs = Counter()
    for host, guest, area in zip(types[i], types[j], areas):
        if host != guest:
            pairs[host, guest] += area
    best = pairs.most_common(1)
    # Count actual material inside each host hull. Distinct guest interiors
    # are disjoint. This is not the union-based inner void.
    fill = np.bincount(i, weights=areas, minlength=len(items))
    potential = {}
    for t in sorted(set(types)):
        vals = fill[types == t]
        potential[str(t)] = float(len(vals)*max(vals)-sum(vals))
    ex = re.findall(r'phase B: n=(\d+) next plan excess=([0-9.]+) mm', (BENCH / f'{s}.log').read_text())
    assert ex and int(ex[-1][0]) == n
    b = n*a
    inner, outer = union-b, S-union
    assert min(inner, outer) >= -0.01
    return dict(id=s, n=n, unit=a/S, util=b/S, inner=inner/S, outer=outer/S,
                hull_overlap=(total-union)/S, hull_ratio=b/total,
                cross_mm2=float(cross), incursions_mm2=float(sum(areas)),
                best_pair='>'.join(best[0][0]) if best else '',
                copy_gain_proxy=sum(potential.values())/S,
                top_host=max(potential,key=potential.get),
                excess_mm=float(ex[-1][1]),
                target90=math.ceil(.9*S/a), area_cap=math.floor(S/a))


def scenario(r, x, y):
    # Hypothetical area cost per kit, scaling both classes of void independently.
    cost = 1 - x*r['inner'] - y*r['outer']
    return math.floor(r['n']/cost + 1e-9)*r['unit']


def report(rows):
    def avg(key):
        return mean(r[key] for r in rows)
    print(len(rows), sum(r['n'] for r in rows))
    for k in ['util', 'inner', 'outer', 'hull_overlap', 'hull_ratio']:
        print(k, avg(k))
    print('copy gain proxy', avg('copy_gain_proxy'))
    print('near gain',sum(r['unit'] for r in rows if r['excess_mm']<=50)/len(rows))
    print('individual mean',mean(r['target90']*r['unit'] for r in rows))
    # Minimal uniform cap on per-file density for a mean of .9.
    for cap in sorted({k*r['unit'] for r in rows for k in range(r['n'],r['area_cap']+1)}):
        score = mean(math.floor(cap/r['unit']+1e-9)*r['unit'] for r in rows)
        if score >= .9:
            print('minimum peak',cap,score)
            break
    print('cross pooled', sum(r['cross_mm2'] for r in rows)/sum(r['incursions_mm2'] for r in rows))
    print('cross majority', sum(r['cross_mm2'] > r['incursions_mm2']/2 for r in rows))
    print('individual target', Counter(r['target90']-r['n'] for r in rows))
    print('no hull overlap cap', mean(math.floor(r['hull_ratio']/r['unit'])*r['unit'] for r in rows))
    for d in range(1, 4):
        print('plus', d, mean(min(r['n']+d,r['area_cap'])*r['unit'] for r in rows))
    for x,y in [(0,0),(.5,0),(0,.5),(1,0),(0,1),(.5,.5),(.55,.55),(.6,.6)]:
        print(x,y,mean(scenario(r,x,y) for r in rows))
    for d in [0.02,.04,.06,.08,.09,.10,.11,.12]:
        print('cost reduction',d,mean(min(math.floor(r['n']/(1-d)+1e-9),r['area_cap'])*r['unit'] for r in rows))
    print('near',[(r['id'],r['excess_mm']) for r in rows if r['excess_mm'] is not None and r['excess_mm']<=50])
    for k in ['inner','outer','copy_gain_proxy']:
        print(k,[(r['id'],round(r[k],4),r['best_pair'],r['top_host']) for r in sorted(rows,key=lambda r:-r[k])[:6]])


def integer_limits(meta):
    units = [float(r['set_area'])/S for r in meta.values()]
    def capped(density):
        return [math.floor(density/u + 1e-10)*u for u in units]
    lo, hi = 0., 1.
    for _ in range(45):
        mid = (lo+hi)/2
        if mean(capped(mid)) < .9:
            lo = mid
        else:
            hi = mid
    print('all files', len(units), 'minimum peak', hi)
    for d in [.88, .9, .91, .92]:
        base = capped(d)
        gains = sorted((a-b for a,b in zip(capped(1.),base)),reverse=True)
        short = len(units)*(.9-mean(base))
        count = 0
        while short > 1e-10:
            short -= gains[count]
            count += 1
        print('cap', d, 'mean', mean(base), 'minimum above cap', count)


if __name__ == '__main__':
    with (DATA / 'sets.csv').open() as fp:
        meta = {r['set']:r for r in csv.DictReader(fp)}
    rows = [measure(s,meta[s]) for s in json.loads((DATA / 'dev50.json').read_text())['sets']]
    assert len(rows)==50 and sum(r['n'] for r in rows)==947
    with (DATA / 'util90_dev50.csv').open('w', newline='') as fp:
        writer = csv.DictWriter(fp, fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    report(rows)
    integer_limits(meta)
