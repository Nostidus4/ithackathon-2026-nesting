"""E2: lattice-seeded start for a mixed k-kit block: each large type's k*q copies as double-lattice clusters (pairs kept
together), clusters packed greedily left to right (slide left until they touch), small pieces scattered to the right."""
import json, math, os, sys, random
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seedlib as S
from shapely.geometry import Polygon as _P


def build(setname, k, seed, T, slide_step=4.0, small_dens=0.65, tdens=0.75, mode='patch'):
    inst = json.load(open(f'{S.TRAIN}/{setname}.json'))
    pcs = inst['pieces']
    areas = [Polygon(p['vertices']).area for p in pcs]
    cents = [Polygon(p['vertices']).centroid for p in pcs]
    large = [i for i in range(len(pcs)) if (setname, i) in T]
    large.sort(key=lambda i: -areas[i] * pcs[i]['quantity'])
    items, meta = [], dict(types={})
    cl_list = []
    placed = None
    right = 0.0
    units = []
    def s3phis(i):
        # S3-compatible angles: v + {0,90,180,270}, v = 90 - long axis of min-area rotated rect (as kas_blocks::orient)
        P = _P(pcs[i]['vertices']); r = P.minimum_rotated_rectangle
        c = list(r.exterior.coords); e = [(c[j+1][0]-c[j][0], c[j+1][1]-c[j][1]) for j in range(2)]
        e = max(e, key=lambda t: math.hypot(*t)); a = math.degrees(math.atan2(e[1], e[0])) % 180.0
        v = 90.0 - a
        return [math.radians((v + 90*q) % 360) for q in range(4)]
    for i in large:
        rec = T[(setname, i)]
        n = k * pcs[i]['quantity']
        if mode == 'patch':
            units.append((i, S.cluster(rec, n, obj='area'), n))
        else:  # loose rigid pairs (piece + rot180 partner at the lattice pair offset) and one single for odd n
            if n // 2: pc = S.cluster(rec, 2, m=1, obj='area', phis=s3phis(i))
            for _ in range(n // 2): units.append((i, json.loads(json.dumps(pc, default=float)), 2))
            if n % 2: units.append((i, S.cluster(rec, 1, m=1, obj='area', phis=s3phis(i)), 1))
    for i, cl, n in units:
        rec = T[(setname, i)]
        polys = [S.poly_of(np.array(rec['centered_vertices']), it[1], it[2], it[3]).buffer(0.5, join_style='mitre') for it in cl['items']]
        cu = unary_union(polys)
        ys = [p_.bounds for p_ in polys]
        ylo = min(b[1] for b in ys); yhi = max(b[3] for b in ys)
        best = None
        prep = shapely.prepared.prep(placed) if placed is not None else None
        for dy in np.linspace(-ylo + 1.0, S.H - 1.0 - yhi, 12 if placed is not None else 1):
            cu_y = shapely.affinity.translate(cu, 0, dy)
            dx = right
            if prep is not None:
                while dx > 0 and not prep.intersects(shapely.affinity.translate(cu_y, dx - slide_step, 0)):
                    dx -= slide_step
            else:
                dx = 0.0
            # score: leftmost right edge of the cluster
            sc = dx + cu_y.bounds[2]
            if best is None or sc < best[0]: best = (sc, dx, dy)
        _, dx, dy = best
        cu = shapely.affinity.translate(cu, 0, dy)
        for it in cl['items']: it[3] += dy
        cl_list.append((i, dx, cl['items']))
        cu = shapely.affinity.translate(cu, dx, 0)
        placed = cu if placed is None else unary_union([placed, cu])
        right = placed.bounds[2]
        meta['types'][str(i)] = dict(n=k * pcs[i]['quantity'], t=cl['t'], lat=cl['lat'], cluster_dens=cl['dens'], cluster_w=cl['width'], dx=dx)
    # small pieces: random scatter in a region to the right with density small_dens
    rnd = random.Random(seed * 1000 + k)
    small = [i for i in range(len(pcs)) if i not in large]
    As = sum(areas[i] * pcs[i]['quantity'] * k for i in small)
    wreg = As / (S.H * small_dens)
    # compress the cluster arrangement (clusters are moved rigidly; overlaps between clusters allowed) so the start has
    # density ~ tdens; `presep` removes the overlaps
    Atot = sum(areas[i] * pcs[i]['quantity'] * k for i in range(len(pcs)))
    W0 = Atot / (S.H * tdens)
    f = min(1.0, max(0.2, (W0 - wreg - 5.0) / max(right, 1.0)))
    for i, dx, its in cl_list:
        for it in its:
            items.append([i, it[1], it[2] + dx * f, it[3]])
    right_full = right
    right = right * f
    x0 = right + 5.0
    for i in small:
        for _ in range(k * pcs[i]['quantity']):
            items.append([i, rnd.uniform(0, 360), x0 + rnd.uniform(0, max(wreg, 1)), rnd.uniform(20, S.H - 20)])
    width = x0 + wreg + 40
    meta['compress_f'] = f
    meta['lattice_region_w'] = right_full; meta['small_region_w'] = wreg
    meta['start_dens'] = sum(areas[i] * pcs[i]['quantity'] * k for i in range(len(pcs))) / (S.H * width)
    meta.update(mode=mode, set=setname, k=k, seed=seed, n_items=len(items), n_large=len(large), width=width, large_types=large)
    return dict(width=width, items=items), meta


if __name__ == '__main__':
    T = S.load_types()
    st, meta = build(sys.argv[1], int(sys.argv[2]), 0, T)
    print(meta)
