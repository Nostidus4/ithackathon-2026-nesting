"""NFP-based constructive placement (Bottom-Left on No-Fit Polygons), discrete rotations.

See research/exp_A_nfp_blf.md for the description.  Entry points:
    solve(instance, time_limit_s, seed)            -> best configuration
    make_solver(**cfg)                              -> configured solver (ablation)
"""
from __future__ import annotations

import ctypes
import math
import os
import random
import time

import numpy as np
import pyclipper
import shapely
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon

from nesting import Solution
from nesting.geometry import outer_offset

HERE = os.path.dirname(os.path.abspath(__file__))
_lib = ctypes.CDLL(os.path.join(HERE, "libmsum.dylib" if os.uname().sysname == "Darwin" else "libmsum.so"))
_lib.msum_batch.restype = ctypes.c_long
_P64 = ctypes.POINTER(ctypes.c_int64)
_P32 = ctypes.POINTER(ctypes.c_int)
_lib.msum_batch.argtypes = [_P64, _P32, ctypes.c_int, _P64, _P32, ctypes.c_int, _P64, _P32, ctypes.c_long]

SC = 1000.0                 # integer scale for NFP computation (1e-3 mm grid)
QSEG = 2                   # arc segments per quarter circle of the clearance offset (circumscribed)
DELTA = 0.003               # extra clearance per piece (absorbs 1e-3 rounding of the int grid)
R_OFF = 0.5 + DELTA
BMARGIN = 1e-4              # inside-fabric margin for the ORIGINAL piece bbox


class Timeout(Exception):
    pass


# ----------------------------------------------------------------------------- decomposition
def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _convex(p):
    n = len(p)
    return all(_cross(p[k], p[(k + 1) % n], p[(k + 2) % n]) >= -1e-9 for k in range(n))


TAU = 0.3   # max concavity depth (mm) that is filled when merging triangles into convex parts


def convex_decompose(poly: np.ndarray, tau: float = None):
    """Approximate convex decomposition (outer): constrained Delaunay triangulation, then greedy
    merging of edge-adjacent parts; a merged part is the CONVEX HULL of the member vertices, allowed
    when every member vertex lies within `tau` of the hull boundary (pockets <= tau deep).  The union
    of the parts therefore CONTAINS the polygon (conservative).  tau=0 -> exact Hertel-Mehlhorn-like."""
    tau = TAU if tau is None else tau
    g = Polygon(poly)
    if not g.is_valid:
        g = g.buffer(0)
    tri = shapely.constrained_delaunay_triangles(g)
    tris = [np.asarray(t.exterior.coords)[:-1] for t in tri.geoms]
    T = len(tris)
    edge_of = {}
    for i, t in enumerate(tris):
        for k in range(3):
            e = frozenset((tuple(t[k]), tuple(t[(k + 1) % 3])))
            edge_of.setdefault(e, []).append(i)
    adj = [set() for _ in range(T)]
    for e, l in edge_of.items():
        if len(l) == 2:
            adj[l[0]].add(l[1])
            adj[l[1]].add(l[0])
    verts = {i: np.array(tris[i]) for i in range(T)}   # member vertices
    alive = set(range(T))

    def hull_of(v):
        return shapely.convex_hull(shapely.multipoints(v))

    def depth(v):
        h = hull_of(v)
        if h.geom_type != "Polygon":
            return 0.0, h
        d = shapely.distance(shapely.points(v), h.exterior)
        return float(d.max()), h

    cache = {}

    def cost(a, b):
        k = (a, b) if a < b else (b, a)
        if k not in cache:
            v = np.unique(np.vstack([verts[a], verts[b]]), axis=0)
            cache[k] = depth(v)[0]
        return cache[k]

    while True:
        best = None
        for a in alive:
            for b in adj[a]:
                if b > a:
                    c = cost(a, b)
                    if c <= max(tau, 1e-9) and (best is None or c < best[0]):
                        best = (c, a, b)
        if best is None:
            break
        _, a, b = best
        verts[a] = np.unique(np.vstack([verts[a], verts[b]]), axis=0)
        adj[a] |= adj[b]
        adj[a].discard(a)
        adj[a].discard(b)
        for n in adj[b]:
            adj[n].discard(b)
            if n != a:
                adj[n].add(a)
        alive.discard(b)
        del verts[b]
        cache = {k: v for k, v in cache.items() if a not in k and b not in k}
    out = []
    for i in alive:
        h = hull_of(verts[i])
        c = [tuple(p) for p in np.asarray(h.exterior.coords)[:-1]]
        if _cross(c[0], c[1], c[2]) < 0:
            c = c[::-1]
        out.append(c)
    return out


