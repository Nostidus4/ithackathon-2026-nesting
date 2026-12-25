"""D6: exact per-type lattice / double-lattice packing density (1 mm gap) and finite-strip realisation.

No sparrow.  Geometry: pieces buffered by 0.502 mm (mitre) -> true gap >= 1.004 mm; the no-fit region U is the
union of Minkowski sums of triangle pairs; interior test uses U shrunk by 0.002 mm.  Final check with ORIGINAL polygons.
"""
import json, math, sys, time, os
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely import affinity

BUF, SHR, H = 0.502, 0.002, 1500.0
D = '/Users/mac/Documents/ITHackathon/data/official_repo/train/'


def clean(g, minhole=5.0):
    polys = list(g.geoms) if g.geom_type == 'MultiPolygon' else [g]
    out = [Polygon(p.exterior, [i for i in p.interiors if Polygon(i).area >= minhole]) for p in polys if p.area > 1]
    return shapely.union_all(out)


def tris_of(poly):
    tc = shapely.constrained_delaunay_triangles(poly)
    return np.array([np.array(t.exterior.coords)[:3] for t in tc.geoms])


def mink(Ta, Tb):
    s = Ta[:, None, :, None, :] + Tb[None, :, None, :, :]
    n = Ta.shape[0] * Tb.shape[0]
    s = s.reshape(n, 9, 2)
    mp = shapely.multipoints(s.reshape(-1, 2), indices=np.repeat(np.arange(n), 9))
    return clean(shapely.union_all(shapely.convex_hull(mp)))


class Rings:
    def __init__(s, U):
        polys = list(U.geoms) if U.geom_type == 'MultiPolygon' else [U]
        s.c, s.cum = [], []
        for p in polys:
            for r in [p.exterior] + list(p.interiors):
                c = np.array(r.coords)
                cum = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
                s.c.append(c); s.cum.append(cum)

    def pts(s, k, sv):
        sv = np.mod(sv, s.cum[k][-1])
        return np.c_[np.interp(sv, s.cum[k], s.c[k][:, 0]), np.interp(sv, s.cum[k], s.c[k][:, 1])]

    def sample(s, step):
        ids, ss, P = [], [], []
        for k in range(len(s.c)):
            tot = s.cum[k][-1]
            sv = np.union1d(np.arange(0, tot, step), s.cum[k][:-1])
            ids.append(np.full(len(sv), k)); ss.append(sv); P.append(s.pts(k, sv))
        return np.concatenate(ids), np.concatenate(ss), np.vstack(P)


def inside(Ush, P):
    return shapely.contains_xy(Ush, P[:, 0], P[:, 1])


def full_ok(a, c, Ush, R):
    cr = abs(a[0] * c[1] - a[1] * c[0])
    if cr < 1e-6: return False
    Im = int(R * np.hypot(*c) / cr) + 1
    Jm = int(R * np.hypot(*a) / cr) + 1
    I, J = np.meshgrid(np.arange(-Im, Im + 1), np.arange(-Jm, Jm + 1))
    X = I.ravel()[:, None] * a + J.ravel()[:, None] * c
    m = (np.hypot(X[:, 0], X[:, 1]) <= R + 1) & ~((I.ravel() == 0) & (J.ravel() == 0))
    X = X[m]
    return not inside(Ush, X).any() if len(X) else True


