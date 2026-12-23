"""E3: rigid pair meta-pieces.  For a type: P (centred at its centroid) and its 180-degree partner -P + d, d on the boundary of
the no-fit region N = Pb (+) Pb (Pb = P buffered by 0.502 mm, so the true gap is 1.004 mm).  The pair is scored by compactness
(2A / convex hull area  or  2A / minimum rotated rectangle area) and turned into ONE simple polygon by bridging the two pieces
with a 0.5 mm wide connector across the gap (holes enclosed by the bridge are filled)."""
import sys, json, math, os
import numpy as np
import shapely
from shapely.geometry import Polygon, LineString, MultiPoint
from shapely.ops import nearest_points, unary_union
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6/experiments/v3_d6')
import lattice as L
from shapely import affinity
BUF = 0.502


def pair_design(verts, score='hull', step=None, ntry=60, bridge_w=0.5):
    v = np.array(verts, float)
    P0 = Polygon(v); A = P0.area
    cen = np.array(P0.centroid.coords[0]); Pv = v - cen
    P = Polygon(Pv)
    Pb = P.buffer(BUF, join_style='mitre', mitre_limit=5.0)
    Tb = L.tris_of(Pb)
    N = L.mink(Tb, Tb)
    rg = L.Rings(N)
    step = step or max(1.5, math.sqrt(A) / 60)
    ids, ss, D = rg.sample(step)
    Q = Pv
    hull_single = A / P.convex_hull.area
    sc = np.empty(len(D))
    for i, d in enumerate(D):
        pts = np.vstack([Pv, -Pv + d])
        h = MultiPoint(pts).convex_hull
        sc[i] = 2 * A / (h.area if score == 'hull' else h.minimum_rotated_rectangle.area)
    order = np.argsort(-sc)[:ntry]
    for i in order:
        d = D[i]
        B = Polygon(-Pv + d)
        if not B.is_valid: B = B.buffer(0)
        if P.distance(B) < 1.0: continue
        p, q = nearest_points(P, B)
        u = np.array(q.coords[0]) - np.array(p.coords[0]); n = np.hypot(*u)
        if n < 1e-9: continue
        u /= n
        a = np.array(p.coords[0]) - 0.4 * u; b = np.array(q.coords[0]) + 0.4 * u
        br = LineString([a, b]).buffer(bridge_w / 2, cap_style='flat')
        U = unary_union([P, B, br])
        if U.geom_type != 'Polygon': continue
        filled = Polygon(U.exterior)
        if filled.area > 1.04 * 2 * A: continue
        if not filled.is_valid or not filled.exterior.is_simple: continue
        poly = shapely.geometry.polygon.orient(filled, 1.0)
        hull_pair = 2 * A / MultiPoint(np.vstack([Pv, -Pv + d])).convex_hull.area
        mrr_pair = 2 * A / MultiPoint(np.vstack([Pv, -Pv + d])).convex_hull.minimum_rotated_rectangle.area
        mrr_single = A / P.minimum_rotated_rectangle.area
        return dict(d=d.tolist(), area=A, centroid=cen.tolist(), Pv=Pv.tolist(), meta=[list(c) for c in poly.exterior.coords[:-1]],
                    meta_area=poly.area, fill_ratio=poly.area / (2 * A), hull_single=hull_single, hull_pair=hull_pair,
                    mrr_single=mrr_single, mrr_pair=mrr_pair, score=score, rank=int(np.where(order == i)[0][0]),
                    gap=P.distance(B), n_cand=len(D))
    return None


if __name__ == '__main__':
    import time
    inst = json.load(open(f'/Users/mac/Documents/ITHackathon/data/official_repo/train/{sys.argv[1]}.json'))
    t = time.time(); r = pair_design(inst['pieces'][int(sys.argv[2])]['vertices'], sys.argv[3] if len(sys.argv) > 3 else 'hull')
    print({k: v for k, v in r.items() if k not in ('Pv', 'meta')}, round(time.time() - t, 1), len(r['meta']))