# ----------------------------------------------------------------------------- context
class Shape:
    __slots__ = ("sid", "ti", "theta", "A", "aoff", "N", "noff", "bb", "obb", "width", "ifp_x", "ifp_y")


def _flat(parts):
    off = np.zeros(len(parts) + 1, dtype=np.int32)
    off[1:] = np.cumsum([len(p) for p in parts])
    return np.ascontiguousarray(np.concatenate(parts).astype(np.int64)), off


def _ccw_hull_int(pts):
    h = shapely.convex_hull(shapely.multipoints(pts.astype(np.float64)))
    c = np.asarray(h.exterior.coords)[:-1]
    if _cross(c[0], c[1], c[2]) < 0:
        c = c[::-1]
    return np.rint(c).astype(np.int64)


def _tree_to_geoms(node, out):
    for ch in node.Childs:
        shell = np.array(ch.Contour, dtype=np.float64) / SC
        holes = [np.array(h.Contour, dtype=np.float64) / SC for h in ch.Childs]
        pg = Polygon(shell, holes)
        out.append(pg)
        for h in ch.Childs:
            _tree_to_geoms(h, out)


class Ctx:
    """Per-instance caches: convex parts, shapes (type, angle), NFP cache."""

    def __init__(self, inst, angle_fn):
        self.inst = inst
        self.L, self.W = inst.L, inst.W
        self.parts = []   # per type: list of float offset convex parts (unrotated, rel. G)
        self.orig = []    # per type: original polygon rel. G
        for t in inst.pieces:
            P = t.polygon - t.centroid
            self.orig.append(P)
            parts = convex_decompose(P)
            self.parts.append([outer_offset(np.array(p), R_OFF, QSEG) for p in parts])
        self.angles = [angle_fn(self, t.index) for t in inst.pieces]
        self.shapes = []
        self.shape_of = {}
        for ti in range(len(inst.pieces)):
            for th in self.angles[ti]:
                self._make_shape(ti, th)
        self.nfp = {}
        self.t_nfp = 0.0
        self.n_nfp = 0
        self.bbx0 = np.array([s.bb[0] for s in self.shapes])
        self.bby0 = np.array([s.bb[1] for s in self.shapes])
        self.bbx1 = np.array([s.bb[2] for s in self.shapes])
        self.bby1 = np.array([s.bb[3] for s in self.shapes])

    def _make_shape(self, ti, th):
        s = Shape()
        s.sid = len(self.shapes)
        s.ti, s.theta = ti, th
        c, sn = math.cos(th), math.sin(th)
        Rm = np.array([[c, sn], [-sn, c]])  # row-vector form of Rot(th)
        parts_i, neg_i = [], []
        for p in self.parts[ti]:
            q = _ccw_hull_int(np.rint((p @ Rm) * SC))
            parts_i.append(q)
            neg_i.append(_ccw_hull_int(-q))
        s.A, s.aoff = _flat(parts_i)
        s.N, s.noff = _flat(neg_i)
        allp = np.concatenate(parts_i) / SC
        s.bb = (allp[:, 0].min(), allp[:, 1].min(), allp[:, 0].max(), allp[:, 1].max())
        o = self.orig[ti] @ Rm
        s.obb = (o[:, 0].min(), o[:, 1].min(), o[:, 0].max(), o[:, 1].max())
        s.ifp_x = (BMARGIN - s.obb[0], 3.0 * self.L - BMARGIN - s.obb[2])
        s.ifp_y = (BMARGIN - s.obb[1], self.W - BMARGIN - s.obb[3])
        s.width = s.bb[2] - s.bb[0]
        self.shapes.append(s)
        self.shape_of[(ti, th)] = s.sid
        return s

    # NFP of placed A (shape i) and moving B (shape j): forbidden positions of B's reference
    # point relative to A's reference point.
    def get_nfp(self, i, j):
        key = (i, j)
        g = self.nfp.get(key)
        if g is not None:
            return g
        sym = self.nfp.get((j, i))
        if sym is not None:
            g = affinity.scale(sym, -1.0, -1.0, origin=(0, 0))
            self.nfp[key] = g
            return g
        t0 = time.perf_counter()
        a, b = self.shapes[i], self.shapes[j]
        na, nb = len(a.aoff) - 1, len(b.noff) - 1
        cap = int((a.aoff[-1] + b.noff[-1]) * max(1, 1) + 64)
        cap = 0
        for x in range(na):
            for y in range(nb):
                cap += (a.aoff[x + 1] - a.aoff[x]) + (b.noff[y + 1] - b.noff[y])
        out = np.empty(2 * cap, dtype=np.int64)
        ooff = np.empty(na * nb + 1, dtype=np.int32)
        r = _lib.msum_batch(a.A.ctypes.data_as(_P64), a.aoff.ctypes.data_as(_P32), na,
                            b.N.ctypes.data_as(_P64), b.noff.ctypes.data_as(_P32), nb,
                            out.ctypes.data_as(_P64), ooff.ctypes.data_as(_P32), cap)
        assert r >= 0
        pts = out[:2 * r].reshape(-1, 2) / SC
        ids = np.repeat(np.arange(na * nb), np.diff(ooff))
        polys = shapely.polygons(shapely.linearrings(pts, indices=ids))
        g = shapely.union_all(polys)
        self.nfp[key] = g
        self.t_nfp += time.perf_counter() - t0
        self.n_nfp += 1
        return g


