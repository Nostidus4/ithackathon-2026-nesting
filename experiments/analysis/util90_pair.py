"""Small paired block experiment. Run at repo root, redirect stdout to a fresh CSV."""
import argparse
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import shapely as sh
from shapely import affinity


def run(pieces, change, idx, seed, t, workers, tmp):
    items = [dict(id=i, demand=2*p['quantity'] + (change if i == idx else 0),
                  orientation={'rotation': {'mode': 'continuous'}},
                  shape={'type': 'simple_polygon', 'data': p['vertices']})
             for i, p in enumerate(pieces)]
    spec = dict(name='pair', min_item_separation=1.005, strip_height=1502.004, items=items)
    src, dst = tmp/'input.json', tmp/'out.json'
    src.write_text(json.dumps(spec))
    subprocess.run(['kas/target/release/spp', '--instance', src, '--out', dst,
                    '--t', str(t), '--seed', str(seed), '--workers', str(workers)], check=True)
    result = json.loads(dst.read_text())['items']
    assert Counter(x[0] for x in result) == {it['id']:it['demand'] for it in items}
    shapes = [affinity.translate(affinity.rotate(sh.Polygon(pieces[i]['vertices']), angle,
                                                origin=(0, 0)), x, y)
              for i, angle, x, y in result]
    left, bottom, right, top = sh.total_bounds(shapes)
    assert top-bottom <= 1500
    a, b = sh.STRtree(shapes).query(shapes, predicate='dwithin', distance=1.)
    assert all(i == j or shapes[i].distance(shapes[j]) >= 1. for i, j in zip(a, b))
    return right-left


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--sets', default='408,596,041,720')
    parser.add_argument('--t', type=float, default=3)
    parser.add_argument('--workers', type=int, default=1)
    parser.add_argument('--reps', type=int, default=1)
    args = parser.parse_args()
    csvout = csv.writer(sys.stdout, lineterminator='\n')
    csvout.writerow('id type rep seconds workers base0 base1 plus minus ratio'.split())
    for rep in range(args.reps):
        for j, num in enumerate(args.sets.split(',')):
            name = f'set_{int(num):06}'
            pieces = json.loads(Path(f'data/official_repo/train/{name}.json').read_text())['pieces']
            idx = max(range(len(pieces)), key=lambda i: sh.Polygon(pieces[i]['vertices']).area)
            order = [(0,0),(1,0),(-1,1),(0,1)]
            if (rep+j)%2:
                order = [order[i] for i in (1,0,3,2)]
            with TemporaryDirectory() as tmp:
                w = {(c,s):run(pieces,c,idx,2*rep+s,args.t,args.workers,Path(tmp)) for c,s in order}
            b0, b1, plus, minus = w[0,0], w[0,1], w[1,0], w[-1,1]
            csvout.writerow([name,pieces[idx]['id'],rep,args.t,args.workers,b0,b1,plus,minus,
                             (plus+minus+1.005)/(2*min(b0,b1)+1.005)])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
