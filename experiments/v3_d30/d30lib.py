import warnings; warnings.filterwarnings("ignore")
"""V3-D30: discrete neighbourhood optimisation. Remove a group of pieces from a layout, generate candidate poses,
choose a collision-free combination with CP-SAT. All geometry in mm. No official geometry is written outside results/bench/v3_d30."""
import json, math, random, time
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from scipy.signal import correlate
from PIL import Image, ImageDraw
from ortools.sat.python import cp_model

R = '/Users/mac/Documents/ITHackathon'
H = 1500.0
GAP = 1.001   # required exact distance between pieces in candidates (validator needs >= 1)


class Inst:
    def __init__(self, sid, layout_path):
        self.sid = sid
        ij = json.load(open(f'{R}/data/official_repo/train/set_{sid}.json'))
        self.L = ij['L']
        self.tmpl = {}
        self.qty = {}
        for p in ij['pieces']:
            P = Polygon(p['vertices'])
            c = P.centroid
            self.tmpl[p['id']] = np.array(p['vertices'], float) - np.array([c.x, c.y])
            self.qty[p['id']] = p['quantity']
        self.area = {k: Polygon(v).area for k, v in self.tmpl.items()}
        self.kit_area = sum(self.area[k] * self.qty[k] for k in self.tmpl)
        self.small = {k for k in self.tmpl if self.qty[k] * self.area[k] < 0.08 * self.kit_area}
        self.small_old = {k for k in self.tmpl if self.area[k] < 0.08 * self.kit_area}
        self.load(layout_path)

    def load(self, path):
        pl = json.load(open(path))['placements']
        self.items = []   # dict(set_id, pid, coords(np), cx, cy, th, poly)
        for p in pl:
            V = np.array(p['vertices'], float)
            T = self.tmpl[p['piece_id']]
            c = V.mean(0) if len(V) != len(T) else None
            assert len(V) == len(T), 'vertex count mismatch'
            # centroid of polygon (area centroid) for placed
            P = Polygon(V); cc = P.centroid; ctr = np.array([cc.x, cc.y])
            A = V - ctr
            th = math.atan2(np.sum(T[:, 0] * A[:, 1] - T[:, 1] * A[:, 0]), np.sum(T[:, 0] * A[:, 0] + T[:, 1] * A[:, 1]))
            self.items.append(dict(set_id=p['set_id'], pid=p['piece_id'], V=V, cx=ctr[0], cy=ctr[1], th=th))
        err = 0
        for it in self.items:
            err = max(err, np.abs(self.pose(it['pid'], it['cx'], it['cy'], it['th']) - it['V']).max())
        self.pose_err = err
        self.n_kits = len({it['set_id'] for it in self.items})

    def pose(self, pid, cx, cy, th):
        c, s = math.cos(th), math.sin(th)
        T = self.tmpl[pid]
        return np.column_stack([c * T[:, 0] - s * T[:, 1] + cx, s * T[:, 0] + c * T[:, 1] + cy])


def write_layout(items, path):
    with open(path, 'w') as f:
        f.write('{"placements":[\n' + ',\n'.join(json.dumps({'set_id': it['set_id'], 'piece_id': it['pid'], 'vertices': [[float(a), float(b)] for a, b in it['V']]}) for it in items) + '\n]}')


def extent_of(items):
    return max(it['V'][:, 0].max() for it in items)

# ---------------------------------------------------------------- region choice
def void_scores(inst, items, X, r_open=10.0, step=25.0, wwin=300.0):
    polys = [Polygon(it['V']) for it in items]
    U = unary_union([p.buffer(0.5) for p in polys])
    free = box(0, 0, X, H).difference(U)
    op = free.buffer(-r_open).buffer(r_open)
    xs = np.arange(0, X + 1, step)
    sc = []
    for x in xs:
        w = box(x - wwin / 2, 0, x + wwin / 2, H)
        sc.append(op.intersection(w).area)
    return xs, np.array(sc), op, polys