# ----------------------------------------------------------------------------- angle sets
def _rect_angle(ctx, ti):
    mrr = shapely.minimum_rotated_rectangle(Polygon(ctx.orig[ti]))
    c = np.asarray(mrr.exterior.coords)
    e = c[1:] - c[:-1]
    ln = np.hypot(e[:, 0], e[:, 1])
    k = int(np.argmax(ln))
    return math.atan2(e[k, 1], e[k, 0])


def make_angle_fn(base, align=False):
    def fn(ctx, ti):
        angs = [math.radians(a) for a in base]
        if align:
            phi = _rect_angle(ctx, ti)
            angs += [-phi, -phi + math.pi]
        out = []
        for a in angs:
            a = a % (2 * math.pi)
            if all(abs(((a - b) + math.pi) % (2 * math.pi) - math.pi) > 1e-3 for b in out):
                out.append(a)
        return out
    return fn


ANGLE_SETS = {
    "R2": make_angle_fn([0, 180]),
    "R4": make_angle_fn([0, 90, 180, 270]),
    "R8": make_angle_fn([0, 45, 90, 135, 180, 225, 270, 315]),
    "R16": make_angle_fn([22.5 * k for k in range(16)]),
    "R2A": make_angle_fn([0, 180], align=True),
    "R4A": make_angle_fn([0, 90, 180, 270], align=True),
}


