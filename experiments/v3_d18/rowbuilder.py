"""D18: active row-building constructive layout (factory-style rows) for large pieces.

Frame: x in [0, X] (strip length), y in [0, 1500]. Piece pose = (type, theta_deg about the centroid, cx, cy) = kas items.
Geometry: obstacles are placed pieces buffered by RB (=1.05 mm, 3 segments per quarter => true distance >= 1.004).
A candidate is dropped (-y) / slid left (-x) with exact vertex-edge ray casting (numpy) until stable (bottom-left).
Rows are built one after the other (row r drops onto the top profile of rows < r); a row ends when the next piece would
end beyond the target length X_t; X_t is searched (smallest value for which all pieces are placed).
Score of a candidate = area of the pockets left of it and below it (gap to the nearest obstacle, wall/floor included).
"""
import math, json, sys, os
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity

H = 1500.0
RB = 1.05
GX = 5.0   # profile grid step (mm)
NY = int(H / GX) + 1
YS = np.arange(NY) * GX
GAPCAP = 500.0


def rotm(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s], [s, c]])


class TypeInfo:
    def __init__(self, idx, verts):
        g = Polygon(verts)
        c = g.centroid
        self.idx = idx
        self.area = g.area
        self.Vc = np.array(g.exterior.coords[:-1]) - np.array([c.x, c.y])
        if Polygon(self.Vc).exterior.is_ccw is False:
            self.Vc = self.Vc[::-1]
        mr = g.minimum_rotated_rectangle.exterior.coords
        e = [(np.array(mr[i + 1]) - np.array(mr[i])) for i in range(2)]
        long = e[0] if np.linalg.norm(e[0]) >= np.linalg.norm(e[1]) else e[1]
        self.alpha = math.degrees(math.atan2(long[1], long[0]))   # long-axis angle in native coords
        self.long = max(np.linalg.norm(e[0]), np.linalg.norm(e[1]))
        self.short = min(np.linalg.norm(e[0]), np.linalg.norm(e[1]))
        self._cache = {}

    def pose(self, theta):
        """(pts, ring) at theta deg, centroid at origin."""
        k = round(theta % 360, 4)
        if k not in self._cache:
            pts = self.Vc @ rotm(theta).T
            ring = np.array(Polygon(pts).buffer(RB, quad_segs=3).exterior.coords[:-1])
            self._cache[k] = (pts, ring)
        return self._cache[k]


def prof(pts, grid, axis):
    """for gridlines (axis 'y': horizontal lines y=g -> returns min,max x ; axis 'x': vertical lines -> min,max y).
    grid is a sorted array restricted by caller. NaN where the line misses the polygon."""
    a = pts; b = np.roll(pts, -1, axis=0)
    if axis == 'y':
        c1, c2, o1, o2 = a[:, 1], b[:, 1], a[:, 0], b[:, 0]
    else:
        c1, c2, o1, o2 = a[:, 0], b[:, 0], a[:, 1], b[:, 1]
    g = grid[:, None]
    cross = ((c1 - g) * (c2 - g) <= 0) & (c1 != c2)
    with np.errstate(divide='ignore', invalid='ignore'):
        v = o1 + (g - c1) * (o2 - o1) / (c2 - c1)
    v = np.where(cross, v, np.nan)
    with np.errstate(all='ignore'):
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            return np.nanmin(v, axis=1), np.nanmax(v, axis=1)


