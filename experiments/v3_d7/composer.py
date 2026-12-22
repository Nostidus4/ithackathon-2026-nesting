"""V3-D7: type-column composer prototype.

Large piece types -> full-height regions cut from their exact double lattice (lattice vectors from D6 results);
small types -> mixed strip packed by `blk` (sparrow).  Regions are slid rigidly against each other (gap 1 mm).
Convention for placements: (type_index, theta, cx, cy) with Q = C + Rot(theta).(P - G)  (see src/nesting/solution.py).
"""
import json, math, os, sys, glob, subprocess, time
import numpy as np
import shapely
from shapely.geometry import Polygon
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/src')
from nesting.instance import load_instance
from nesting.solution import Solution, materialise, Placement

ROOT = '/Users/mac/Documents/ITHackathon'
TRAIN = ROOT + '/data/official_repo/train/'
D6TYPES = ROOT + '/.claude/worktrees/v3-d6/results/bench/v3_d6/types/'
H = 1500.0
GAP = 1.001


def rotm(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[c, -s], [s, c]])


# ---------------------------------------------------------------- lattice regions
def lat_shapes(Pv, lat, Rm):
    """list of (vertices-in-final-frame-about-origin, theta-offset, centroid-offset-in-final-frame)"""
    sh = [(Pv @ Rm.T, 0.0, np.zeros(2))]
    if 't' in lat:
        sh.append(((-Pv + np.array(lat['t'])) @ Rm.T, math.pi, Rm @ np.array(lat['t'])))
    return sh


def enum_pts(lat, Rm, Xmax, shapes):
    v1 = Rm @ np.array(lat['v1']); v2 = Rm @ np.array(lat['v2'])
    M = np.array([v1, v2]).T; Mi = np.linalg.inv(M)
    box = np.array([[-800, -800], [-800, H + 800], [Xmax + 800, -800], [Xmax + 800, H + 800]])
    ij = box @ Mi.T
    i0, i1 = int(np.floor(ij[:, 0].min())), int(np.ceil(ij[:, 0].max()))
    j0, j1 = int(np.floor(ij[:, 1].min())), int(np.ceil(ij[:, 1].max()))
    I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
    pts = I.ravel()[:, None] * v1 + J.ravel()[:, None] * v2
    return v1, v2, pts


def region_width(Pv, lat, N, phi, m, Xmax, offs=None):
    """Vectorised over offsets. Returns (extent per offset, offs). extent = N-th smallest xmax - min xmin of chosen."""
    Rm = rotm(phi)
    shapes = lat_shapes(Pv, lat, Rm)
    v1, v2, pts = enum_pts(lat, Rm, Xmax, shapes)
    if offs is None:
        g = (np.arange(m) + 0.5) / m
        al, be = np.meshgrid(g, g)
        offs = np.c_[al.ravel(), be.ravel()]
    O = offs[:, 0:1] * v1 + offs[:, 1:2] * v2
    X = pts[None] + O[:, None]   # (m2,K,2)
    xmin_l, xmax_l = [], []
    for (s, _, co) in shapes:
        b = (s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max())
        ok = (X[..., 1] + b[1] >= 0) & (X[..., 1] + b[3] <= H)
        xmin_l.append(np.where(ok, X[..., 0] + b[0], np.inf)); xmax_l.append(np.where(ok, X[..., 0] + b[2], np.inf))
    xmn = np.concatenate(xmin_l, 1); xmx = np.concatenate(xmax_l, 1)
    # choose the window start: pieces with xmin >= x0 where x0 = a candidate; we take x0 = xmin of a piece:
    # simple approach: x0 = 0 offset family already sweeps via lattice offsets; require xmin>=0
    xmx = np.where(xmn >= 0, xmx, np.inf)
    if xmx.shape[1] < N:
        return np.full(len(offs), np.inf), offs
    idx = np.argpartition(xmx, N - 1, axis=1)[:, :N]
    sel_x = np.take_along_axis(xmx, idx, 1)
    sel_n = np.take_along_axis(xmn, idx, 1)
    ext = sel_x.max(1) - sel_n.min(1)
    return ext, offs