# ----------------------------------------------------------------------------- packing
class State:
    __slots__ = ("px", "py", "sid", "placed", "lbs", "lbest", "xm")

    def __init__(self, px, py, sid, placed, lbs, lbest, xm):
        self.px, self.py, self.sid, self.placed, self.lbs, self.lbest, self.xm = px, py, sid, placed, lbs, lbest, xm


class Packer:
    def __init__(self, ctx: Ctx, deadline, crit="right", win0=60.0, wfac=1.0):
        self.ctx = ctx
        self.deadline = deadline
        self.crit = crit
        self.win0 = win0
        self.wfac = wfac
        self.Lcap = ctx.L
        self.abort_x = math.inf
        self.t_place = 0.0
        self.n_windows = 0

    def pack(self, order, base=None, k=0):
        """order: list of genes (type index, or (type index, forced angle index or -1)).
        Returns (placements, ok, xmax); placements = list of (type_index, shape_id, x, y) for the
        pieces placed before the first failure.  `base`/`k`: resume from the state `base`
        (a State of a previous COMPLETE pack whose first k genes equal order[:k]) - the first k
        placements depend only on order[:k] so they are reused.  self.state holds the result."""
        ctx = self.ctx
        cap = len(order)
        px = np.zeros(cap)
        py = np.zeros(cap)
        sid = np.zeros(cap, dtype=np.int64)
        if base is not None and k > 0:
            px[:k], py[:k], sid[:k] = base.px[:k], base.py[:k], base.sid[:k]
            placed = base.placed[:k]
            lbs, lbest, xm = base.lbs[:k + 1], base.lbest[:k + 1], base.xm[:k + 1]
            self.lb, self.last_best = dict(lbs[k]), dict(lbest[k])
            xmax = xm[k]
        else:
            k = 0
            placed, lbs, lbest, xm = [], [{}], [{}], [0.0]
            self.lb, self.last_best = {}, {}
            xmax = 0.0
        self.px, self.py, self.sid, self.n = px, py, sid, k
        ok = True
        for idx in range(k, cap):
            if time.perf_counter() > self.deadline:
                raise Timeout
            g = order[idx]
            ti, fa = g if isinstance(g, tuple) else (g, -1)
            res = self._place(ti, fa)
            if res is None:
                ok = False
                break
            s, x, y = res
            px[self.n], py[self.n], sid[self.n] = x, y, s
            self.n += 1
            placed.append((ti, s, x, y))
            xmax = max(xmax, x + ctx.shapes[s].obb[2])
            lbs.append(dict(self.lb))
            lbest.append(dict(self.last_best))
            xm.append(xmax)
            if xmax > self.abort_x:
                ok = False
                break
        self.state = State(px, py, sid, placed, lbs, lbest, xm)
        return placed, ok, xmax

    def _place(self, ti, fa=-1):
        ctx = self.ctx
        t0 = time.perf_counter()
        best = None  # (score, x, y, sid)
        angs = ctx.angles[ti]
        if fa >= 0:
            sids = [ctx.shape_of[(ti, angs[fa % len(angs)])]]
        else:
            sids = [ctx.shape_of[(ti, th)] for th in angs]
        lbst = self.last_best.get(ti)
        if lbst in sids:
            sids.remove(lbst)
            sids.insert(0, lbst)
        for s in sids:
            sh = ctx.shapes[s]
            limit = math.inf if best is None else best[0] - sh.obb[2]
            if self.crit == "left":
                limit = math.inf if best is None else best[0] - sh.obb[0]
            r = self._best_for_shape(sh, limit)
            if r is None:
                continue
            x, y = r
            sc = x + (sh.obb[2] if self.crit == "right" else sh.obb[0]) + 1e-4 * y
            if best is None or sc < best[0]:
                best = (sc, x, y, s)
        self.t_place += time.perf_counter() - t0
        if best is None:
            return None
        self.last_best[ti] = best[3]
        return best[3], best[1], best[2]

    def _best_for_shape(self, sh, limit_x):
        """Lowest-x (then y) feasible reference position for this shape with x < limit_x, or None."""
        ctx = self.ctx
        ax, bx = sh.ifp_x
        bx = min(bx, self.Lcap - BMARGIN - sh.obb[2])
        ay, by = sh.ifp_y
        if bx < ax or by < ay:
            return None
        x0 = max(ax, self.lb.get(sh.sid, ax))
        n = self.n
        if n:
            P = self.sid[:n]
            nx0 = self.px[:n] + ctx.bbx0[P] - sh.bb[2] - 1e-3
            nx1 = self.px[:n] + ctx.bbx1[P] - sh.bb[0] + 1e-3
            ny0 = self.py[:n] + ctx.bby0[P] - sh.bb[3] - 1e-3
            ny1 = self.py[:n] + ctx.bby1[P] - sh.bb[1] + 1e-3
        win = max(self.win0, self.wfac * sh.width)
        eff_bx = min(bx, limit_x)
        while x0 <= eff_bx:
            if time.perf_counter() > self.deadline:
                raise Timeout
            x1 = min(bx, x0 + win)
            last = x1 >= bx - 1e-9
            self.n_windows += 1
            box = shapely.box(x0, ay, x1, by)
            if n:
                m = (nx0 < x1) & (nx1 > x0) & (ny1 > ay) & (ny0 < by)
                idx = np.nonzero(m)[0]
            else:
                idx = []
            if len(idx):
                geoms = []
                for j in idx:
                    g = ctx.get_nfp(int(self.sid[j]), sh.sid)
                    geoms.append(affinity.translate(g, self.px[j], self.py[j]))
                reg = shapely.difference(box, shapely.union_all(geoms)) if geoms else box
            else:
                reg = box
            if not reg.is_empty:
                c = shapely.get_coordinates(reg)
                if not last:
                    c = c[c[:, 0] < x1 - 1e-7]
                c = c[c[:, 0] < limit_x]
                if len(c):
                    k = int(np.argmin(c[:, 0] + 1e-4 * c[:, 1]))
                    # reject degenerate artefacts: re-find exact min x then min y
                    xm = c[:, 0].min()
                    cc = c[c[:, 0] <= xm + 1e-6]
                    y = cc[:, 1].min()
                    return float(xm), float(y)
            if x1 >= bx - 1e-9:
                break
            self.lb[sh.sid] = max(self.lb.get(sh.sid, ax), x1)
            x0 = x1
            win = min(win * 1.5, 1500.0)
        return None