def cast(P, segA, segE, obsP, d):
    """max translation t>=0 of polygon points P (closed ring, edges P->roll) along unit d before touching the obstacle
    segments (segA + s*segE) / vertices obsP.  inf if free."""
    best = np.inf
    dx, dy = d
    if len(segA):
        den = dx * segE[:, 1] - dy * segE[:, 0]
        ok = np.abs(den) > 1e-12
        if ok.any():
            a = segA[ok]; e = segE[ok]; den = den[ok]
            wx = a[None, :, 0] - P[:, None, 0]; wy = a[None, :, 1] - P[:, None, 1]
            t = (wx * e[None, :, 1] - wy * e[None, :, 0]) / den[None, :]
            s = (wx * dy - wy * dx) / den[None, :]
            m = (s >= -1e-9) & (s <= 1 + 1e-9) & (t >= -1e-7)
            if m.any():
                best = min(best, float(t[m].min()))
    # obstacle vertices cast along -d onto mover edges
    if len(obsP):
        Pa = P; Pe = np.roll(P, -1, axis=0) - P
        den = (-dx) * Pe[:, 1] - (-dy) * Pe[:, 0]
        ok = np.abs(den) > 1e-12
        if ok.any():
            a = Pa[ok]; e = Pe[ok]; den = den[ok]
            wx = a[None, :, 0] - obsP[:, None, 0]; wy = a[None, :, 1] - obsP[:, None, 1]
            t = (wx * e[None, :, 1] - wy * e[None, :, 0]) / den[None, :]
            s = (wx * (-dy) - wy * (-dx)) / den[None, :]
            m = (s >= -1e-9) & (s <= 1 + 1e-9) & (t >= -1e-7)
            if m.any():
                best = min(best, float(t[m].min()))
    return best


class Placed:
    __slots__ = ('lying', 't', 'theta', 'cx', 'cy', 'pts', 'ring', 'bb', 'rb', 'i0', 'i1', 'R', 'T', 'x0g', 'x1g', 'row')

    def __init__(self, ti, theta, cx, cy, row, lying=False):
        self.lying = lying
        pts, ring = ti.pose(theta)
        self.t = ti.idx; self.theta = theta; self.cx = cx; self.cy = cy; self.row = row
        self.pts = pts + (cx, cy); self.ring = ring + (cx, cy)
        self.bb = (self.pts[:, 0].min(), self.pts[:, 1].min(), self.pts[:, 0].max(), self.pts[:, 1].max())
        self.rb = (self.ring[:, 0].min(), self.ring[:, 1].min(), self.ring[:, 0].max(), self.ring[:, 1].max())
        # right profile on the y grid, top profile on the x grid
        self.i0 = int(math.ceil(self.bb[1] / GX)); self.i1 = int(math.floor(self.bb[3] / GX))
        self.R = np.full(NY, np.nan)
        if self.i1 >= self.i0:
            _, mx = prof(self.pts, YS[self.i0:self.i1 + 1], 'y')
            self.R[self.i0:self.i1 + 1] = mx
        self.x0g = int(math.ceil(self.bb[0] / GX)); self.x1g = int(math.floor(self.bb[2] / GX))
        self.T = (self.x0g, None)
        if self.x1g >= self.x0g:
            _, mx = prof(self.pts, np.arange(self.x0g, self.x1g + 1) * GX, 'x')
            self.T = (self.x0g, mx)


class State:
    def __init__(self, counts):
        self.placed = []
        self.counts = dict(counts)
        self.row = 0
        self.front = 0.0
        self.waste = 0.0
        self.rows_done = 0
        self.nrow_pieces = 0

    def clone(self):
        s = State.__new__(State)
        s.placed = list(self.placed); s.counts = dict(self.counts); s.row = self.row; s.front = self.front
        s.waste = self.waste; s.rows_done = self.rows_done; s.nrow_pieces = self.nrow_pieces
        return s


def obstacles_for(placed, xlo, xhi, ylo, yhi):
    segA, segE, ob = [], [], []
    for p in placed:
        r = p.rb
        if r[2] < xlo or r[0] > xhi or r[3] < ylo or r[1] > yhi: continue
        ring = p.ring
        e = np.roll(ring, -1, axis=0) - ring
        segA.append(ring); segE.append(e); ob.append(ring)
    if not segA: return np.zeros((0, 2)), np.zeros((0, 2)), np.zeros((0, 2))
    return np.vstack(segA), np.vstack(segE), np.vstack(ob)


