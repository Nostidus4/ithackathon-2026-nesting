"""Stage 2: insert the small types into the free space of a large-piece layout (greedy exact insertion), spill right."""
import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import shapely
from shapely.geometry import Polygon, box, Point
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely import affinity
import common as C, rowbuilder as RB

H = 1500.0
RBUF = 1.05


def pose_poly(tpc, t, a):
    return affinity.rotate(tpc[t], a, origin=(0, 0))


def ring_poly(poly):
    return poly.buffer(RBUF, quad_segs=3)


class Inserter:
    def __init__(self, inst, tpc, large_items, N, angles=24, grid=14.0, ncand=24, seed=0):
        self.inst = inst; self.tpc = tpc; self.N = N
        self.angles = [i * 360.0 / angles for i in range(angles)]
        self.grid = grid; self.ncand = ncand
        self.rng = np.random.default_rng(seed)
        self.items = [list(it) for it in large_items]   # [type, theta, cx, cy]
        self.polys = [affinity.translate(pose_poly(tpc, t, th), cx, cy) for t, th, cx, cy in self.items]
        self.rings = [ring_poly(p) for p in self.polys]
        self.X = max(p.bounds[2] for p in self.polys)
        self.ringU = unary_union(self.rings)
        self.rebuild()
        self.stats = dict(in_hole=0, spill=0)

    def rebuild(self):
        self.F = box(0, 0, self.X, H).difference(self.ringU)

    def add(self, t, th, cx, cy):
        p = affinity.translate(pose_poly(self.tpc, t, th), cx, cy)
        r = ring_poly(p)
        self.items.append([t, th, cx, cy]); self.polys.append(p); self.rings.append(r)
        self.ringU = self.ringU.union(r)
        self.F = self.F.difference(r)
        self.X = max(self.X, p.bounds[2])

    def placed_obj(self):
        """RB.Placed-like objects for ray-casting (rings and profiles)."""
        return None

    def try_hole(self, t):
        """feasible (angle, cx, cy) with the piece inside the free space F."""
        out = []
        comps = [c for c in (self.F.geoms if hasattr(self.F, 'geoms') else [self.F]) if c.area > 0.5 * self.inst_area[t]]
        for c in comps:
            Pc = prep(c)
            minx, miny, maxx, maxy = c.bounds
            xs = np.arange(minx + 3, maxx, self.grid); ys = np.arange(miny + 3, maxy, self.grid)
            if len(xs) == 0 or len(ys) == 0: continue
            XX, YY = np.meshgrid(xs, ys)
            inside = shapely.contains_xy(c, XX.ravel(), YY.ravel())
            pts = np.column_stack([XX.ravel()[inside], YY.ravel()[inside]])
            if len(pts) == 0: continue
            for a in self.angles:
                base = pose_poly(self.tpc, t, a)
                bb = base.bounds
                # quick bbox filter vs component
                for (x, y) in pts:
                    if x + bb[0] < minx - 1e-6 or x + bb[2] > maxx + 1e-6 or y + bb[1] < miny - 1e-6 or y + bb[3] > maxy + 1e-6: continue
                    if Pc.contains(affinity.translate(base, x, y)):
                        out.append((a, float(x), float(y)))
        return out

    def settle_piece(self, t, a, cx, cy):
        """left/down ray-cast settle against all current rings; returns new (cx, cy)."""
        base = pose_poly(self.tpc, t, a)
        pts = np.array(base.exterior.coords[:-1]) + (cx, cy)
        if not Polygon(pts).exterior.is_ccw: pts = pts[::-1]
        class P: pass
        obs = []
        for r, p in zip(self.rings, self.polys):
            o = P(); o.rb = r.bounds; o.ring = np.array(r.exterior.coords[:-1]); obs.append(o)
        q = RB.settle(pts, obs, iters=6)
        d = (q - pts).mean(axis=0)
        return cx + float(d[0]), cy + float(d[1])

    def waste_of(self, t, a, cx, cy):
        base = pose_poly(self.tpc, t, a)
        pts = np.array(base.exterior.coords[:-1]) + (cx, cy)
        if not Polygon(pts).exterior.is_ccw: pts = pts[::-1]
        class P: pass
        obs = []
        for p in self.polys:
            o = P(); pp = np.array(p.exterior.coords[:-1]); o.R = np.full(RB.NY, np.nan)
            i0 = int(math.ceil(p.bounds[1] / RB.GX)); i1 = int(math.floor(p.bounds[3] / RB.GX))
            if i1 >= i0:
                _, mx = RB.prof(pp, RB.YS[i0:i1 + 1], 'y'); o.R[i0:i1 + 1] = mx
            x0 = int(math.ceil(p.bounds[0] / RB.GX)); x1 = int(math.floor(p.bounds[2] / RB.GX))
            o.T = (x0, None)
            if x1 >= x0:
                _, mx = RB.prof(pp, np.arange(x0, x1 + 1) * RB.GX, 'x'); o.T = (x0, mx)
            obs.append(o)
        return RB.pocket_waste(pts, obs)

    def place_one(self, t):
        ptsc = self.try_hole(t)
        if ptsc:
            self.rng.shuffle(ptsc)
            # prefer leftmost candidates: sort by x of seed then take ncand diverse
            ptsc.sort(key=lambda r: r[1])
            sel = ptsc[:self.ncand // 2] + [ptsc[i] for i in self.rng.choice(len(ptsc), size=min(self.ncand // 2, len(ptsc)), replace=False)]
            best = None
            for a, x, y in sel:
                cx, cy = self.settle_piece(t, a, x, y)
                # validate exactly after settling
                p = affinity.translate(pose_poly(self.tpc, t, a), cx, cy)
                if p.bounds[0] < -1e-6 or p.bounds[1] < -1e-6 or p.bounds[3] > H + 1e-6 or p.bounds[2] > self.X + 1e-6: continue
                if any(p.distance(self.polys[j]) < 1.0 for j in self.near(p)): continue
                w = self.waste_of(t, a, cx, cy)
                if best is None or w < best[0]: best = (w, a, cx, cy)
            if best:
                self.add(t, best[1], best[2], best[3]); self.stats['in_hole'] += 1; return True
        # spill: right end, BL from far right
        best = None
        xf = self.X + 3.0
        for a in self.angles:
            base = pose_poly(self.tpc, t, a)
            bb = base.bounds
            for y0 in (0.0, H - (bb[3] - bb[1])):
                cx = xf - bb[0]; cy = y0 - bb[1]
                cx, cy = self.settle_piece(t, a, cx, cy)
                p = affinity.translate(base, cx, cy)
                if p.bounds[0] < -1e-6 or p.bounds[1] < -1e-6 or p.bounds[3] > H + 1e-6: continue
                if any(p.distance(self.polys[j]) < 1.0 for j in self.near(p)): continue
                sc = p.bounds[2] + 0.01 * p.bounds[1]
                if best is None or sc < best[0]: best = (sc, a, cx, cy)
        if best is None: return False
        Xold = self.X
        self.add(t, best[1], best[2], best[3])
        if self.X > Xold: self.rebuild_F_extend(Xold)
        self.stats['spill'] += 1
        return True

    def rebuild_F_extend(self, Xold):
        self.F = box(0, 0, self.X, H).difference(self.ringU)

    def near(self, p):
        b = p.bounds
        return [j for j, q in enumerate(self.polys) if q.bounds[0] <= b[2] + 3 and q.bounds[2] >= b[0] - 3 and q.bounds[1] <= b[3] + 3 and q.bounds[3] >= b[1] - 3]

    def run(self, small_types, counts):
        self.inst_area = {t: self.tpc[t].area for t in self.tpc}
        order = []
        for t in small_types:
            order += [t] * counts[t]
        order.sort(key=lambda t: -self.tpc[t].area)
        fails = 0
        for t in order:
            if not self.place_one(t): fails += 1
        return fails

    def width(self):
        return max(p.bounds[2] for p in self.polys) - min(p.bounds[0] for p in self.polys)


def run_stage2(s, N, large_items, seed=0, **kw):
    inst = C.load(s)
    from portfolio import centred_polys
    tpc = centred_polys(inst)
    lt, A = C.large_types(inst)
    small = [i for i in range(len(inst['pieces'])) if i not in lt]
    counts = {i: N * inst['pieces'][i]['quantity'] for i in small}
    ins = Inserter(inst, tpc, large_items, N, seed=seed, **kw)
    t0 = time.time()
    fails = ins.run(small, counts)
    dt = time.time() - t0
    items = [[t, th % 360, cx, cy] for t, th, cx, cy in ins.items]
    return dict(width=ins.width(), items=items, fails=fails, time=dt, stats=ins.stats, A=A, X_large=ins.stats and None), inst, tpc


def compact(tpc, items, rounds=4):
    """translation-only compaction: repeatedly settle (down, left) every piece in order of x against all the others;
    every move is re-checked exactly (shapely distance >= 1.0) and shrunk or rejected if it fails."""
    class P: pass
    items = [list(it) for it in items]
    ptsl = []; rings = []; polys = []
    for t, th, cx, cy in items:
        p = affinity.translate(pose_poly(tpc, t, th), cx, cy)
        polys.append(p)
        ptsl.append(np.array(p.exterior.coords[:-1]))
        o = P(); r = ring_poly(p); o.ring = np.array(r.exterior.coords[:-1]); o.rb = r.bounds; rings.append(o)
    for _ in range(rounds):
        moved = 0.0
        order = sorted(range(len(items)), key=lambda i: ptsl[i][:, 0].min())
        for i in order:
            pts = ptsl[i]
            if not Polygon(pts).exterior.is_ccw: pts = pts[::-1]
            others = [rings[j] for j in range(len(items)) if j != i]
            q = RB.settle(pts, others, iters=4)
            d = (q - pts).mean(axis=0)
            for f in (1.0, 0.5, 0.25, 0.0):
                dd = d * f
                if abs(dd[0]) + abs(dd[1]) < 1e-3: dd = None; break
                p2 = affinity.translate(polys[i], dd[0], dd[1])
                b = p2.bounds
                if b[0] < -1e-6 or b[1] < -1e-6 or b[3] > H + 1e-6: continue
                if all(p2.distance(polys[j]) >= 1.0 for j in range(len(items)) if j != i and polys[j].bounds[0] <= b[2] + 2 and polys[j].bounds[2] >= b[0] - 2
                       and polys[j].bounds[1] <= b[3] + 2 and polys[j].bounds[3] >= b[1] - 2):
                    break
            else:
                dd = None
            if dd is not None:
                moved += abs(dd[0]) + abs(dd[1])
                items[i][2] += float(dd[0]); items[i][3] += float(dd[1])
                ptsl[i] = ptsl[i] + dd; polys[i] = p2
                o = rings[i]; o.ring = o.ring + dd; o.rb = (o.rb[0] + dd[0], o.rb[1] + dd[1], o.rb[2] + dd[0], o.rb[3] + dd[1])
        if moved < 1.0: break
    return items


def plot_items(inst, tpc, items, fn, title='', large=()):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MP
    ps = [affinity.translate(affinity.rotate(tpc[t], th, origin=(0, 0)), cx, cy) for t, th, cx, cy in items]
    W = max(p.bounds[2] for p in ps)
    fig, ax = plt.subplots(figsize=(18, 18 * 1500 / W + 1))
    cm = plt.cm.tab20.colors
    for (t, th, cx, cy), p in zip(items, ps):
        ax.add_patch(MP(np.array(p.exterior.coords), closed=True, fc=cm[t % 20], ec='k', lw=0.4, alpha=0.9 if t in large else 0.6))
    ax.plot([0, W, W, 0, 0], [0, 0, 1500, 1500, 0], 'r-', lw=0.8)
    ax.set_xlim(-10, W + 10); ax.set_ylim(-10, 1510); ax.set_aspect('equal'); ax.set_title(title)
    fig.savefig(fn, dpi=55, bbox_inches='tight'); plt.close(fig)