# ----------------------------------------------------------------------------- orders
def order_kit(inst, n, rng=None):
    types = sorted(inst.pieces, key=lambda t: -t.area)
    o = []
    for _ in range(n):
        for t in types:
            o += [t.index] * t.quantity
    return o


def order_area(inst, n, rng=None):
    types = sorted(inst.pieces, key=lambda t: -t.area)
    o = []
    for t in types:
        o += [t.index] * (t.quantity * n)
    return o


def order_inter(inst, n, rng=None):
    types = sorted(inst.pieces, key=lambda t: -t.area)
    rem = {t.index: t.quantity * n for t in types}
    o = []
    while any(rem.values()):
        for t in types:
            if rem[t.index]:
                o.append(t.index)
                rem[t.index] -= 1
    return o


ORDERS = {"kit": order_kit, "area": order_area, "inter": order_inter}


def build_solution(inst, ctx, placed, n):
    sol = Solution()
    cnt = {}
    q = {t.index: t.quantity for t in inst.pieces}
    for ti, s, x, y in placed:
        c = cnt.get(ti, 0)
        cnt[ti] = c + 1
        sid = c // q[ti]
        if sid < n:
            sol.add(sid, ti, ctx.shapes[s].theta, x, y)
    return sol.complete_sets(inst)