def pick_regions(xs, sc, nreg, sep=500.0, margin=250.0, X=6000.0):
    sc = sc.copy(); out = []
    sc[xs < margin] = -1; sc[xs > X - margin] = -1
    for _ in range(nreg):
        i = int(np.argmax(sc))
        if sc[i] <= 0: break
        out.append((float(xs[i]), float(sc[i])))
        sc[np.abs(xs - xs[i]) < sep] = -1
    return out


def make_group(inst, items, xc, k):
    order = sorted(range(len(items)), key=lambda i: items[i]['cx'])
    cxs = np.array([items[i]['cx'] for i in order])
    # k consecutive pieces (in centroid-x order) whose window is centred nearest xc
    best = None
    for s in range(0, len(order) - k + 1):
        mid = 0.5 * (cxs[s] + cxs[s + k - 1])
        d = abs(mid - xc)
        if best is None or d < best[0]: best = (d, s)
    s = best[1]
    grp = set(order[s:s + k])
    right = set(order[s + k:])
    return grp, right

def make_group_slab(inst, items, xc, k):
    mn = np.array([it['V'][:, 0].min() for it in items]); mx = np.array([it['V'][:, 0].max() for it in items])
    for b in np.arange(10, 400, 5.0):
        g = np.nonzero((mn <= xc + b) & (mx >= xc - b))[0]
        if len(g) >= k: break
    grp = set(int(i) for i in g)
    right = set(int(i) for i in np.nonzero(mn > xc + b)[0]) - grp
    return grp, right

# ---------------------------------------------------------------- candidates
def penalty(fx, P, X):
    pen = 0.0
    b = P.bounds
    pen += max(0.0, -1e-7 - b[0]) + max(0.0, -1e-7 - b[1]) + max(0.0, b[3] - (H + 1e-7)) + max(0.0, b[2] - (X + 1e-7))
    if fx.tree is not None:
        idx = fx.tree.query(P, predicate='dwithin', distance=GAP)
        for j in idx:
            q = fx.polys[j]
            d = P.distance(q)
            if d > 0: pen += (GAP - d)
            else: pen += GAP + math.sqrt(P.intersection(q).area) * 0.5
    return pen


def repair(inst, fx, X, pid, x, y, th, rng, iters=160, s0=3.0):
    base = inst.pose(pid, 0, 0, th)
    cur = penalty(fx, Polygon(base + np.array([x, y])), X)
    s = s0; fails = 0
    for _ in range(iters):
        if cur <= 0: break
        dx, dy = rng.gauss(0, s), rng.gauss(0, s); dth = rng.gauss(0, s / 250.0)
        nx, ny, nth = x + dx, y + dy, th + dth
        P = Polygon(inst.pose(pid, nx, ny, nth))
        pn = penalty(fx, P, X)
        if pn <= cur:
            x, y, th, cur = nx, ny, nth, pn; fails = 0
        else:
            fails += 1
            if fails > 6: s = max(s * 0.7, 0.03); fails = 0
    return x, y, th, cur


class Fixed:
    def __init__(self, polys):
        self.polys = polys
        self.tree = STRtree(polys) if polys else None

    def ok(self, P, X, gap=GAP):
        b = P.bounds
        if b[0] < -1e-7 or b[1] < -1e-7 or b[3] > H + 1e-7 or b[2] > X + 1e-7: return False
        if self.tree is None: return True
        return len(self.tree.query(P, predicate='dwithin', distance=gap)) == 0