def best_region(Pv, lats, N, A, verbose=False):
    best = None
    for lat in lats:
        nper = 2 if 't' in lat else 1
        apiece = lat['cell'] / nper
        Xmax = min(6500, 1.5 * N * apiece / H + 900)
        # candidate angles: all 1 deg + aligned
        ang = []
        for vv in (lat['v1'], lat['v2'], np.array(lat['v1']) - np.array(lat['v2']), np.array(lat['v1']) + np.array(lat['v2'])):
            a0 = math.atan2(vv[1], vv[0])
            for tg in (0, math.pi / 2, math.pi, -math.pi / 2):
                ang.append(tg - a0)
        phis = np.unique(np.round(np.r_[np.deg2rad(np.arange(0, 360, 1.0)), np.mod(ang, 2 * math.pi)], 9))
        sc = []
        for p in phis:
            e, o = region_width(Pv, lat, N, p, 8, Xmax)
            sc.append((e.min(), p))
        sc.sort()
        cand = []
        for e0, p0 in sc[:4]:
            bb = (e0, p0)
            for dd, stp in ((1.0, 0.25), (0.25, 0.05)):
                for q in np.deg2rad(np.arange(-dd, dd + stp / 2, stp)):
                    e, o = region_width(Pv, lat, N, p0 + q, 8, Xmax)
                    if e.min() < bb[0]: bb = (e.min(), p0 + q)
            cand.append(bb)
        cand.sort()
        e0, p0 = cand[0]
        # offset refinement
        e, offs = region_width(Pv, lat, N, p0, 24, Xmax)
        i = int(np.argmin(e))
        e1, o1 = e[i], offs[i]
        for w in (0.04, 0.01):
            g = np.linspace(-w, w, 7)
            oo = o1 + np.array([[a, b] for a in g for b in g])
            e, _ = region_width(Pv, lat, N, p0, 0, Xmax, offs=oo)
            j = int(np.argmin(e))
            if e[j] < e1: e1, o1 = e[j], oo[j]
        if best is None or e1 < best['ext']:
            best = dict(lat=lat, phi=float(p0), off=o1.tolist(), ext=float(e1), Xmax=Xmax)
    return best


def realise(Pv, best, N, tindex):
    """Return list of piece dicts (type, theta, cx, cy) for the N pieces, shifted so min xmin = 0."""
    lat, phi, off = best['lat'], best['phi'], np.array(best['off'])
    Rm = rotm(phi)
    shapes = lat_shapes(Pv, lat, Rm)
    v1, v2, pts = enum_pts(lat, Rm, best['Xmax'], shapes)
    O = off[0] * v1 + off[1] * v2
    X = pts + O
    items = []
    for (s, dth, co) in shapes:
        b = (s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max())
        ok = (X[:, 1] + b[1] >= 0) & (X[:, 1] + b[3] <= H) & (X[:, 0] + b[0] >= 0)
        for x in X[ok]:
            items.append((x[0] + b[2], x[0] + b[0], tindex, phi + dth, x[0] + co[0], x[1] + co[1]))
    items.sort()
    items = items[:N]
    x0 = min(i[1] for i in items)
    return [dict(t=i[2], th=i[3], cx=i[4] - x0, cy=i[5]) for i in items]


# ---------------------------------------------------------------- geometry helpers
def poly_of(inst, p):
    pl = Placement(0, p['t'], p['th'], p['cx'], p['cy'])
    return Polygon(materialise(inst, pl))