def settle(pts, placed, xmax_lim=None, iters=14, left_first=False, left_only=False):
    """bottom-left settle of mover points (already at start position, clear of obstacles)."""
    pts = pts.copy()
    for _ in range(iters):
        moved = 0.0
        for d in (((-1.0, 0.0),) if left_only else ((-1.0, 0.0), (0.0, -1.0)) if left_first else ((0.0, -1.0), (-1.0, 0.0))):
            mn = pts.min(axis=0); mx = pts.max(axis=0)
            if d[1] < 0:
                A, E, O = obstacles_for(placed, mn[0] - 2, mx[0] + 2, -1, mx[1] + 2)
                lim = mn[1]
            else:
                A, E, O = obstacles_for(placed, -1, mx[0] + 2, mn[1] - 2, mx[1] + 2)
                lim = mn[0]
            t = min(cast(pts, A, E, O, d), lim)
            if t > 1e-6:
                pts = pts + np.array(d) * (t - 1e-4)
                moved += t
        if moved < 0.05: break
    return pts


def pocket_waste(pts, placed, lam=1.0, gmin=0.0):
    """pocket area left of and below the piece (gap to nearest obstacle, wall and floor included)."""
    i0 = int(math.ceil(pts[:, 1].min() / GX)); i1 = int(math.floor(pts[:, 1].max() / GX))
    w = 0.0
    def f(g):
        if gmin <= 0: return g
        return np.where(g < gmin, g, gmin + lam * (g - gmin))
    if i1 >= i0:
        yl = YS[i0:i1 + 1]
        mn, _ = prof(pts, yl, 'y')
        good = ~np.isnan(mn)
        base = np.zeros(len(yl))
        if placed:
            Rm = np.array([p.R[i0:i1 + 1] for p in placed])
            with np.errstate(invalid='ignore'):
                Rm = np.where(Rm <= mn[None, :] + 1.5, Rm, np.nan)
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')
                nb = np.nanmax(Rm, axis=0) if Rm.shape[0] else base
            base = np.where(np.isnan(nb), 0.0, np.maximum(nb, 0.0))
        gap = np.clip(mn - base, 0, GAPCAP)[good]
        w += float(f(gap).sum() * GX)
    j0 = int(math.ceil(pts[:, 0].min() / GX)); j1 = int(math.floor(pts[:, 0].max() / GX))
    if j1 >= j0:
        xl = np.arange(j0, j1 + 1) * GX
        mn, _ = prof(pts, xl, 'x')
        good = ~np.isnan(mn)
        base = np.zeros(len(xl))
        for p in placed:
            a, T = p.T
            if T is None: continue
            lo = max(a, j0); hi = min(a + len(T) - 1, j1)
            if hi < lo: continue
            seg = T[lo - a:hi - a + 1]
            cur = mn[lo - j0:hi - j0 + 1]
            seg = np.where(seg <= cur + 1.5, seg, 0.0)
            base[lo - j0:hi - j0 + 1] = np.maximum(base[lo - j0:hi - j0 + 1], seg)
        gap = np.clip(mn - base, 0, GAPCAP)[good]
        w += float(f(gap).sum() * GX)
    return w


