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

SAFE = 0.002          # accepted overlap depth (mm) by _check (area proxy and vertex depth); the exam allows 0.01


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
            if x.area > 0:
                worst = max(worst, 2 * x.area / max(x.length, 1e-9))
                for u, v in ((polys[i], polys[j]), (polys[j], polys[i])):    # tips: depth of the vertices of the overlap inside both pieces
                    pts = shapely.get_coordinates(x); pp = shapely.points(pts)
                    worst = max(worst, float(np.max(np.minimum(shapely.distance(pp, u.exterior), shapely.distance(pp, v.exterior)))))
    out = max(max(max(-p.bounds[1], p.bounds[3] - W) for p in polys), 0.0)
    return worst, out


def _length(polys): return max(p.bounds[2] for p in polys) - min(p.bounds[0] for p in polys)


def _constraints(polys, thr, maxv=8):
    """Rows (p, q, mx, my, d): m.(delta_p - delta_q) >= -d, m = unit vector from the nearest boundary point of q to a vertex of p
    that is within thr of q (d = that distance); rows for both directions of every neighbouring pair. Vectorised."""
    tree = shapely.STRtree(polys); a, b = tree.query(polys, predicate="dwithin", distance=thr)
    m = a < b; a, b = a[m], b[m]
    if not len(a): return []
    PA = np.array(polys, dtype=object); pp = np.concatenate([a, b]); qq = np.concatenate([b, a])
    xy = [np.asarray(polys[i].exterior.coords)[:-1] for i in range(len(polys))]
    cnt = np.array([len(x) for x in xy])[pp]; rep = np.repeat(np.arange(len(pp)), cnt)
    pts = shapely.points(np.concatenate([xy[i] for i in pp])); qg = PA[qq[rep]]
    d = shapely.distance(pts, qg); keep = d < thr
    # keep the maxv nearest vertices per (p, q) task
    idx = np.where(keep)[0]; idx = idx[np.lexsort((d[idx], rep[idx]))]; r = rep[idx]
    first = np.r_[0, np.where(np.diff(r) != 0)[0] + 1]; rank = np.arange(len(r)) - np.repeat(first, np.diff(np.r_[first, len(r)]))
    idx = idx[rank < maxv]
    ln = shapely.shortest_line(pts[idx], qg[idx]); c = shapely.get_coordinates(ln).reshape(-1, 2, 2)
    v = c[:, 0] - c[:, 1]; n = np.hypot(v[:, 0], v[:, 1]); rows = []
    for k, i in enumerate(idx):
        P_, Q_ = pp[rep[i]], qq[rep[i]]
        if n[k] < 1e-7:                                              # on / in the boundary: use the nearest edge normal of q
            ec = np.asarray(polys[Q_].exterior.coords); e = ec[1:] - ec[:-1]; mid = (ec[1:] + ec[:-1]) / 2
            kk = int(np.argmin(np.hypot(*(mid - c[k, 0]).T))); nv = np.array([e[kk][1], -e[kk][0]]); nv /= max(np.hypot(*nv), 1e-12)
            if not polys[Q_].exterior.is_ccw: nv = -nv
            rows.append((P_, Q_, nv[0], nv[1], 0.0))
        else: rows.append((P_, Q_, v[k, 0] / n[k], v[k, 1] / n[k], float(n[k])))
    return rows


def slp(items, placed, W, seconds=20.0, tr=3.0, tol=SAFE, log=None, min_gain=5e-5):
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
            stall = (stall + 1 if hist[-2] - hist[-1] < min_gain * hist[-2] else 0) if ok else stall
            if stall >= 2: break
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


# ---------------------------------------------------------------- order level
def _slp_job(a):
    items, placed, W, secs = a
    P, L, _ = slp(items, placed, W, seconds=secs)
    return P


def polish_plan(pl, seconds=12.0, workers=None):
    """SLP on every marker of the final integer plan, in parallel, then the integer programme again. `pl` is a finished Planner.
    Returns (fabric_before, fabric_after, plan) in mm of length. Columns only change when planner.accept() takes the shorter layout
    (exact f64 length, overlap below SAFE_OVERLAP, inside the cloth); translations only, so one_way / per_set are unaffected.

    Hook in Planner.run (not installed): reserve `seconds` of the budget, i.e. `self.budget -= seconds` before starting the
    worker threads, and after `for t in th: t.join()` call `polish.polish_plan(self, seconds)` before `us = self.usable()`."""
    from concurrent.futures import ThreadPoolExecutor
    us = pl.usable(); y = pl.ilp(us); before = sum(us[n].L * v for n, v in y.items())
    if not y: return before, before, y
    t0 = time.time(); jobs = {n: (pl.items(n, us[n].flips), us[n].placed, pl.o.W, max(1.0, seconds - 1)) for n in y}
    with ThreadPoolExecutor(workers or len(jobs)) as ex: out = dict(zip(jobs, ex.map(_slp_job, jobs.values())))
    for n, P in out.items(): pl.accept(n, us[n].flips, P)
    us = pl.usable(); y2 = pl.ilp(us); after = sum(us[n].L * v for n, v in y2.items())
    return before, after, y2
