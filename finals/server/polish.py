"""Final shortening step for one finished marker (issue #51).  Experimental: see the issue for the measured result.

    polish(o, items, placed, seconds, mode="slp", ...) -> (length, placed)   # never longer than the input

`items`/`placed` are in the engine frame (core.build_items, MarkerRun.best): placed = [(item, deg, tx, ty)].
Modes:
  slp    sequential linear programming: every piece moves at once, non-overlap is linearised with the nearest
         boundary point of each neighbour (vertex to polygon distances), trust region, exact check and backtracking.
  lns    targeted ruin and recreate: free the pieces near the right edge and near the emptiest bands, pin the rest
         (engine `pinned`, one engine item per piece) and re-solve at a smaller length.
  swap   same id / different size exchange and 0/180 flips of single pieces followed by a short compression.
The hook for planner.py would be one call on the final columns before the integer programme; none is installed.
"""
from __future__ import annotations
import math, time
import numpy as np
import shapely
from shapely.geometry import Polygon
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from .core import max_overlap, rot, to_placements

SAFE = 0.004          # accepted overlap (mm); the exam allows 0.01, planner.accept uses 0.006


def _polys(items, placed):
    out = []
    for i, deg, tx, ty in placed:
        v = rot(items[int(i)].piece["vertices"], int(round(deg)) % 360)
        out.append(Polygon([(x + tx, y + ty) for x, y in v]))
    return out


def _check(polys, W):
    """(max overlap depth proxy, outside) for polygons; same proxy as planner.accept."""
    from shapely import STRtree
    t = STRtree(polys); worst = 0.0
    a, b = t.query(polys, predicate="intersects")
    for i, j in zip(a, b):
        if i < j:
            x = polys[i].intersection(polys[j])
            if x.area > 0: worst = max(worst, 2 * x.area / max(x.length, 1e-9))
    out = max(max(max(-p.bounds[1], p.bounds[3] - W) for p in polys), 0.0)
    return worst, out


def _length(polys): return max(p.bounds[2] for p in polys) - min(p.bounds[0] for p in polys)


def _constraints(polys, thr, maxv=8):
    """Rows (i, j, mx, my, d): m.(delta_i - delta_j) >= -d with m the outward normal at a vertex of piece i that
    is within thr of piece j (and the symmetric rows for the vertices of j)."""
    tree = shapely.STRtree(polys); a, b = tree.query(polys, predicate="dwithin", distance=thr)
    rows = []
    for i, j in zip(a, b):
        if i >= j: continue
        for p, q in ((i, j), (j, i)):                                   # vertices of p against polygon q
            xy = np.asarray(polys[p].exterior.coords)[:-1]
            pts = shapely.points(xy); d = shapely.distance(pts, polys[q])
            idx = np.where(d < thr)[0]
            if len(idx) > maxv: idx = idx[np.argsort(d[idx])[:maxv]]
            for k in idx:
                near = shapely.shortest_line(pts[k], polys[q].exterior)
                c = np.asarray(near.coords); v = c[0] - c[1]; n = np.hypot(*v)
                if n < 1e-7:                                            # on the boundary: use the edge normal
                    ec = np.asarray(polys[q].exterior.coords); e = ec[1:] - ec[:-1]
                    mid = (ec[1:] + ec[:-1]) / 2; kk = int(np.argmin(np.hypot(*(mid - c[0]).T)))
                    nv = np.array([e[kk][1], -e[kk][0]]); nv /= max(np.hypot(*nv), 1e-12)
                    if not polys[q].exterior.is_ccw: nv = -nv           # outward of a ccw ring is to the right
                    v = nv; n = 1.0; dist = 0.0
                else:
                    dist = n; v = v / n
                if polys[q].contains(pts[k]): dist = 0.0; v = -v        # inside: push out along the way back
                rows.append((p, q, v[0], v[1], dist) if True else None)
    return rows