def search(rg, Ush, R, step, amin, K=150, top=3):
    ids, ss, P = rg.sample(step)
    ang = np.arctan2(P[:, 1], P[:, 0])
    sel = np.where((ang >= 0) & (ang < np.pi))[0]
    res = []
    n = len(P)
    for ia in sel:
        a = P[ia]
        C = np.vstack([P, P + a, P - a])
        cr = a[0] * C[:, 1] - a[1] * C[:, 0]
        idx = np.where(cr >= amin)[0]
        if len(idx) == 0: continue
        idx = idx[np.argsort(cr[idx])]
        done = False
        for st in range(0, len(idx), K):
            ch = idx[st:st + K]
            c = C[ch]
            ok = ~inside(Ush, c) & ~inside(Ush, c - a) & ~inside(Ush, c + a)
            for j in np.nonzero(ok)[0][:25]:
                if full_ok(a, c[j], Ush, R):
                    ib = ch[j]; sh = [0, 1, -1][ib // n]; ib = ib % n
                    res.append((cr[ch[j]], ia, ib, sh)); done = True; break
            if done: break
    res.sort()
    out = []
    for r in res:
        if all(abs(r[0] - o[0]) > 0.003 * r[0] for o in out):
            out.append(r)
        if len(out) >= top: break
    return out, ids, ss, P


def refine(r, rg, Ush, R, ids, ss, P, amin):
    _, ia, ib, sh = r
    ka, sa = ids[ia], ss[ia]; kb, sb = ids[ib], ss[ib]
    best = (P[ia][0] * (P[ib] + sh * P[ia])[1] - P[ia][1] * (P[ib] + sh * P[ia])[0], sa, sb)
    for w, ds in [(6, 0.4), (0.8, 0.04), (0.1, 0.005)]:
        off = np.arange(-w, w + ds / 2, ds)
        sa, sb = best[1], best[2]
        A = rg.pts(ka, sa + off); B = rg.pts(kb, sb + off)
        found = None
        for i, a in enumerate(A):
            C = B + sh * a
            cr = a[0] * C[:, 1] - a[1] * C[:, 0]
            idx = np.where(cr >= amin)[0]
            idx = idx[np.argsort(cr[idx])][:20]
            if len(idx) == 0: continue
            c = C[idx]
            ok = ~inside(Ush, c) & ~inside(Ush, c - a) & ~inside(Ush, c + a)
            for j in np.nonzero(ok)[0][:4]:
                if cr[idx[j]] < (found[0] if found else best[0] + 1e-9) and full_ok(a, c[j], Ush, R):
                    found = (cr[idx[j]], sa + off[i], sb + off[idx[j]], a.copy(), c[j].copy()); break
        if found: best = found[:3]; bab = (found[3], found[4])
    a = rg.pts(ka, best[1])[0]; b = rg.pts(kb, best[2])[0]
    c = b + sh * a
    return abs(a[0] * c[1] - a[1] * c[0]), a, c


def prep_U(U):
    Ush = shapely.buffer(U, -SHR, join_style='mitre')
    shapely.prepare(Ush)
    R = float(np.max(np.hypot(*np.array(U.convex_hull.exterior.coords).T)))
    return Ush, R


def single_lattice(Pbt, step, amin, top=3):
    UPP = mink(Pbt, -Pbt)
    Ush, R = prep_U(UPP)
    rg = Rings(UPP)
    res, ids, ss, P = search(rg, Ush, R, step, amin, top=top)
    outs = []
    for r in res:
        cr, a, c = refine(r, rg, Ush, R, ids, ss, P, amin)
        outs.append(dict(cell=cr, v1=a.tolist(), v2=c.tolist()))
    return outs


def double_lattice(Pbt, step, amin, nt, nrefine, rng_top=3):
    UPP = mink(Pbt, -Pbt)
    N = mink(Pbt, Pbt)
    rgN = Rings(N)
    mN = affinity.scale(N, -1, -1, origin=(0, 0))
    k = int(np.argmax([c[-1] for c in rgN.cum]))  # exterior ring (longest)
    tot = rgN.cum[k][-1]

    def eval_t(sv, fine=False, st=None):
        t = rgN.pts(k, np.array([sv]))[0]
        UD = clean(shapely.union_all([UPP, affinity.translate(N, -t[0], -t[1]), affinity.translate(mN, t[0], t[1])]))
        Ush, R = prep_U(UD)
        rg = Rings(UD)
        res, ids, ss, P = search(rg, Ush, R, st or step, amin, top=1 if not fine else 2)
        return t, UD, Ush, R, rg, res, ids, ss, P

    ts = np.linspace(0, tot, nt, endpoint=False)
    sc = []
    for sv in ts:
        o = eval_t(sv)
        if o[5]: sc.append((o[5][0][0], sv))
    sc.sort()
    d = tot / nt
    extra = []
    for _, sv in sc[:2]:
        for f in (-0.5, -0.25, 0.25, 0.5):
            o = eval_t(sv + f * d)
            if o[5]: extra.append((o[5][0][0], sv + f * d))
    allc = sorted(sc + extra)[:nrefine]
    outs = []
    for _, sv in allc:
        t, UD, Ush, R, rg, res, ids, ss, P = eval_t(sv, fine=True, st=step * 0.7)
        for r in res[:1]:
            cr, a, c = refine(r, rg, Ush, R, ids, ss, P, amin)
            outs.append(dict(cell=cr, v1=a.tolist(), v2=c.tolist(), t=t.tolist()))
    outs.sort(key=lambda o: o['cell'])
    return outs[:rng_top]


# ---------- finite strip -------------
def rot(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[c, -s], [s, c]])


def count_strip(Pv, lat, phi, Wd, m=10, want_pts=False):
    """lat: dict v1,v2,(t). Rotates pattern by phi, best offset on m*m grid; returns (count, offset(alpha,beta))."""
    Rm = rot(phi)
    v1 = Rm @ np.array(lat['v1']); v2 = Rm @ np.array(lat['v2'])
    shapes = [Pv @ Rm.T]
    if 't' in lat:
        shapes.append((-Pv + np.array(lat['t'])) @ Rm.T)
    bb = [(s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max()) for s in shapes]
    xl = min(-b[0] for b in bb); xh = max(Wd - b[2] for b in bb)
    yl = min(-b[1] for b in bb); yh = max(H - b[3] for b in bb)
    M = np.array([v1, v2]).T
    Mi = np.linalg.inv(M)
    corners = np.array([[xl, yl], [xl, yh], [xh, yl], [xh, yh]])
    ij = corners @ Mi.T
    i0, i1 = int(np.floor(ij[:, 0].min())) - 1, int(np.ceil(ij[:, 0].max())) + 1
    j0, j1 = int(np.floor(ij[:, 1].min())) - 1, int(np.ceil(ij[:, 1].max())) + 1
    I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
    pts = I.ravel()[:, None] * v1 + J.ravel()[:, None] * v2
    g = (np.arange(m) + 0.5) / m
    al, be = np.meshgrid(g, g)
    O = al.ravel()[:, None] * v1 + be.ravel()[:, None] * v2
    X = pts[None] + O[:, None]   # (m2,K,2)
    tot = np.zeros(len(O), int)
    for b in bb:
        ok = (X[..., 0] + b[0] >= 0) & (X[..., 1] + b[1] >= 0) & (X[..., 0] + b[2] <= Wd) & (X[..., 1] + b[3] <= H)
        tot += ok.sum(1)
    bi = int(np.argmax(tot))
    return int(tot[bi]), (float(al.ravel()[bi]), float(be.ravel()[bi]))