def verify(inst, sol, tol=1.0):
    """Internal check (shapely) - returns number of violating pairs / out-of-bounds."""
    from nesting.solution import materialise
    polys = [Polygon(materialise(inst, p)) for p in sol.placements]
    bad = 0
    for p in polys:
        x0, y0, x1, y1 = p.bounds
        if x0 < -1e-6 or y0 < -1e-6 or x1 > inst.L + 1e-6 or y1 > inst.W + 1e-6:
            bad += 1
    tree = shapely.STRtree(polys)
    pairs = tree.query(polys, predicate="dwithin", distance=tol - 1e-6)
    bad += int(sum(1 for a, b in pairs.T if a < b))
    return bad


# ----------------------------------------------------------------------------- solver
def make_solver(angles="R4", order="kit", ls=False, crit="right", n_extra=True, verbose=False,
                stats=None, safety=3.0, win0=60.0, wfac=1.0):
    def solve(inst, time_limit_s, seed):
        t_start = time.perf_counter()
        deadline = t_start + time_limit_s - safety
        rng = random.Random(seed)
        ctx = Ctx(inst, ANGLE_SETS[angles])
        pk = Packer(ctx, deadline, crit=crit, win0=win0, wfac=wfac)
        kit = inst.pieces_per_set
        best_sol, best_n = Solution(), 0
        log = []
        n_ev = n_acc = 0

        def record(placed, ok, n_target, tag):
            nonlocal best_sol, best_n
            q = {t.index: t.quantity for t in inst.pieces}
            cnt = {}
            for ti, s, x, y in placed:
                cnt[ti] = cnt.get(ti, 0) + 1
            nfull = min(cnt.get(ti, 0) // q[ti] for ti in q)
            nfull = min(nfull, n_target)
            if nfull > best_n:
                sol = build_solution(inst, ctx, placed, nfull)
                if sol.n_sets == nfull:
                    best_sol, best_n = sol, nfull
            log.append((tag, n_target, len(placed), ok, round(time.perf_counter() - t_start, 1)))
            return nfull

        try:
            # phase A: kit-by-kit prefix pass (always)
            nt = inst.UB_area + 1
            placed, ok, xm = pk.pack(order_kit(inst, nt))
            record(placed, ok, nt, "kit")
            if order != "kit":
                fn = ORDERS[order]
                n = best_n + 1
                while n <= inst.UB_area:
                    placed, ok, xm = pk.pack(fn(inst, n))
                    record(placed, ok, n, order)
                    if not ok:
                        break
                    n += 1
            if ls:
                # local search on the piece order (+ optional forced rotation per piece) with a
                # CONTINUOUS objective: strip length needed.  Packs on a virtual fabric of length
                # 1.6 L; target n succeeds when xmax <= L.  Prefix reuse: a move at position k
                # re-packs only from k.  Uses all the remaining time budget.
                pk.Lcap = 1.6 * inst.L
                nang = {t.index: len(ctx.angles[t.index]) for t in inst.pieces}
                kit_extra = []
                for t in sorted(inst.pieces, key=lambda t: -t.area):
                    kit_extra += [(t.index, -1)] * t.quantity
                target = best_n + 1
                cur = None
                while target <= inst.UB_area:
                    pk.abort_x = math.inf
                    if cur is None:
                        scored = []
                        for o in (order_kit(inst, target), order_area(inst, target), order_inter(inst, target)):
                            o = [(g, -1) for g in o]
                            placed, ok, xm = pk.pack(o)
                            scored.append((xm, o, pk.state, placed))
                            log.append(("ls0", target, round(float(xm), 1), round(time.perf_counter() - t_start, 1)))
                        cur_f, cur, cur_state, placed = min(scored, key=lambda z: z[0])
                    cur_gen = 0
                    while cur_f > inst.L:
                        if time.perf_counter() > deadline:
                            raise Timeout
                        cand = list(cur)
                        N = len(cand)
                        kmin = N
                        for _ in range(rng.choice((1, 1, 2, 3))):
                            i = rng.randrange(N)
                            r = rng.random()
                            if r < 0.2:
                                cand[i] = (cand[i][0], rng.randrange(-1, nang[cand[i][0]]))
                                kmin = min(kmin, i)
                                continue
                            w = rng.choice((6, 30, 120, N))
                            j = min(N - 1, max(0, i + rng.randint(-w, w)))
                            if cand[i][0] == cand[j][0]:
                                continue
                            if r < 0.6:
                                cand[i], cand[j] = cand[j], cand[i]
                            else:
                                v = cand.pop(i)
                                cand.insert(j, v)
                            kmin = min(kmin, i, j)
                        if kmin == N:
                            continue
                        pk.abort_x = cur_f
                        placed_c, ok, xm = pk.pack(cand, base=cur_state, k=kmin)
                        n_ev += 1
                        if ok and xm <= cur_f:
                            n_acc += 1
                            if xm < cur_f - 1e-6:
                                log.append(("ls", target, round(float(xm), 1), round(time.perf_counter() - t_start, 1)))
                            cur, cur_f, cur_state, placed = cand, xm, pk.state, placed_c
                    sol = build_solution(inst, ctx, placed, target)
                    if sol.n_sets == target:
                        best_sol, best_n = sol, target
                    log.append(("ls_success", target, round(time.perf_counter() - t_start, 1), n_ev, n_acc))
                    target += 1
                    if target > inst.UB_area:
                        break
                    old = len(cur)
                    cur = cur + kit_extra
                    pk.abort_x = math.inf
                    placed, ok, xm = pk.pack(cur, base=cur_state, k=old)
                    cur_f, cur_state = xm, pk.state
        except Timeout:
            pass
        log.append(("ls_evals", n_ev, "accepted", n_acc))
        if stats is not None:
            stats.update(dict(t_nfp=ctx.t_nfp, n_nfp=ctx.n_nfp, t_place=pk.t_place, n_windows=pk.n_windows,
                              total=time.perf_counter() - t_start, log=log))
        if verbose:
            print(inst.name, "n=", best_n, "UB=", inst.UB_area, "t=%.1f" % (time.perf_counter() - t_start),
                  "nfp %d %.1fs" % (ctx.n_nfp, ctx.t_nfp), "place %.1fs" % pk.t_place, log)
        # safety check
        if best_n:
            bad = verify(inst, best_sol)
            if bad:
                if verbose:
                    print("INTERNAL VERIFY FAILED", bad)
                best_sol = Solution()
        return best_sol

    return solve


solve = make_solver("R4", "area", ls=True)

# named configs for bench (module:function)
_CFGS = {
    "c_R2_kit": dict(angles="R2", order="kit"),
    "c_R4_kit": dict(angles="R4", order="kit"),
    "c_R8_kit": dict(angles="R8", order="kit"),
    "c_R16_kit": dict(angles="R16", order="kit"),
    "c_R2_area": dict(angles="R2", order="area"),
    "c_R4_area": dict(angles="R4", order="area"),
    "c_R8_area": dict(angles="R8", order="area"),
    "c_R4_inter": dict(angles="R4", order="inter"),
    "c_R2A_area": dict(angles="R2A", order="area"),
    "c_R4A_area": dict(angles="R4A", order="area"),
    "c_R16_area": dict(angles="R16", order="area"),
    "c_R4_kit_left": dict(angles="R4", order="kit", crit="left"),
    "c_R4_area_left": dict(angles="R4", order="area", crit="left"),
    "c_R4_area_ls": dict(angles="R4", order="area", ls=True),
    "c_R2_area_ls": dict(angles="R2", order="area", ls=True),
    "c_R4A_area_ls": dict(angles="R4A", order="area", ls=True),
    "c_R8_area_ls": dict(angles="R8", order="area", ls=True),
}
for _k, _v in _CFGS.items():
    globals()[_k] = make_solver(**_v)