class Builder:
    def __init__(self, types, counts, thetas, xt, beam=1, topk=6, lam=1.0, gmin=0.0, ceil_w=0.0, area_bias=0.0, axis='row'):
        self.axis = axis; self.lifts = [0]; self.roof = False; self.roof_slack = 40.0
        self.types = types           # dict idx -> TypeInfo
        self.counts0 = counts        # dict idx -> n copies
        self.thetas = thetas         # dict idx -> list of theta (deg)
        self.xt = xt
        self.beam = beam; self.topk = topk
        self.lam = lam; self.gmin = gmin; self.ceil_w = ceil_w; self.area_bias = area_bias
        self.evals = 0

    def candidates(self, st, relax=False):
        out = []
        ext = max([p.bb[2] for p in st.placed if not p.lying], default=0.0)
        for t, n in st.counts.items():
            if n <= 0: continue
            ti = self.types[t]
            for th, flag in self.thetas[t]:
                pts0, _ = ti.pose(th)
                w = pts0[:, 0].max() - pts0[:, 0].min()
                if self.axis == 'row':
                    # start: right of the row frontier, above everything under it
                    x0 = st.front + 0.0
                    above = 0.0
                    for p in st.placed:
                        if p.bb[2] >= x0 - 3 and p.bb[0] <= x0 + w + 3: above = max(above, p.bb[3])
                    y0 = above + 3.0
                    pts = pts0 - pts0.min(axis=0) + np.array([x0, y0])
                    pts = settle(pts, st.placed)
                else:
                    # column mode: start at the top of the current column, right of everything; slide left first
                    x0 = max([p.bb[2] for p in st.placed], default=0.0) + 3.0
                    y0 = st.front + 0.0
                    pts = pts0 - pts0.min(axis=0) + np.array([x0, y0])
                    pts = settle(pts, st.placed, left_first=True)
                for lift in self.lifts:
                    if lift > 0:
                        # raise the settled piece, restart from the far right and slide left only (free y offset)
                        xf = max([p.bb[2] for p in st.placed], default=0.0) + 3.0
                        q = pts + np.array([xf - pts[:, 0].min(), lift])
                        q = settle(q, st.placed, iters=1, left_only=True)
                    else:
                        q = pts
                    self.evals += 1
                    mx = q.max(axis=0)
                    if mx[1] > H + 1e-6 or mx[0] > self.xt: continue
                    if flag == 'L' and self.roof and not relax and mx[0] > ext + self.roof_slack: continue
                    wst = pocket_waste(q, st.placed, self.lam, self.gmin)
                    cxy = (q - pts0).mean(axis=0)
                    sc = wst - self.area_bias * ti.area
                    out.append((sc, wst, t, th, float(cxy[0]), float(cxy[1]), flag))
        out.sort(key=lambda r: r[0])
        return out

    def run(self):
        st0 = State(self.counts0)
        beam = [st0]
        total = sum(self.counts0.values())
        for step in range(total):
            children = []
            for st in beam:
                st = st.clone()
                cands = []
                guard = 0
                while True:
                    cands = self.candidates(st)
                    if cands or guard > 40: break
                    if self.roof and st.nrow_pieces == 0:
                        cands = self.candidates(st, relax=True)
                        if cands: break
                    # row ends: start the next row
                    if st.nrow_pieces == 0:
                        guard += 100; break   # nothing fits even in an empty row -> infeasible
                    st.row += 1; st.front = 0.0; st.nrow_pieces = 0; guard += 1
                if not cands: continue
                for sc, wst, t, th, cx, cy, flag in cands[:self.topk]:
                    c = st.clone()
                    ti = self.types[t]
                    pl = Placed(ti, th, cx, cy, c.row, flag == 'L')
                    c.placed.append(pl)
                    c.counts[t] -= 1
                    c.front = max(c.front, pl.bb[2] if self.axis == 'row' else pl.bb[3])
                    c.nrow_pieces += 1
                    c.waste += wst
                    children.append(c)
            if not children:
                self.partial = beam[0]
                return None
            children.sort(key=lambda s: s.waste)
            beam = []
            seen = set()
            for c in children:
                key = tuple(sorted((p.t, round(p.theta, 1), round(p.cx), round(p.cy)) for p in c.placed))
                if key in seen: continue
                seen.add(key); beam.append(c)
                if len(beam) >= self.beam: break
        best = min(beam, key=lambda s: max(p.bb[2] for p in s.placed))
        return best


def result_items(st):
    return [[p.t, p.theta % 360, float(p.cx), float(p.cy)] for p in st.placed]


def layout_width(st):
    return max(p.bb[2] for p in st.placed) - min(p.bb[0] for p in st.placed)


def verify(types_poly, items, tol=1.0):
    """exact check with shapely: min pairwise distance, bounds. items = [type, theta, cx, cy]."""
    from shapely.strtree import STRtree
    polys = []
    for t, th, cx, cy in items:
        polys.append(affinity.translate(affinity.rotate(types_poly[t], th, origin=(0, 0)), cx, cy))
    tree = STRtree(polys)
    md = 1e9
    for i, p in enumerate(polys):
        for j in tree.query(p.buffer(5)):
            if j > i: md = min(md, p.distance(polys[j]))
    b = [p.bounds for p in polys]
    return md, min(x[0] for x in b), min(x[1] for x in b), max(x[2] for x in b), max(x[3] for x in b)