def strip_best(Pv, lat, Wds=(300, 600, 1200, 6000), dphi=1.0):
    ang = []
    for vv in (lat['v1'], lat['v2'], np.array(lat['v1']) - np.array(lat['v2']), np.array(lat['v1']) + np.array(lat['v2'])):
        a0 = math.atan2(vv[1], vv[0])
        for tg in (0, math.pi / 2, math.pi, -math.pi / 2):
            ang.append(tg - a0)
    phis = np.unique(np.round(np.r_[np.deg2rad(np.arange(0, 360, dphi)), np.mod(ang, 2 * math.pi)], 9))
    out = {}
    for Wd in Wds:
        sc = [(count_strip(Pv, lat, p, Wd)[0], p) for p in phis]
        sc.sort(reverse=True)
        best = sc[0]
        for cnt, p0 in sc[:3]:
            for dd, stp in ((1.0, 0.25), (0.25, 0.05)):
                pc = p0
                for q in np.deg2rad(np.arange(-dd, dd + stp / 2, stp)):
                    c2 = count_strip(Pv, lat, p0 + q, Wd)[0]
                    if c2 > best[0]: best = (c2, p0 + q)
        cnt, ph = best
        cnt, off = count_strip(Pv, lat, ph, Wd, m=14)
        nper = 2 if 't' in lat else 1
        out[str(Wd)] = dict(n=cnt, phi=float(ph), off=off)
    return out


def run_type(rec, quick=False):
    inst = json.load(open(D + rec['set'] + '.json'))
    v = np.array(inst['pieces'][rec['type']]['vertices'], float)
    P = Polygon(v)
    cen = np.array(P.centroid.coords[0])
    Pv = v - cen
    A = P.area
    Pb = Polygon(Pv).buffer(BUF, join_style='mitre', mitre_limit=5.0)
    assert Pb.geom_type == 'Polygon' and Pb.is_valid
    Tb = tris_of(Pb)
    small = rec['share'] < 0.03
    L = math.sqrt(A)
    step = max(2.5, min(7.0, L / 25)) * (1.3 if small else 1.0)
    t0 = time.time()
    sing = single_lattice(Tb, step * 0.7, A)
    t1 = time.time()
    dbl = double_lattice(Tb, step, 2 * A, 20 if small else 60, 2 if small else 5)
    t2 = time.time()
    res = dict(rec, area=A, centered_vertices=Pv.tolist(), single=sing, double=dbl,
               t_single=t1 - t0, t_double=t2 - t1)
    for lat in sing:
        lat['dens'] = A / lat['cell']
    for lat in dbl:
        lat['dens'] = 2 * A / lat['cell']
    if small:  # cheap mode for share<3%: strip realisation only for best single + best double, 2 deg sweep
        sing, dbl = sing[:1], dbl[:1]
        res['single'], res['double'] = sing, dbl
    for lat in sing + dbl:
        lat['strip'] = strip_best(Pv, lat, dphi=2.0 if small else 1.0)
    res['t_strip'] = time.time() - t2
    return res


if __name__ == '__main__':
    plan = json.load(open(sys.argv[1]))
    shard, nsh = int(sys.argv[2]), int(sys.argv[3])
    outd = sys.argv[4]
    os.makedirs(outd, exist_ok=True)
    only = sys.argv[5].split(',') if len(sys.argv) > 5 else None
    plan = sorted(plan, key=lambda r: -r['share'])
    for i, rec in enumerate(plan):
        if i % nsh != shard: continue
        if only and rec['name'] not in only: continue
        fn = f"{outd}/{rec['name']}.json"
        if os.path.exists(fn): continue
        t = time.time()
        try:
            r = run_type(rec)
        except Exception as e:
            print('FAIL', rec['name'], repr(e), flush=True); continue
        json.dump(r, open(fn, 'w'))
        bs = max([l['dens'] for l in r['single']] or [0]); bd = max([l['dens'] for l in r['double']] or [0])
        print(rec['name'], f"share={rec['share']:.3f} rho_sparrow={rec.get('rho',0):.3f} single={bs:.3f} double={bd:.3f} time={time.time()-t:.0f}s", flush=True)