def raster_free(inst, fixed_polys, win, pid, th, res, X, dil):
    """boolean map of feasible centroid positions (raster, conservative) for piece type pid at angle th in window win=(x0,x1)."""
    x0, x1 = win
    Wp = int(math.ceil((x1 - x0) / res)); Hp = int(math.ceil(H / res))
    im = Image.new('L', (Wp, Hp), 0); dr = ImageDraw.Draw(im)
    wbox = box(x0 - 50, -50, x1 + 50, H + 50)
    for P in fixed_polys:
        if not P.intersects(wbox): continue
        Q = P.buffer(dil, 4)
        geoms = [Q] if Q.geom_type == 'Polygon' else list(Q.geoms)
        for g in geoms:
            dr.polygon([((x - x0) / res, (y) / res) for x, y in g.exterior.coords], fill=1)
            for ih in g.interiors:
                pass
    obs = np.array(im, dtype=np.float32)    # indexed [row=y, col=x]
    # piece mask
    T = inst.pose(pid, 0.0, 0.0, th)
    mnx, mny = T.min(0); mxx, mxy = T.max(0)
    pw = int(math.ceil((mxx - mnx) / res)) + 3; ph = int(math.ceil((mxy - mny) / res)) + 3
    ci = int(math.floor(-mnx / res)) + 1; cj = int(math.floor(-mny / res)) + 1   # centroid pixel (col,row)
    pim = Image.new('L', (pw, ph), 0)
    ImageDraw.Draw(pim).polygon([((x / res) + ci + 0.5, (y / res) + cj + 0.5) for x, y in T], fill=1)
    pm = np.array(pim, dtype=np.float32)
    full = correlate(obs, pm, mode='full', method='fft')   # [ti+ph-1, tj+pw-1]
    # centroid pixel (row j, col i): ti=j-cj ; tj=i-ci
    F = np.zeros((Hp, Wp), bool)
    rows = np.arange(Hp); cols = np.arange(Wp)
    ri = rows - cj + ph - 1; cidx = cols - ci + pw - 1
    okr = (ri >= 0) & (ri < full.shape[0]); okc = (cidx >= 0) & (cidx < full.shape[1])
    sub = full[np.ix_(np.clip(ri, 0, full.shape[0] - 1), np.clip(cidx, 0, full.shape[1] - 1))]
    F = (sub < 0.5) & okr[:, None] & okc[None, :]
    # piece must lie fully inside window and sheet in y: restrict centroid pixel range
    hx0 = (-mnx) + 0.5 * res; hx1 = (mxx)
    xpos = x0 + (cols + 0.5) * res; ypos = (rows + 0.5) * res
    F &= ((xpos - (-mnx)) >= x0)[None, :] & ((xpos + mxx) <= min(x1, X))[None, :]
    F &= ((ypos + mny) >= 0.0)[:, None] & ((ypos + mxy) <= H)[:, None]
    return F, xpos, ypos


def slide(inst, fx, X, pid, cx, cy, th, d, maxd=500.0):
    """slide centroid pose in direction d=(dx,dy) as far as exactly feasible; returns new (cx,cy)."""
    base = inst.pose(pid, 0, 0, th)
    def feas(t):
        return fx.ok(Polygon(base + np.array([cx + d[0] * t, cy + d[1] * t])), X)
    t = 0.0; step = 1.0
    while t < maxd:
        nt = t + step
        if feas(nt): t = nt; step = min(step * 2, 6.0)
        else:
            lo, hi = t, nt
            for _ in range(8):
                m = 0.5 * (lo + hi)
                if feas(m): lo = m
                else: hi = m
            t = lo; break
    return cx + d[0] * t, cy + d[1] * t