def slide_left(A_polys, B_polys, gap=GAP, step=2.0, near=900.0):
    """B is rigid. Returns dx (shift to add to B) such that min dist(A,B) >= gap, B starting just right of A."""
    if not A_polys:
        return -min(b.bounds[0] for b in B_polys)
    Ax = max(a.bounds[2] for a in A_polys)
    Bx = min(b.bounds[0] for b in B_polys)
    A = [a for a in A_polys if a.bounds[2] > Ax - near]
    B = [b for b in B_polys if b.bounds[0] < Bx + near]
    Ab = np.array([a.bounds for a in A]); Bb = np.array([b.bounds for b in B])
    # pairs with y-overlap (within gap)
    pi, pj = [], []
    for i in range(len(A)):
        for j in range(len(B)):
            if Ab[i, 1] < Bb[j, 3] + gap + 1 and Bb[j, 1] < Ab[i, 3] + gap + 1:
                pi.append(i); pj.append(j)
    pi = np.array(pi); pj = np.array(pj)
    Aa = np.array(A, dtype=object); Ba = np.array(B, dtype=object)

    def ok(dx):
        # pairs close in x
        m = (Bb[pj, 0] + dx < Ab[pi, 2] + gap + 1)
        if not m.any(): return True
        a = Aa[pi[m]]; b = Ba[pj[m]]
        bt = shapely.transform(b, lambda c: c + np.array([dx, 0.0]))
        return bool((shapely.distance(a, bt) >= gap).all())
    dx0 = Ax + gap + 1.0 - Bx
    dx = dx0
    while True:
        nd = dx - step
        if not ok(nd): break
        dx = nd
        if dx < -Bx - 1e3: break
    lo, hi = dx - step, dx   # lo bad, hi good
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if ok(mid): hi = mid
        else: lo = mid
    return hi


# ---------------------------------------------------------------- inst helpers
def load_types(sname):
    inst = load_instance(TRAIN + sname + '.json')
    A = inst.A_set
    d6 = {}
    for f in glob.glob(D6TYPES + f'v3d1_{sname}_t*.json'):
        r = json.load(open(f)); d6[r['type']] = r
    return inst, d6