def slp(items, placed, W, seconds=20.0, tr=3.0, tol=SAFE, log=None):
    """Sequential LP. Returns (placed', length) with length <= input length."""
    t0 = time.time(); P = [list(p) for p in placed]; polys = _polys(items, placed); N = len(polys)
    best_len = _length(polys); hist = [best_len]
    tr0 = tr; stall = 0
    while time.time() - t0 < seconds:
        thr = 3.0 * tr + 1.0
        rows = _constraints(polys, thr)
        B = np.array([p.bounds for p in polys]); xmin = B[:, 0].min()
        nv = 2 * N + 1; ri, ci, vv, rhs = [], [], [], []; r = 0
        for p, q, mx, my, d in rows:             # m.(dp - dq) >= -d   ->  -m.dp + m.dq <= d
            ri += [r] * 4; ci += [2 * p, 2 * p + 1, 2 * q, 2 * q + 1]; vv += [-mx, -my, mx, my]; rhs.append(d - 1e-4); r += 1
        for k in range(N):                        # dx_k - L <= -maxx_k ; right edge as variable L (relative to xmin)
            ri += [r, r]; ci += [2 * k, 2 * N]; vv += [1.0, -1.0]; rhs.append(-(B[k, 2] - xmin)); r += 1
        A = coo_matrix((vv, (ri, ci)), shape=(r, nv)).tocsr()
        lo = np.empty(nv); hi = np.empty(nv)
        for k in range(N):
            lo[2 * k], hi[2 * k] = max(-tr, -(B[k, 0] - xmin)), tr
            lo[2 * k + 1] = max(-tr, -B[k, 1]); hi[2 * k + 1] = min(tr, W - B[k, 3])
        lo[2 * N] = 0; hi[2 * N] = best_len + 1
        c = np.zeros(nv); c[2 * N] = 1
        res = linprog(c, A_ub=A, b_ub=np.array(rhs), bounds=list(zip(lo, hi)), method="highs")
        if res.status != 0: tr *= .5;
        else:
            dl = res.x[:2 * N]; ok = False
            for lam in (1.0, .5, .25, .1):
                np_ = [shapely.affinity.translate(p, lam * dl[2 * k], lam * dl[2 * k + 1]) for k, p in enumerate(polys)]
                L = _length(np_)
                if L < best_len - 1e-4 and all(_check(np_, W)[0] <= tol for _ in (0,)) and _check(np_, W)[1] <= tol:
                    polys = np_
                    for k in range(N): P[k][2] += lam * dl[2 * k]; P[k][3] += lam * dl[2 * k + 1]
                    best_len = L; ok = True; break
            hist.append(best_len)
            stall = stall + 1 if len(hist) > 1 and hist[-2] - hist[-1] < 0.01 else 0
            if stall >= 3: break
            if log: log(f"  slp len {best_len:.3f} lp {res.x[2*N]:.3f} lam {lam if ok else 0} tr {tr:.2f} rows {len(rows)}")
            tr = min(tr0 * 4, tr * 1.5) if ok else tr * .5
        if tr < 0.02: break
    return [tuple(p) for p in P], best_len, hist


# ---------------------------------------------------------------- (b) ruin and recreate
def lns(o, items, placed, seconds, seed=0, shrink=0.004, band=0.08, nwin=2, win=0.12, workers=1):
    """Free the pieces at the right edge (maxx > (1-band)L) and those whose centroid lies in the `nwin` emptiest windows of
    width win*L, pin everything else (one engine item per piece) and let the engine re-solve at (1-shrink)L.
    Returns (items2, placed2, L2): a layout over a per-piece item list (same polygons, set ids kept); L2 <= input length or None."""
    import random
    from .core import MarkerRun, Item
    rnd = random.Random(seed); polys = _polys(items, placed); L = _length(polys); x0 = min(p.bounds[0] for p in polys)
    cx = np.array([p.centroid.x - x0 for p in polys]); ar = np.array([p.area for p in polys]); mx = np.array([p.bounds[2] - x0 for p in polys])
    w = win * L * rnd.uniform(.7, 1.3); nb = max(1, int(L // w)); b = np.minimum((cx // w).astype(int), nb - 1)
    fill = np.array([ar[b == k].sum() for k in range(nb)]) / (w * o.W)
    order = [k for k in np.argsort(fill + np.array([rnd.random() * .02 for _ in range(nb)])) ][:nwin]
    free = (mx > (1 - band) * L) | np.isin(b, order)
    items2, warm, cnt, pinned = [], [], {}, []
    for k, (i, deg, tx, ty) in enumerate(placed):
        it = items[int(i)]; j = cnt.get(int(i), 0); cnt[int(i)] = j + 1; deg = int(round(deg)) % 360
        angles = [0.0, 180.0] if free[k] and len(it.angles) > 1 else [float(deg)]
        items2.append(Item(it.size, it.piece, angles, [it.slots[j]]))
        warm.append((k, float(deg), tx - x0 + .01, ty))
        if not free[k]: pinned.append(k)
    Lt = L * (1 - shrink)
    run = MarkerRun(o, items2, seconds, seed=seed + 1, workers=workers, explore_frac=.3, warm={"strip_width": Lt + .05, "items": warm}, pinned=pinned)
    r = run.run()
    return items2, (r[1] if r else None), (r[0] if r else None), int(free.sum()), len(free)
