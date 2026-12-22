"""Materialise lattice patches from ORIGINAL polygons and check pairwise distance >= 1.0 mm."""
import json, sys, glob, random, math
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity
import shapely


def pieces(res, lat, n_i=7, n_j=7):
    Pv = np.array(res['centered_vertices'])
    P = Polygon(Pv)
    out = []
    for i in range(-n_i // 2, n_i // 2 + 1):
        for j in range(-n_j // 2, n_j // 2 + 1):
            o = i * np.array(lat['v1']) + j * np.array(lat['v2'])
            out.append(affinity.translate(P, *o))
            if 't' in lat:
                Q = affinity.rotate(P, 180, origin=(0, 0))
                out.append(affinity.translate(Q, *(o + np.array(lat['t']))))
    return out


def min_dist(pcs):
    tree = shapely.STRtree(pcs)
    md = 1e9
    for i, g in enumerate(pcs):
        for j in tree.query(g.buffer(5)):
            if j > i:
                md = min(md, g.distance(pcs[j]))
    return md


def main(files, nsamp=40, seed=0):
    random.seed(seed)
    cases = []
    for f in files:
        r = json.load(open(f))
        for k in ('single', 'double'):
            for l in r[k]:
                cases.append((f, r, k, l))
    random.shuffle(cases)
    rows = []
    for f, r, k, l in cases[:nsamp]:
        pcs = pieces(r, l)
        md = min_dist(pcs)
        rows.append(dict(name=r['name'], kind=k, n=len(pcs), dens=l['dens'], min_dist=md, ok=md >= 1.0 - 1e-9))
    return rows


if __name__ == '__main__':
    rows = main(sorted(glob.glob(sys.argv[1] + '/*.json')), int(sys.argv[2]) if len(sys.argv) > 2 else 40)
    for x in rows: print(x)
    print('all ok:', all(x['ok'] for x in rows), 'min of min_dist', min(x['min_dist'] for x in rows), 'n', len(rows))
    json.dump(rows, open(sys.argv[3], 'w'), indent=1) if len(sys.argv) > 3 else None


def strip_checks(files, nsamp=12, seed=1):
    sys.path.insert(0, 'experiments/v3_d6')
    from layout import strip_layout, check_layout
    random.seed(seed)
    cases = []
    for f in files:
        r = json.load(open(f))
        for k in ('single', 'double'):
            for l in r[k]:
                for Wd in (300, 600, 6000):
                    cases.append((r, k, l, Wd))
    random.shuffle(cases)
    rows = []
    for r, k, l, Wd in cases[:nsamp]:
        pcs = strip_layout(r, l, Wd)
        md, ins = check_layout(pcs, Wd)
        rows.append(dict(name=r['name'], kind=k, Wd=Wd, n_layout=len(pcs), n_stored=l['strip'][str(Wd)]['n'], min_dist=md, inside=ins,
                         ok=(md >= 1.0 - 1e-9 and ins and len(pcs) == l['strip'][str(Wd)]['n'])))
    return rows
