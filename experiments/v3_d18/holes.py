"""Hole-size distribution of a large-piece layout and the share of free area a small piece type could use."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, shapely
from shapely.geometry import box
from shapely.ops import unary_union
from shapely import affinity
import common as C
from portfolio import centred_polys

def hole_stats(s, items, N):
    inst = C.load(s); tpc = centred_polys(inst)
    lt, A = C.large_types(inst)
    small = [i for i in range(len(inst['pieces'])) if i not in lt]
    polys = [affinity.translate(affinity.rotate(tpc[t], th, origin=(0, 0)), cx, cy) for t, th, cx, cy in items]
    X = max(p.bounds[2] for p in polys)
    free = box(0, 0, X, 1500).difference(unary_union([p.buffer(1.0) for p in polys]))
    comps = list(free.geoms) if hasattr(free, 'geoms') else [free]
    areas = np.array(sorted([c.area for c in comps], reverse=True))
    # inradius of the small types (smallest across them) and area of the smallest small piece
    rin = sorted(shapely.maximum_inscribed_circle(tpc[i]).length for i in small)
    amin = min(tpc[i].area for i in small)
    out = dict(X=X, free_area=float(free.area), n_comp=len(comps), comp_top=[round(a) for a in areas[:6]])
    out['free_frac_of_strip'] = float(free.area / (1500 * X))
    # usable: opening by the smallest small-type inradius; and share in components that can host the smallest piece
    r = rin[0] * 0.9
    op = free.buffer(-r).buffer(r)
    out['usable_open_r_min'] = float(op.area / free.area)
    out['in_comp_ge_smallest'] = float(sum(a for a in areas if a >= amin) / areas.sum())
    out['r_min_small'] = float(rin[0]); out['a_min_small'] = float(amin)
    out['small_area_total'] = float(sum(tpc[i].area * inst['pieces'][i]['quantity'] * N for i in small))
    return out

if __name__ == '__main__':
    for fn in sys.argv[1:]:
        d = json.load(open(fn)); b = d['best']
        print(d['set'], d['N'], {k: (round(v, 3) if isinstance(v, float) else v) for k, v in hole_stats(d['set'], b['items'], d['N']).items()})
