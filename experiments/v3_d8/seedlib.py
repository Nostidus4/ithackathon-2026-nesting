"""D8: build lattice-seeded start layouts (kas frame: x in [0,width], y in [0,1500], items = [type, theta_deg, cx, cy],
(cx, cy) = centroid position, as in kas placements) from the D6 double lattices."""
import json, glob, math, os
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity

H = 1500.0
HERE = os.path.dirname(os.path.abspath(__file__))
D6T = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6/results/bench/v3_d6/types'
D8T = os.path.join(HERE, '../../results/bench/v3_d8/types')
TRAIN = '/Users/mac/Documents/ITHackathon/data/official_repo/train'


def load_types():
    """(set, type) -> D6 record (double lattices etc.)."""
    out = {}
    for d in (D6T, D8T):
        for f in glob.glob(d + '/*.json'):
            r = json.load(open(f))
            out[(r['set'], r['type'])] = r
    return out


def rot(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[c, -s], [s, c]])


def _cand_phis(lat):
    ph = {round(lat['strip'][w]['phi'], 6) for w in lat['strip']}
    return sorted(ph)


def cluster(rec, n, m=8, wmax_mult=2.5, obj='width', phis=None):
    """n copies of the type as double-lattice pairs, clipped to the 1500-high strip (pairs kept together, an odd copy
    is a single lattice A piece).  Best over the 3 lattices x phi from D6 x m*m offsets (min x extent).
    Returns dict(items=[[type, theta_deg, cx, cy]], width, dens, lat, phi)."""
    Pv = np.array(rec['centered_vertices'], float)
    A = rec['area']
    wmax = wmax_mult * n * A / (H * 0.85) + 2 * math.sqrt(A) + 50
    best = None
    for li, lat in enumerate(rec['double']):
        t = np.array(lat['t'])
        for phi in (_cand_phis(lat) if phis is None else phis):
            Rm = rot(phi)
            v1 = Rm @ np.array(lat['v1']); v2 = Rm @ np.array(lat['v2']); tr = Rm @ t
            SA = Pv @ Rm.T
            SB = (-Pv + t) @ Rm.T
            bA = (SA[:, 0].min(), SA[:, 1].min(), SA[:, 0].max(), SA[:, 1].max())
            bB = (SB[:, 0].min(), SB[:, 1].min(), SB[:, 0].max(), SB[:, 1].max())
            M = np.array([v1, v2]).T
            Mi = np.linalg.inv(M)
            cr = np.array([[-300, -300], [-300, H + 300], [wmax + 300, -300], [wmax + 300, H + 300]])
            ij = cr @ Mi.T
            i0, i1 = int(np.floor(ij[:, 0].min())) - 1, int(np.ceil(ij[:, 0].max())) + 1
            j0, j1 = int(np.floor(ij[:, 1].min())) - 1, int(np.ceil(ij[:, 1].max())) + 1
            I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
            P0 = I.ravel()[:, None] * v1 + J.ravel()[:, None] * v2
            g = (np.arange(m) + 0.5) / m
            for al in g:
                for be in g:
                    X = P0 + al * v1 + be * v2
                    okA = (X[:, 0] + bA[0] >= 0) & (X[:, 1] + bA[1] >= 0) & (X[:, 0] + bA[2] <= wmax) & (X[:, 1] + bA[3] <= H)
                    okB = (X[:, 0] + bB[0] >= 0) & (X[:, 1] + bB[1] >= 0) & (X[:, 0] + bB[2] <= wmax) & (X[:, 1] + bB[3] <= H)
                    both = np.where(okA & okB)[0]
                    npair = n // 2
                    if len(both) < npair: continue
                    xmaxp = np.maximum(X[both, 0] + bA[2], X[both, 0] + bB[2])
                    ordp = both[np.argsort(xmaxp)][:npair]
                    chosen = [(X[i], 0) for i in ordp] + [(X[i], 1) for i in ordp]
                    if n % 2:
                        rest = np.setdiff1d(np.where(okA)[0], ordp)
                        if len(rest) == 0: continue
                        # cheapest extra A: the one that least increases the extent
                        cur = max([x[0] + (bB[2] if f else bA[2]) for x, f in chosen], default=0.0)
                        xa = X[rest, 0] + bA[2]
                        k = rest[np.argmin(np.maximum(xa, cur))]
                        chosen.append((X[k], 0))
                    lo = min(x[0] + (bB[0] if f else bA[0]) for x, f in chosen)
                    hi = max(x[0] + (bB[2] if f else bA[2]) for x, f in chosen)
                    w = hi - lo
                    ylo = min(x[1] + (bB[1] if f else bA[1]) for x, f in chosen)
                    yhi = max(x[1] + (bB[3] if f else bA[3]) for x, f in chosen)
                    score = w if obj == 'width' else w * (yhi - ylo)
                    if best is None or score < best['score']:
                        best = dict(score=score, width=w, lat=li, phi=phi, lo=lo, chosen=chosen, Rm=Rm, tr=tr)
    if best is None: raise RuntimeError('no cluster')
    items = []
    for x, f in best['chosen']:
        if f == 0: items.append([rec['type'], math.degrees(best['phi']) % 360, float(x[0] - best['lo']), float(x[1])])
        else:
            c = x + best['tr']
            items.append([rec['type'], (math.degrees(best['phi']) + 180) % 360, float(c[0] - best['lo']), float(c[1])])
    return dict(items=items, width=float(best['width']), dens=n * A / (H * best['width']), lat=best['lat'], phi=best['phi'],
                t=rec['double'][best['lat']]['t'])


def poly_of(Pv, theta_deg, cx, cy):
    th = math.radians(theta_deg)
    p = Polygon(Pv)
    return affinity.translate(affinity.rotate(p, theta_deg, origin=(0, 0)), cx, cy)


def overlap_report(rec, items):
    """min pairwise distance (mm) among items using original polygons (must be >= ~1 for a feasible cluster)."""
    Pv = np.array(rec['centered_vertices'], float)
    ps = [poly_of(Pv, it[1], it[2], it[3]) for it in items]
    md = 1e9
    for i in range(len(ps)):
        for j in range(i + 1, len(ps)):
            md = min(md, ps[i].distance(ps[j]))
    return md
