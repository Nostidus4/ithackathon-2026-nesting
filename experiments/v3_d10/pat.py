"""D10: wall-fitted column patterns for one piece type (pure geometry, shapely).

Pattern = periodic in x with period `pitch`; one period = column A + column B (B = A (rot180 about band centre | not) shifted by s,
pieces outside [0,Wb] dropped).  A column = vertical stack of a motif (1 piece, or 2 pieces: P(th) + P(th+180) at contact
displacement direction phi) with vertical contact (sphere tracing; distance is 1-Lipschitz so it never overshoots).
All distances use the ORIGINAL polygons with GAP = 1.002 mm.
"""
import math, json
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely import affinity
from shapely.ops import unary_union

GAP = 1.002
TOL = 0.02


def rot_norm(p, th):
    q = affinity.rotate(p, th, origin='centroid')
    x0, y0, _, _ = q.bounds
    return affinity.translate(q, -x0, -y0)


def trace(a, b, dx, dy, t0, tmin=None, tol=TOL, maxit=400):
    """move b along (dx,dy) from t0 (assumed separated) downward until contact (dist-GAP<tol). returns t or None."""
    t = t0
    for _ in range(maxit):
        d = a.distance(affinity.translate(b, t * dx, t * dy))
        if d - GAP < tol:
            return t
        t -= (d - GAP)
        if tmin is not None and t < tmin:
            return None
    return t


def far_t(a, b, dx, dy):
    ax0, ay0, ax1, ay1 = a.bounds
    bx0, by0, bx1, by1 = b.bounds
    return math.hypot(ax1 - ax0, ay1 - ay0) + math.hypot(bx1 - bx0, by1 - by0) + 10


def stack_column(motif, Wb, maxk=60):
    """motif: list of polys (already positioned, min y = 0). stack vertically with contact. returns list of pieces fully in [0,Wb]."""
    placed = [list(motif)]
    cur = list(motif)
    ys = [0.0]
    mu = unary_union(motif)
    for _ in range(maxk):
        prev = unary_union([p for grp in placed[-3:] for p in grp])
        mb = unary_union(motif)
        t0 = far_t(prev, mb, 0, 1) + prev.bounds[3]
        t = trace(prev, mb, 0, 1, t0, tmin=-1e5)
        if t is None:
            break
        placed.append([affinity.translate(p, 0, t) for p in motif])
        if min(p.bounds[1] for p in placed[-1]) > Wb:
            break
    pcs = [p for grp in placed for p in grp if p.bounds[3] <= Wb + 1e-9 and p.bounds[1] >= -1e-9]
    return pcs, placed


def motif_pair(p, th, phi):
    """P(th) at origin, P(th+180) displaced along direction phi (deg) to contact."""
    a = rot_norm(p, th)
    b = rot_norm(p, th + 180)
    # centre both on centroid so that displacement line passes through centres
    ca = a.centroid; cb = b.centroid
    b = affinity.translate(b, ca.x - cb.x, ca.y - cb.y)
    dx, dy = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    t = trace(a, b, dx, dy, far_t(a, b, dx, dy), tmin=-1e5)
    if t is None:
        return None
    b = affinity.translate(b, t * dx, t * dy)
    x0, y0, _, _ = unary_union([a, b]).bounds
    return [affinity.translate(a, -x0, -y0), affinity.translate(b, -x0, -y0)]


def clip(pcs, Wb):
    return [q for q in pcs if q.bounds[1] >= -1e-9 and q.bounds[3] <= Wb + 1e-9]


def nested_pitch(A, B, scan_w=None, step=3.0):
    """smallest x-shift t of B (relative to its given position) s.t. dist(A, B+t) >= GAP; first-contact from far, then
    scan downward in `step` mm over scan_w for deeper (nested) feasibility, refine by bisection."""
    t0 = far_t(A, B, 1, 0) + A.bounds[2] - B.bounds[0] + 2
    t = trace(A, B, 1, 0, t0 + 0, tmin=-1e5)
    if t is None:
        return None
    best = t
    if scan_w is None:
        scan_w = B.bounds[2] - B.bounds[0]
    s = t - step
    lo_lim = t - scan_w
    while s > lo_lim:
        d = A.distance(affinity.translate(B, s, 0))
        if d >= GAP:
            best = s
            # sphere-trace further down while feasible
            s -= max(d - GAP, step)
        else:
            s -= step
    # refine: bisect between best (feasible) and best - step (maybe infeasible)
    if best < t - 1e-9:
        lo, hi = best - step, best
        for _ in range(10):
            mid = (lo + hi) / 2
            if A.distance(affinity.translate(B, mid, 0)) >= GAP:
                hi = mid
            else:
                lo = mid
        best = hi
    return best


def make_B(colpcs, Wb, rot180, s):
    if rot180:
        cx = unary_union(colpcs).centroid.x
        out = [affinity.rotate(q, 180, origin=(cx, Wb / 2)) for q in colpcs]
    else:
        out = list(colpcs)
    out = [affinity.translate(q, 0, s) for q in out]
    return clip(out, Wb)