def gen_candidates(inst, items, grp, fixed_polys, win, X, angles_by_type, rng, res=1.5, nseed=36, rand_extra=12, dil=1.0, cap=150, extra_poses=None, nrep=24, delta_hint=1.0, cellseeds=False, local=True):
    """returns dict pid -> list of (cx,cy,th,Polygon)"""
    fx = Fixed(fixed_polys)
    types = sorted({items[i]['pid'] for i in grp})
    cands = {}
    for pid in types:
        pool = {}
        angs = angles_by_type[pid]
        for th in angs:
            F, xpos, ypos = raster_free(inst, fixed_polys, win, pid, th, res, X, dil)
            ys, xs_ = np.nonzero(F)
            if len(ys) == 0: continue
            # seeds: leftmost feasible per y band + random
            seeds = []
            if cellseeds:
                cell = (xs_ * res // 150).astype(int) * 1000 + (ys * res // 100).astype(int)
                for cc in np.unique(cell):
                    m = np.nonzero(cell == cc)[0]; seeds.append(int(m[rng.randrange(len(m))]))
            else:
                band = (ys * res // 60).astype(int)
                for b in np.unique(band):
                    m = np.nonzero(band == b)[0]
                    j = m[np.argmin(xs_[m])]; seeds.append(j)
            if len(seeds) > nseed: seeds = list(rng.sample(seeds, nseed))
            seeds += list(rng.sample(range(len(ys)), min(rand_extra, len(ys))))
            for j in seeds:
                cx, cy = xpos[xs_[j]], ypos[ys[j]]
                P0 = Polygon(inst.pose(pid, cx, cy, th))
                if not fx.ok(P0, X):
                    fixed_it = False
                    for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1.5, 1.5), (-1.5, 1.5), (1.5, -1.5), (-1.5, -1.5), (2.5, 0), (-2.5, 0), (0, 2.5), (0, -2.5)):
                        P0 = Polygon(inst.pose(pid, cx + ddx, cy + ddy, th))
                        if fx.ok(P0, X): cx, cy = cx + ddx, cy + ddy; fixed_it = True; break
                    if not fixed_it: continue
                for order in (((-1, 0), (0, -1), (-1, 0)), ((-1, 0), (0, 1), (-1, 0))):
                    x, y = cx, cy
                    for d in order:
                        x, y = slide(inst, fx, X, pid, x, y, th, d)
                    P = Polygon(inst.pose(pid, x, y, th))
                    key = (round(x / 2), round(y / 2), round(th, 3))
                    if key not in pool and fx.ok(P, X): pool[key] = (x, y, th, P)
        # original poses and local perturbations (tight pockets that the conservative raster misses)
        for i in (grp if local else []):
            it = items[i]
            if it['pid'] != pid: continue
            P = Polygon(inst.pose(pid, it['cx'], it['cy'], it['th']))
            if fx.ok(P, X): pool[('o', i)] = (it['cx'], it['cy'], it['th'], P)
            # fine local lattice around the original pose (structure-preserving small moves, mostly leftwards)
            lat = []
            nlat = 0
            for dth in (0.0, 0.05, -0.05, 0.12, -0.12):
                for dx in np.arange(-(delta_hint + 0.75), 0.51, 0.25):
                    for dy in (-1.0, -0.5, 0.0, 0.5, 1.0):
                        th2 = it['th'] + math.radians(dth)
                        P = Polygon(inst.pose(pid, it['cx'] + dx, it['cy'] + dy, th2))
                        if fx.ok(P, X): pool[('l', i, round(dx, 2), dy, dth)] = (it['cx'] + dx, it['cy'] + dy, th2, P); nlat += 1
            # repair-style candidates (per-piece, against FIXED pieces only): tight poses near this member's original pose
            for rep in range(nrep):
                sx, sy, sth = it['cx'] + rng.gauss(0, 6), it['cy'] + rng.gauss(0, 6), it['th'] + rng.gauss(0, 0.004)
                if rep == 0: sx, sy, sth = it['cx'], it['cy'], it['th']
                x2, y2, th2, pen = repair(inst, fx, X, pid, sx, sy, sth, rng)
                if pen <= 0:
                    P2 = Polygon(inst.pose(pid, x2, y2, th2))
                    if fx.ok(P2, X):
                        key = (round(x2 / 0.4), round(y2 / 0.4), round(th2 / 0.0005))
                        pool.setdefault(key, (x2, y2, th2, P2))
            loc = []
            for dth in (0.0, -0.3, 0.3, -0.7, 0.7):
                for dx in np.arange(-14, 4.01, 1.5):
                    for dy in np.arange(-8, 8.01, 2.0):
                        th2 = it['th'] + math.radians(dth)
                        P = Polygon(inst.pose(pid, it['cx'] + dx, it['cy'] + dy, th2))
                        if fx.ok(P, X): loc.append((it['cx'] + dx, it['cy'] + dy, th2, P))
            rng.shuffle(loc)
            for (x, y, th2, P) in loc[:40]:
                x2, y2 = slide(inst, fx, X, pid, x, y, th2, (-1, 0), maxd=30.0)
                P2 = Polygon(inst.pose(pid, x2, y2, th2))
                key = (round(x2 / 1), round(y2 / 1), round(th2, 4))
                if key not in pool and fx.ok(P2, X): pool[key] = (x2, y2, th2, P2)
        lst = list(pool.values())
        if len(lst) > cap:
            keep = [v for k, v in pool.items() if k[0] in ('o', 'l')]
            rest = [v for k, v in pool.items() if k[0] not in ('o', 'l')]
            rest.sort(key=lambda v: v[0]); a = rest[:cap // 3]; b = rng.sample(rest[cap // 3:], max(0, min(len(rest) - cap // 3, cap - cap // 3)))
            lst = keep + a + b
        cands[pid] = lst
    return cands


def solve_cpsat(cands, need, tlim, workers=2, maximize_cover=False, obj_x=True, orig=None, nfar=0):
    """cands: pid -> list of cand; need: pid -> count. returns (status, chosen dict pid->list of cand, stats)"""
    m = cp_model.CpModel()
    var = {}; allc = []
    for pid, lst in cands.items():
        for k, c in enumerate(lst):
            v = m.new_bool_var(f'x_{pid}_{k}'); var[(pid, k)] = v; allc.append((pid, k, c))
    for pid in need:
        vs = [var[(pid, k)] for k in range(len(cands.get(pid, [])))]
        if maximize_cover: m.add(sum(vs) <= need[pid])
        else: m.add(sum(vs) == need[pid])
    if not allc or any(len(cands.get(pid, [])) == 0 for pid in need):
        return 'NO_CANDIDATES', {pid: [] for pid in need}, dict(ncand=len(allc), nconf=0, secs=0)
    polys = [c[3] for _, _, c in allc]
    tree = STRtree(polys)
    q, t = tree.query(polys, predicate='dwithin', distance=GAP)
    nconf = 0
    # clique-ish: pairwise at-most-one
    for a, b in zip(q, t):
        if a < b:
            m.add_bool_or([var[(allc[a][0], allc[a][1])].Not(), var[(allc[b][0], allc[b][1])].Not()]); nconf += 1
    if orig and nfar > 0 and not maximize_cover:
        far = []
        for pid, k, c in allc:
            ok_far = all(math.hypot(c[0] - o[0], c[1] - o[1]) > 20.0 or abs((c[2] - o[2] + math.pi) % (2 * math.pi) - math.pi) > math.radians(15) for o in orig[pid])
            if ok_far: far.append(var[(pid, k)])
        m.add(sum(far) >= nfar)
    if maximize_cover:
        m.maximize(sum(var.values()) * 100000 - (sum(int(c[3].bounds[2] * 10) * var[(pid, k)] for pid, k, c in allc) // 1000 if obj_x else 0))
    elif obj_x:
        m.minimize(sum(int(c[3].bounds[2] * 10) * var[(pid, k)] for pid, k, c in allc))
    s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = tlim; s.parameters.num_search_workers = workers
    s.parameters.random_seed = 1
    t0 = time.time(); st = s.solve(m); dt = time.time() - t0
    chosen = {pid: [] for pid in need}
    if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for pid, k, c in allc:
            if s.value(var[(pid, k)]): chosen[pid].append(c)
    return s.status_name(st), chosen, dict(ncand=len(allc), nconf=nconf, secs=round(dt, 1))
