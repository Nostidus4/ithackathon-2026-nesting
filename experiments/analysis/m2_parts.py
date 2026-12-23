"""Offline D17. Decompose width changes and estimate pre-separation conflicts."""
import json
from pathlib import Path
from statistics import mean, median
from math import log
import shapely as sh
from shapely.affinity import translate

ROOT = Path('.claude/worktrees/v3-d17/results/bench/v3_d17')
CUTS = (.2, .35, .5, .65, .8)

def shifts(path, width):
    shapes = [sh.Polygon(x['vertices']) for x in json.loads(path.read_text())['placements']]
    dx = .001 * width
    bounds = [g.bounds for g in shapes]
    xs = [g.centroid.x for g in shapes]
    assert abs(max(b[2] for b in bounds) - width) < .01
    a,b = sh.STRtree(shapes).query(shapes, predicate='dwithin', distance=1+dx)
    # Only cross-cut pairs within 1+dx can create a new violation.
    moved = [translate(g, xoff=-dx) for g in shapes]
    pairs = [(i,j,shapes[i].distance(moved[j])) for i,j in zip(a,b) if xs[i]<xs[j]]
    assert all(shapes[i].distance(shapes[j]) >= 1-1e-6 for i,j,_ in pairs)
    result = []
    for q in CUTS:
        cut = q*width
        bad = [1-d for i,j,d in pairs if xs[i]<=cut<xs[j] and d<1-1e-6]
        for x,(lo,_,hi,_) in zip(xs,bounds):
            wall = dx-lo if x>cut else hi-(width-dx)
            if wall>1e-6:
                bad.append(wall)
        result.append((len(bad),sum(bad)))
    return result

def widths(r):
    trace = r['trace']
    return [trace[0][1],min(w for t,w in trace if t <= r['explore_frac']*r['T']),
            min(w for t,w in trace),r['width']]

def decomposition(a,b):
    # Positive = b narrower. First trace point plus incremental log gains.
    d = [100*log(x/y) for x,y in zip(widths(a),widths(b))]
    return [d[0],*(y-x for x,y in zip(d,d[1:])),d[-1]]

def load(log):
    return {(r['set'],r['seed']):r for r in map(json.loads,log.read_text().splitlines())}

for folder in (ROOT,ROOT/'confirm'):
    a,b = [load(folder/arm/'results.jsonl') for arm in ('default','rot8')]
    assert a.keys()==b.keys()
    delta = [decomposition(a[k],b[k]) for k in a]
    print(folder.name,len(delta),'first, to split, after split, export, total (100 log ratio)')
    print([round(mean(x),4) for x in zip(*delta)])
    print('split fraction',set(r['explore_frac'] for r in a.values()))
    print('gains survive',sum(x[0]+x[1]>0 and x[-1]>0 for x in delta),'of',sum(x[0]+x[1]>0 for x in delta))
    print('late wins',sum(x[0]+x[1]<=0 and x[-1]>0 for x in delta))

all_rows=[]
for log in sorted(ROOT.glob('*/results.jsonl')):
    rows=load(log)
    if len(rows)!=18: continue
    for (sid,seed),r in rows.items():
        path=log.parent/'official'/f'{sid}_k2_T60_s{seed}.json'
        all_rows.append((log.parent.name,sid,shifts(path,r['width'])))
for arm in ['all','default','rot8']:
    rows=[x for name,_,x in all_rows if arm=='all' or name==arm]
    print(arm,len(rows))
    for policy in ('centre','uniform','best'):
        sel=[x[2] for x in rows] if policy=='centre' else ([y for x in rows for y in x] if policy=='uniform' else [min(x) for x in rows])
        print(policy,'violations, summed deficits, zero',mean(x for x,_ in sel),mean(y for _,y in sel),sum(x==0 for x,_ in sel))
    print('strictly better on count',sum(min(x)[0]<x[2][0] for x in rows))