def eval_pattern(p, A_area, colpcs, Wb, py, nshift=7, rots=(True, False), check=True):
    """best (rho, info) over adjacent-column variants for column pieces colpcs. returns (rho, dict) or (0,None)."""
    A = unary_union(colpcs)
    nA = len(colpcs)
    best = (0.0, None)
    # single-column repeated
    d = nested_pitch(A, A)
    if d is not None:
        rho = nA * A_area / (d * Wb)
        best = (rho, dict(kind='same', s=0.0, rot=False, d1=d, d2=d, n=nA))
    for rot in rots:
        for k in range(max(nshift, 1)):
            s = (-py + 2 * py * k / (nshift - 1)) if nshift > 1 else 0.0
            if (not rot) and abs(s) < 1e-9:
                continue
            Bp = make_B(colpcs, Wb, rot, s)
            if not Bp:
                continue
            B = unary_union(Bp)
            d1 = nested_pitch(A, B)
            if d1 is None:
                continue
            d2 = nested_pitch(B, A)
            if d2 is None:
                continue
            per = d1 + d2
            rho = (nA + len(Bp)) * A_area / (per * Wb)
            if rho > best[0]:
                best = (rho, dict(kind='pair', s=s, rot=rot, d1=d1, d2=d2, n=nA + len(Bp)))
    return best


def search_type(p, Wb=1500.0, angles=None, phis=(None, 0, 45, 90, 135, 180, 225, 270, 315), nshift=7, refine=True, budget_top=4):
    A_area = p.area
    if angles is None:
        mrr = p.minimum_rotated_rectangle
        xs, ys = mrr.exterior.coords.xy
        base = math.degrees(math.atan2(ys[1] - ys[0], xs[1] - xs[0]))
        angles = sorted({round((-base + k * 90 + d) % 180, 3) for k in range(2) for d in (-4, -2, -1, 0, 1, 2, 4)} |
                        {float(a) for a in range(0, 180, 6)})
    cache = {}

    def run(th, phi, nsh):
        m = [rot_norm(p, th)] if phi is None else motif_pair(p, th, phi)
        if m is None:
            return 0, None
        pcs, placed = stack_column(m, Wb)
        if not pcs:
            return 0, None
        py = (placed[1][0].bounds[1] - placed[0][0].bounds[1]) if len(placed) > 1 else Wb
        # normalise x so min x = 0 (cosmetic)
        r, info = eval_pattern(p, A_area, pcs, Wb, max(py, 1.0), nshift=nsh)
        if info:
            info.update(th=th, phi=phi, m=len(pcs), py=py)
        return r, info

    res = []
    for th in angles:
        for phi in phis:
            r, info = run(th, phi, 0)  # proxy: same + rot180 s=0 only
            if info:
                res.append((r, th, phi))
    res.sort(key=lambda x: -x[0])
    # second stage: top 50 proxies get 3 shifts
    res2 = []
    for r, th, phi in res[:50]:
        r2, info = run(th, phi, 3)
        res2.append((max(r, r2), th, phi))
    res = sorted(res2, key=lambda x: -x[0])
    top = []
    seen = set()
    for r, th, phi in res:
        if (round(th), phi) in seen:
            continue
        seen.add((round(th), phi)); top.append((r, th, phi))
        if len(top) >= budget_top:
            break
    best = (0, None)
    for r, th, phi in top:
        cand = [th]
        if refine:
            cand += [th + d for d in (-3, -2, -1, -0.5, 0.5, 1, 2, 3)]
        for t2 in cand:
            r2, info = run(t2 % 360, phi, nshift)
            if info and r2 > best[0]:
                best = (r2, info)
        if refine and best[1]:
            thb, phib = best[1]['th'], best[1]['phi']
            for d in (-0.4, -0.2, -0.1, 0.1, 0.2, 0.4):
                r2, info = run((thb + d) % 360, phib, nshift)
                if info and r2 > best[0]:
                    best = (r2, info)
    return best


def build(p, info, Wb, nper=3):
    """materialise nper periods: returns list of polys (original shape copies)."""
    th, phi = info['th'], info['phi']
    m = [rot_norm(p, th)] if phi is None else motif_pair(p, th, phi)
    pcs, _ = stack_column(m, Wb)
    A = unary_union(pcs)
    out = []
    per = info['d1'] + info['d2']
    if info['kind'] == 'same':
        for i in range(nper * 2):
            out += [affinity.translate(q, i * info['d1'], 0) for q in pcs]
    else:
        Bp = make_B(pcs, Wb, info['rot'], info['s'])
        for i in range(nper):
            out += [affinity.translate(q, i * per, 0) for q in pcs]
            out += [affinity.translate(q, i * per + info['d1'], 0) for q in Bp]
    return out


def verify(polys, Wb):
    ok = all(q.bounds[1] >= -1e-6 and q.bounds[3] <= Wb + 1e-6 for q in polys)
    tree = shapely.STRtree(polys)
    mind = 1e9
    for i, q in enumerate(polys):
        for j in tree.query(q.buffer(3.0)):
            if j > i:
                mind = min(mind, q.distance(polys[j]))
    return ok and mind >= 1.0, mind