def to_solution(inst, regions_pieces, n):
    """regions_pieces: list of piece dicts with absolute positions. Assign set ids: copy i of type t -> set i // q."""
    cnt = {}
    sol = Solution()
    for p in sorted(regions_pieces, key=lambda p: (p['t'], p['cx'], p['cy'])):
        c = cnt.get(p['t'], 0); cnt[p['t']] = c + 1
        q = inst.pieces[p['t']].quantity
        sol.add(c // q, p['t'], p['th'], p['cx'], p['cy'])
    return sol


# ---------------------------------------------------------------- small-type strip via blk
BLK = ROOT + '/kas/target/release/blk'


def blk_strip(inst, sname, small_types, n, T, outdir, seed=0):
    """Pack n*q copies of small types as a 1500-high strip with blk (k=1, scaled quantities). Returns list of piece dicts, width."""
    key = f'v3d7_{sname}_n{n}_m{len(small_types)}'
    res_json = f'{outdir}/blocks/{key}_k1_T{T}_s{seed}.json'
    if not os.path.exists(res_json):
        raw = json.load(open(TRAIN + sname + '.json'))
        pcs = []
        for t in small_types:
            pc = dict(raw['pieces'][t]); pc['quantity'] = n * inst.pieces[t].quantity; pcs.append(pc)
        fn = TRAIN + key + '.json'
        json.dump(dict(raw, pieces=pcs), open(fn, 'w'))
        try:
            subprocess.run([BLK, 'batch', '--sets', key, '--k', '1', '--seeds', str(seed), '--t', str(T), '--workers', '2', '--jobs', '1', '--out', outdir],
                           check=True, capture_output=True)
        finally:
            os.remove(fn)
    rows = json.load(open(res_json))
    out = [dict(t=small_types[r[1]], th=r[2], cx=r[3], cy=r[4]) for r in rows]
    return out


def compose(sname, n, T=60, lattice_min_share=0.03, outdir=None, order='share', lattice_types=None, verbose=True):
    outdir = outdir or ROOT + '/.claude/worktrees/v3-d7/results/bench/v3_d7/blk'
    inst, d6 = load_types(sname)
    A = inst.A_set
    ltypes = lattice_types if lattice_types is not None else [t for t in d6 if d6[t]['area'] * inst.pieces[t].quantity / A >= lattice_min_share and d6[t]['double']]
    small = [t.index for t in inst.pieces if t.index not in ltypes]
    regions = []   # dict(t, pieces, ext)
    for t in ltypes:
        r = d6[t]
        Pv = np.array(r['centered_vertices'])
        lats = []
        for l in r['double']:
            lats.append(dict(l, cell=l['cell']))
        N = n * inst.pieces[t].quantity
        b = best_region(Pv, lats, N, r['area'])
        pcs = realise(Pv, b, N, t)
        regions.append(dict(t=t, pieces=pcs, polys=[poly_of(inst, p) for p in pcs], ext=b['ext'], N=N, area=r['area'], phi=b['phi'], dens_inf=r['area'] * N / (b['ext'] * H), lat_dens=max(l['dens'] for l in r['double'])))
    if order == 'share':
        regions.sort(key=lambda g: -g['area'] * g['N'])
    elif order == 'rev':
        regions.sort(key=lambda g: g['area'] * g['N'])
    # small strip
    if small:
        sp = blk_strip(inst, sname, small, n, T, outdir)
        regions.append(dict(t=-1, pieces=sp, polys=[poly_of(inst, p) for p in sp], N=len(sp), area=sum(inst.pieces[p['t']].area for p in sp), phi=0, lat_dens=0))
        regions[-1]['ext'] = max(g.bounds[2] for g in regions[-1]['polys']) - min(g.bounds[0] for g in regions[-1]['polys'])
    placed, placed_polys, x_end, info = [], [], 0.0, []
    for g in regions:
        dx = slide_left(placed_polys, g['polys'])
        for p in g['pieces']: p['cx'] += dx
        g['polys'] = [shapely.affinity.translate(q, dx, 0) for q in g['polys']]
        lo = min(q.bounds[0] for q in g['polys']); hi = max(q.bounds[2] for q in g['polys'])
        prev_end = x_end
        placed += g['pieces']; placed_polys += g['polys']
        x_end = max(x_end, hi)
        info.append(dict(t=g['t'], N=g['N'], x0=lo, x1=hi, ext=g['ext'], seam_gain=(prev_end - lo) if prev_end else 0.0,
                         dens=g['area'] * g['N'] / (g['ext'] * H) if g['t'] >= 0 else g['area'] / (g['ext'] * H), lat_dens_inf=g.get('lat_dens', 0)))
    length = max(q.bounds[2] for q in placed_polys)
    miny = min(q.bounds[1] for q in placed_polys); maxy = max(q.bounds[3] for q in placed_polys)
    sol = to_solution(inst, placed, n)
    return inst, sol, length, info, (miny, maxy)


def write_and_validate(inst, sol, path):
    sol.write_json(inst, path)
    r = subprocess.run([ROOT + '/kas/target/release/kas', 'validate', '--instance', TRAIN + inst.name + '.json', '--output', path, '--json'], capture_output=True, text=True)
    try: kj = json.loads(r.stdout)
    except Exception: kj = dict(raw=r.stdout[:300] + r.stderr[:300])
    from nesting.validate import validate
    pv = validate(inst, path)
    return kj, dict(valid=pv['valid'], n=pv['n'], util=pv['util'], errors=pv['errors'][:3])


# ---------------------------------------------------------------- iteration 1: lattice regions + hole filler + remainder strip
def build_regions(inst, d6, n, ltypes, cache=None):
    regions = []
    for t in ltypes:
        r = d6[t]
        Pv = np.array(r['centered_vertices'])
        lats = [dict(l, cell=l['cell']) for l in r['double']]
        N = n * inst.pieces[t].quantity
        b = best_region(Pv, lats, N, r['area'])
        pcs = realise(Pv, b, N, t)
        regions.append(dict(t=t, pieces=pcs, polys=[poly_of(inst, p) for p in pcs], ext=b['ext'], N=N, area=r['area'], phi=b['phi'], lat_dens=max(l['dens'] for l in r['double'])))
    return regions


def lay_out(regions):
    placed, polys, info = [], [], []
    x_end = 0.0
    for g in regions:
        dx = slide_left(polys, g['polys'])
        for p in g['pieces']: p['cx'] += dx
        g['polys'] = [shapely.affinity.translate(q, dx, 0) for q in g['polys']]
        lo = min(q.bounds[0] for q in g['polys']); hi = max(q.bounds[2] for q in g['polys'])
        info.append(dict(t=g['t'], N=g['N'], x0=lo, x1=hi, ext=g['ext'], seam_gain=(x_end - lo) if x_end else 0.0,
                         dens=g['area'] * g['N'] / (g['ext'] * H) if g['t'] >= 0 else g['area'] / (g['ext'] * H)))
        placed += g['pieces']; polys += g['polys']; x_end = max(x_end, hi)
    return placed, polys, x_end, info


def compose2(sname, n, T=20, lattice_min_share=0.03, outdir=None, lattice_types=None, angles=12, order='share'):
    from filler import fill
    outdir = outdir or ROOT + '/.claude/worktrees/v3-d7/results/bench/v3_d7/blk'
    inst, d6 = load_types(sname)
    A = inst.A_set
    ltypes = lattice_types if lattice_types is not None else [t for t in d6 if d6[t]['area'] * inst.pieces[t].quantity / A >= lattice_min_share and d6[t]['double']]
    small = [t.index for t in inst.pieces if t.index not in ltypes]
    regions = build_regions(inst, d6, n, ltypes)
    if order == 'share': regions.sort(key=lambda g: -g['area'] * g['N'])
    placed, polys, x_end, info = lay_out(regions)
    # fill holes with small pieces
    items = []
    for t in small:
        pt = inst.pieces[t]
        Pv = pt.polygon - pt.centroid
        items += [dict(t=t, Pv=Pv, area=pt.area) for _ in range(n * pt.quantity)]
    tf = time.time()
    fp, rem = fill(polys, items, x_end, angles=angles)
    tfill = time.time() - tf
    for f in fp:
        placed.append(dict(t=f['t'], th=f['th'], cx=f['cx'], cy=f['cy'])); polys.append(f['poly'])
    a_fill = sum(inst.pieces[f['t']].area for f in fp)
    # remainder -> blk strip with per-type remaining counts
    cnt = {}
    for it in rem: cnt[it['t']] = cnt.get(it['t'], 0) + 1
    ws = 0.0
    if cnt:
        sp = blk_strip_counts(inst, sname, cnt, n, T, outdir)
        sp_polys = [poly_of(inst, p) for p in sp]
        dx = slide_left(polys, sp_polys)
        for p in sp: p['cx'] += dx
        sp_polys = [shapely.affinity.translate(q, dx, 0) for q in sp_polys]
        ws = max(q.bounds[2] for q in sp_polys) - min(q.bounds[0] for q in sp_polys)
        placed += sp; polys += sp_polys
    length = max(q.bounds[2] for q in polys)
    sol = to_solution(inst, placed, n)
    stats = dict(n=n, length=length, x_regions=x_end, n_fill=len(fp), n_rem=len(rem), n_small=len(items), a_fill=a_fill,
                 a_small=sum(inst.pieces[t].area * n * inst.pieces[t].quantity for t in small), w_strip=ws, t_fill=tfill, regions=info)
    return inst, sol, length, stats


def blk_strip_counts(inst, sname, cnt, n, T, outdir, seed=0):
    types = sorted(cnt)
    key = f'v3d7_{sname}_n{n}_r' + '_'.join(f'{t}x{cnt[t]}' for t in types)
    if len(key) > 120: key = key[:100] + str(abs(hash(key)) % 10**8)
    res_json = f'{outdir}/blocks/{key}_k1_T{T}_s{seed}.json'
    if not os.path.exists(res_json):
        raw = json.load(open(TRAIN + sname + '.json'))
        pcs = []
        for t in types:
            pc = dict(raw['pieces'][t]); pc['quantity'] = cnt[t]; pcs.append(pc)
        fn = TRAIN + key + '.json'
        json.dump(dict(raw, pieces=pcs), open(fn, 'w'))
        try:
            subprocess.run([BLK, 'batch', '--sets', key, '--k', '1', '--seeds', str(seed), '--t', str(T), '--workers', '2', '--jobs', '1', '--out', outdir],
                           check=True, capture_output=True)
        finally:
            os.remove(fn)
    rows = json.load(open(res_json))
    return [dict(t=types[r[1]], th=r[2], cx=r[3], cy=r[4]) for r in rows]
