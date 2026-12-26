"""F34 step 1: which pieces have a geometric mirror twin (same size, same quantity)?
Mirror about x (y -> -y) and mirror about y (= mirror x + 180 turn) both tried; aligned by centroid.
Distance = Hausdorff between outlines (mm); tolerance levels exact<0.01, 0.1, 1 mm."""
import json, glob, os, sys
from shapely.geometry import Polygon
from shapely import affinity
TOLS = [0.01, 0.1, 1.0]

def poly(p): return Polygon(p['vertices']).buffer(0)

def dist(a, b):
    """best over mirror-x and mirror-y of Hausdorff after centroid align; returns (hd, symdiff/area)"""
    best = None
    for mode in ('mx', 'my'):
        m = affinity.scale(a, 1, -1, origin=(0, 0)) if mode == 'mx' else affinity.scale(a, -1, 1, origin=(0, 0))
        ca, cb = m.centroid, b.centroid
        m = affinity.translate(m, cb.x - ca.x, cb.y - ca.y)
        hd = m.boundary.hausdorff_distance(b.boundary)
        sd = m.symmetric_difference(b).area / b.area
        if best is None or hd < best[0]: best = (hd, sd, mode)
    return best

def analyse(path):
    d = json.load(open(path)); out = {}
    tot = 0; cover = {t: 0 for t in TOLS}; selfc = {t: 0 for t in TOLS}; cover_q = {t: 0 for t in TOLS}
    sizes_full = {t: [] for t in TOLS}
    for S in d['order']:
        ps = [p for p in d['pieces'] if p['size'] == S]
        P = [poly(p) for p in ps]
        n = len(ps); ok = {t: 0 for t in TOLS}
        for i in range(n):
            tot += P[i].area * ps[i]['quantity']
            # self symmetry
            hs = dist(P[i], P[i])[0]
            bestj = (1e18, None)
            for j in range(n):
                if j == i or ps[j]['quantity'] != ps[i]['quantity']: continue
                h = dist(P[i], P[j])[0]
                if h < bestj[0]: bestj = (h, j)
            for t in TOLS:
                a = P[i].area * ps[i]['quantity']
                if hs < t: selfc[t] += a; cover[t] += a; ok[t] += 1
                elif bestj[0] < t: cover[t] += a; ok[t] += 1
        for t in TOLS: sizes_full[t].append(ok[t] == n)
    return tot, cover, selfc, sizes_full

if __name__ == '__main__':
    print('order | pieces | area share with twin-or-self at <0.01 / <0.1 / <1 mm | of which self-symmetric | sizes fully covered (of n) at same tols')
    for f in sorted(glob.glob('data/*.json')):
        tot, cover, selfc, sf = analyse(f)
        n = len(json.load(open(f))['order'])
        print(os.path.basename(f), ' '.join(f"{100*cover[t]/tot:5.1f}%" for t in TOLS), '| self', ' '.join(f"{100*selfc[t]/tot:5.1f}%" for t in TOLS), '| full sizes', ' '.join(f"{sum(sf[t])}/{n}" for t in TOLS), flush=True)
