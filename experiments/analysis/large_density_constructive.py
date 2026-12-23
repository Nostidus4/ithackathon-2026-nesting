"""V3-M2: constructive lower bounds on the density of LARGE piece types in a 1500 mm strip (offline, aggregate output only).

Per large type (area share >= 8 % of the kit):
  C1  plane lattice / double lattice (dimer P + rot180(P)+t) density, 1 mm gap, exact shapely validation
  C2  strip-commensurate periodic pattern: sub-pattern of an exact valid lattice whose pieces all lie in [0,1500]
      (horizontal lattice vector w = i a + j c is the period; rows spaced z_y; count per period at best y offset)
  C3  kit blocks (sections of different types slid together, exact distance >= 1.0)
Pipeline: raster screening (FFT no-fit maps, 2 mm) -> exact shapely shrink of the lattice -> exact strip count.
Never writes piece coordinates; only aggregate numbers (stdout / json in the scratchpad / csv of aggregates).
Run: OMP_NUM_THREADS=1 .venv/bin/python experiments/analysis/large_density_constructive.py --inst 596 --workers 2
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import argparse, json, math, time, itertools, sys
import numpy as np
from math import gcd
from PIL import Image, ImageDraw
from scipy.signal import fftconvolve
from scipy.spatial import ConvexHull
from shapely.geometry import Polygon, MultiPolygon
from shapely import affinity
import shapely

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data/official_repo/train")
H = 1500.0
GAP = 1.0
R_PX = 2.0           # raster pitch (mm) for screening
TMP = os.environ.get("M2_TMP", "/private/tmp/claude-501/s/553273331523/scratchpad/ld")


# ---------------------------------------------------------------- geometry helpers
def load(inst):
    d = json.load(open(f"{DATA}/set_{int(inst):06d}.json"))
    return [(Polygon(p["vertices"]), p["quantity"]) for p in d["pieces"]]


def orient(P0, theta):
    g = affinity.rotate(P0, theta, origin="centroid")
    x0, y0, _, _ = g.bounds
    return affinity.translate(g, -x0, -y0)


def pair_set(P0, theta):
    return orient(P0, theta), orient(P0, theta + 180.0)


def mask(g, pad):
    b = g.buffer(GAP / 2, quad_segs=3)
    x1, y1 = g.bounds[2], g.bounds[3]
    W = int(math.ceil(x1 / R_PX)) + 2 * pad + 2
    Hh = int(math.ceil(y1 / R_PX)) + 2 * pad + 2
    img = Image.new("1", (W, Hh))
    ImageDraw.Draw(img).polygon([(x / R_PX + pad, y / R_PX + pad) for x, y in b.exterior.coords], fill=1)
    return np.array(img, dtype=np.float32)


PAD = int(math.ceil(1.0 / R_PX)) + 1


def corr(MX, MY):
    """collision map: value[sy,sx] > .5  <=> Y shifted by (sx-(nxY-1), sy-(nyY-1)) px overlaps X"""
    C = fftconvolve(MX, MY[::-1, ::-1], mode="full")
    return C > 0.5


def place_union(MP, MQ, tx, ty):
    """union mask: P at origin, Q at pixel shift (tx,ty); returns mask and the origin shift (ox,oy) of canvas wrt P ref"""
    ox = min(0, tx); oy = min(0, ty)
    W = max(MP.shape[1], tx + MQ.shape[1]) - ox
    Hh = max(MP.shape[0], ty + MQ.shape[0]) - oy
    M = np.zeros((Hh, W), np.float32)
    M[-oy:-oy + MP.shape[0], -ox:-ox + MP.shape[1]] = MP
    M[ty - oy:ty - oy + MQ.shape[0], tx - ox:tx - ox + MQ.shape[1]] = np.maximum(
        M[ty - oy:ty - oy + MQ.shape[0], tx - ox:tx - ox + MQ.shape[1]], MQ)
    return M


# ---------------------------------------------------------------- raster lattice scan (rows horizontal, period wp)
def scan_wp(U, ny, nx, hmm, wp_hi, J=8):
    """U: full collision map of (motif, motif) autocorrelation, mask shape (ny,nx).  returns list of
    (det_px2, wp, delta, dy) for each wp (best delta)"""
    cy, cx = ny - 1, nx - 1
    Ny2, Nx2 = U.shape
    out = []
    # self spacing validity: smallest wp such that no collisions at k*wp, dy=0
    row0 = U[cy]
    for wp in range(4, wp_hi + 1):
        ks = np.arange(wp, cx + 1, wp)
        idx_p = cx + ks
        idx_m = cx - ks
        if row0[idx_p].any():
            continue
        pl = (-cx) % wp
        tot = pl + Nx2
        nb = -(-tot // wp)
        Z = np.zeros((Ny2, nb * wp), bool)
        Z[:, pl:pl + Nx2] = U
        F = Z.reshape(Ny2, nb, wp).any(axis=1)  # [y, cls]
        has = F.any(axis=0)
        rev = F[::-1].argmax(axis=0)
        top = Ny2 - 1 - rev
        T = np.where(has, top - cy + 1, -10**6).astype(np.int64)
        dl = np.arange(wp)
        dyr = T.copy().astype(float)
        for j in range(2, J + 1):
            dyr = np.maximum(dyr, T[(j * dl) % wp] / j)
        dyr = np.ceil(dyr).astype(np.int64)
        okm = dyr >= 1
        if not okm.any():
            continue
        dyv = np.where(okm, dyr, 10**9)
        dsel = int(dyv.argmin())
        out.append((wp * int(dyv[dsel]), wp, dsel, int(dyv[dsel])))
    return out


def best_local(out, key, k=3):
    """k best entries by key with spacing in wp>=3 px"""
    out = sorted(out, key=key)
    sel = []
    for o in out:
        if all(abs(o[1] - s[1]) >= 3 for s in sel):
            sel.append(o)
        if len(sel) >= k:
            break
    return sel


# ---------------------------------------------------------------- exact lattice validity / shrink
class Motif:
    """list of (polygon at reference position) already translated; one or two pieces"""
    def __init__(self, polys):
        self.polys = polys
        self.bb = np.array([p.bounds for p in polys])

    def valid(self, a, c, R=None):
        """lattice a=(wp,0), c=(cx,dy): all neighbour offsets i*a+j*c (every one whose bbox is within reach)"""
        polys = self.polys
        bb = self.bb
        W = bb[:, 2].max() - bb[:, 0].min()
        Hh = bb[:, 3].max() - bb[:, 1].min()
        wp = a[0]
        if wp <= 1 or abs(c[1]) < 2.0:
            return False
        Jm = int((Hh + 3) / abs(c[1])) + 1
        if Jm > 400:
            return False
        for j in range(-Jm, Jm + 1):
            oy = j * c[1]
            if abs(oy) > Hh + 2:
                continue
            i0 = int(math.floor((-W - 3 - j * c[0]) / wp)) - 1
            i1 = int(math.ceil((W + 3 - j * c[0]) / wp)) + 1
            for i in range(i0, i1 + 1):
                ox = i * wp + j * c[0]
                if abs(ox) > W + 2:
                    continue
                for k, pk in enumerate(polys):
                    for l, pl_ in enumerate(polys):
                        if i == 0 and j == 0 and k >= l:
                            continue
                        bk = bb[k]; bl = bb[l]
                        gx = max(bl[0] + ox - bk[2], bk[0] - (bl[2] + ox))
                        gy = max(bl[1] + oy - bk[3], bk[1] - (bl[3] + oy))
                        if max(gx, gy) >= GAP + 1e-9:
                            continue
                        if pk.distance(affinity.translate(pl_, ox, oy)) < GAP + 1e-7:
                            return False
        return True


def min_dy(motif, wp, cx, dy0, lo_step=0.25):
    a = (wp, 0.0)
    dy = dy0
    n = 0
    while not motif.valid(a, (cx, dy)):
        dy += 1.0
        n += 1
        if n > 40:
            return None
    for st in (1.0, 0.5, 0.25, 0.1):
        while dy - st > 0 and motif.valid(a, (cx, dy - st)):
            dy -= st
    return dy


def shrink(motif, wp, cx, dy, iters=12, verbose=False):
    """scale up until valid, then coordinate pattern search over (wp, cx) with exact minimal dy"""
    s = 1.0
    while not motif.valid((wp * s, 0.0), (cx * s, dy * s)):
        s += 0.002
        if s > 1.08:
            return None
    wp, cx, dy = wp * s, cx * s, dy * s
    dy = min_dy(motif, wp, cx, dy)
    if dy is None:
        return None
    best = wp * dy
    for step in (3.0, 1.5, 0.75, 0.4, 0.2):
        for _ in range(iters):
            imp = False
            for dwp, dcx in ((-step, 0), (0, step), (0, -step), (-step, step), (-step, -step), (step, 0), (step, step), (step, -step)):
                w2, c2 = wp + dwp, cx + dcx
                if w2 < 20:
                    continue
                d2 = min_dy(motif, w2, c2, dy + 2.0)
                if d2 is not None and w2 * d2 < best - 1e-6:
                    wp, cx, dy, best = w2, c2, d2, w2 * d2
                    imp = True
                    break
            if not imp:
                break
    return wp, cx % wp if False else cx, dy


# ---------------------------------------------------------------- exact strip count of a lattice
def ext_gcd(a, b):
    if b == 0:
        return (a, 1, 0)
    g, x, y = ext_gcd(b, a % b)
    return (g, y, x - (a // b) * y)


def strip_eval(motif_polys, A, a, c, wmax=3200.0, imax=5):
    """best strip density over horizontal period w = i a + j c; returns (density, info dict)"""
    verts = [np.array(p.exterior.coords)[:-1] for p in motif_polys]
    best = (0.0, None)
    ncell = len(motif_polys)
    for i in range(-imax, imax + 1):
        for j in range(0, imax + 1):
            if gcd(abs(i), j) != 1:
                continue
            w = np.array([i * a[0] + j * c[0], i * a[1] + j * c[1]])
            lw = float(np.hypot(*w))
            if lw > wmax or lw < 30:
                continue
            # complete basis: find k,l with i*l - j*k = 1
            kl = None
            for k_ in range(-15, 16):
                for l_ in range(-15, 16):
                    if i * l_ - j * k_ == 1:
                        kl = (k_, l_)
                        break
                if kl:
                    break
            if kl is None:
                continue
            k_, l_ = kl
            z = k_ * np.array(a) + l_ * np.array(c)
            al = math.atan2(w[1], w[0])
            ca, sa = math.cos(-al), math.sin(-al)
            zy = sa * z[0] + ca * z[1]
            if abs(zy) < 1.0:
                continue
            zy = abs(zy)
            ylo = []; yhi = []
            for v in verts:
                yy = sa * v[:, 0] + ca * v[:, 1]
                ylo.append(yy.min()); yhi.append(yy.max())
            cands = []
            for k in range(ncell):
                cands.append(((-ylo[k]) + 2e-6) % zy)
                cands.append(((H - yhi[k]) - 2e-6) % zy)
            for y0 in set(round(x_, 6) for x_ in cands):
                cnt = 0
                for k in range(ncell):
                    # rows v: y0 + v*zy + ylo_k >= -1e-9 and y0+v*zy+yhi_k <= H+1e-9
                    vmin = math.ceil((-ylo[k] - y0 - 1e-9) / zy)
                    vmax = math.floor((H - yhi[k] - y0 + 1e-9) / zy)
                    cnt += max(0, vmax - vmin + 1)
                dens = cnt * A / (lw * H)
                if dens > best[0]:
                    best = (dens, dict(i=i, j=j, period=lw, count=cnt, zy=zy, y0=y0, ang=math.degrees(al)))
    return best


# ---------------------------------------------------------------- per-type search
def hull_ratio(PV, QV, t, A2):
    pts = np.vstack([PV, QV + t])
    return A2 / ConvexHull(pts).volume


def screen_type(P0, thetas_s, thetas_d, ntd=4, rng=None, log=None):
    """returns list of candidate dicts (raster level)"""
    A = P0.area
    cands = []
    t0 = time.time()
    for th in thetas_s:
        P, Q = pair_set(P0, th)
        MP = mask(P, PAD)
        ny, nx = MP.shape
        U = corr(MP, MP)
        res = scan_wp(U, ny, nx, P.bounds[3], int(1.6 * max(P.bounds[2], P.bounds[3]) / R_PX))
        hP = P.bounds[3]
        for o in best_local(res, key=lambda o: o[0], k=3):
            dy_mm = o[3] * R_PX
            m = int((H - hP) // dy_mm) + 1 if hP <= H else 0
            cands.append(dict(kind="single", th=th, wp=o[1] * R_PX, cx=o[2] * R_PX, dy=dy_mm, n=1,
                              rho_plane=A / (o[1] * R_PX * dy_mm), rho_strip_est=m * A / (o[1] * R_PX * H)))
        for o in best_local(res, key=lambda o: -(int((H - hP) // (o[3] * R_PX)) + 1) * 1.0 / o[1] if hP <= H else 0, k=3):
            dy_mm = o[3] * R_PX
            m = int((H - hP) // dy_mm) + 1
            cands.append(dict(kind="single", th=th, wp=o[1] * R_PX, cx=o[2] * R_PX, dy=dy_mm, n=1,
                              rho_plane=A / (o[1] * R_PX * dy_mm), rho_strip_est=m * A / (o[1] * R_PX * H)))
    if log:
        log(f"  single screen {time.time()-t0:.0f}s")
    t0 = time.time()
    for th in thetas_d:
        P, Q = pair_set(P0, th)
        MP = mask(P, PAD); MQ = mask(Q, PAD)
        UPQ = corr(MP, MQ)  # Q shifted by (sx-(nxQ-1), sy-(nyQ-1))
        nyq, nxq = MQ.shape
        free = ~UPQ
        # contact positions: free pixels with a forbidden neighbour within 1 px (4-neigh); erode margin 1 px: require free in 3x3
        from scipy import ndimage
        fe = ndimage.binary_erosion(free, structure=np.ones((3, 3)), border_value=0)
        cont = fe & ndimage.binary_dilation(~free, structure=np.ones((5, 5)))  # within 2 px of forbidden
        ys, xs = np.nonzero(cont)
        if len(ys) == 0:
            continue
        sel = np.random.default_rng(1).choice(len(ys), size=min(400, len(ys)), replace=False)
        PV = np.array(P.exterior.coords)[:-1]; QV = np.array(Q.exterior.coords)[:-1]
        rk = []
        for k in sel:
            tx = xs[k] - (nxq - 1); ty = ys[k] - (nyq - 1)
            t = np.array([tx * R_PX, ty * R_PX])
            rk.append((hull_ratio(PV, QV, t, 2 * A), tx, ty))
        rk.sort(reverse=True)
        chosen = []
        for r_, tx, ty in rk:
            if all(math.hypot(tx - c[0], ty - c[1]) * R_PX > 25 for c in chosen):
                chosen.append((tx, ty, r_))
            if len(chosen) >= ntd:
                break
        for tx, ty, r_ in chosen:
            MD = place_union(MP, MQ, tx, ty)
            ny, nx = MD.shape
            U = corr(MD, MD)
            tt = (tx * R_PX, ty * R_PX)
            Qt = affinity.translate(Q, *tt)
            ub = P.union(Qt).bounds
            hD = ub[3] - ub[1]
            res = scan_wp(U, ny, nx, hD, int(1.6 * max(ub[2] - ub[0], hD) / R_PX))
            for o in best_local(res, key=lambda o: o[0], k=2) + best_local(
                    res, key=lambda o: -(int((H - hD) // (o[3] * R_PX)) + 1) / o[1] if hD <= H else 0, k=2):
                dy_mm = o[3] * R_PX
                m = int((H - hD) // dy_mm) + 1 if hD <= H else 0
                cands.append(dict(kind="double", th=th, t=tt, wp=o[1] * R_PX, cx=o[2] * R_PX, dy=dy_mm, n=2,
                                  hull=r_, rho_plane=2 * A / (o[1] * R_PX * dy_mm),
                                  rho_strip_est=m * 2 * A / (o[1] * R_PX * H)))
    if log:
        log(f"  double screen {time.time()-t0:.0f}s")
    return cands


def motif_of(P0, c):
    P, Q = pair_set(P0, c["th"])
    if c["kind"] == "single":
        return Motif([P])
    return Motif([P, affinity.translate(Q, *c["t"])])


def build_motif(P0, kind, th, t):
    P, Q = pair_set(P0, th)
    if kind == "single":
        return Motif([P]), P.bounds[3]
    Qt = affinity.translate(Q, t[0], t[1])
    ub = P.union(Qt).bounds
    return Motif([P, Qt]), ub[3] - ub[1]


def optimise(P0, c, mode, m_target=None, tlimit=40.0):
    """compass search on exact geometry.  params: th, wp, cx, [tx, ty].  dy is re-minimised exactly.
    mode 'plane': minimise wp*dy.  mode 'strip': minimise wp s.t. (m-1)*dy + h <= H (penalised)."""
    kind = c["kind"]
    p = dict(th=c["th"], wp=c["wp"], cx=c["cx"], dy=c["dy"])
    if kind == "double":
        p["tx"], p["ty"] = c["t"]
    names = list(p.keys())
    names.remove("dy")
    t_start = time.time()

    def ev(q, dy_guess):
        mo, h = build_motif(P0, kind, q["th"], (q.get("tx", 0), q.get("ty", 0)))
        if h > H:
            return None
        # scale-up fallback if invalid
        dy = min_dy(mo, q["wp"], q["cx"], dy_guess)
        if dy is None:
            return None
        if mode == "plane":
            f = q["wp"] * dy
        else:
            need = (m_target - 1) * dy + h
            f = q["wp"] * (1 + 4 * max(0.0, (need - H) / H)) + (1e4 if need > H + 40 else 0)
            f += 1e-3 * dy
        return f, dy

    # make start valid by scaling
    mo, h = build_motif(P0, kind, p["th"], (p.get("tx", 0), p.get("ty", 0)))
    s = 1.0
    while not mo.valid((p["wp"] * s, 0.0), (p["cx"] * s, p["dy"] * s)):
        s += 0.002
        if s > 1.1:
            return None
    p["wp"] *= s; p["cx"] *= s; p["dy"] *= s
    r = ev(p, p["dy"])
    if r is None:
        return None
    best, p["dy"] = r
    for st_th, st_l in ((2.0, 6.0), (1.0, 3.0), (0.5, 1.5), (0.25, 0.75), (0.1, 0.35), (0.04, 0.15)):
        for _ in range(60):
            if time.time() - t_start > tlimit:
                break
            imp = None
            for nm in names:
                stp = st_th if nm == "th" else st_l
                for sg in (-1, 1):
                    q = dict(p); q[nm] += sg * stp
                    if nm == "wp" and q[nm] < 20:
                        continue
                    r = ev(q, p["dy"] + 0.0)
                    if r is not None and r[0] < best - 1e-9 and (imp is None or r[0] < imp[0]):
                        imp = (r[0], r[1], q)
            if imp is None:
                break
            best, dy_, q = imp
            p = q; p["dy"] = dy_
    return p


def finalize(P0, p, kind, A):
    mo, h = build_motif(P0, kind, p["th"], (p.get("tx", 0), p.get("ty", 0)))
    n = len(mo.polys)
    out = dict(kind=kind, th=p["th"], wp=p["wp"], cx=p["cx"], dy=p["dy"], n=n, h=h)
    if kind == "double":
        out["t"] = (p["tx"], p["ty"])
    out["rho_plane_x"] = n * A / (p["wp"] * p["dy"])
    sd, info = strip_eval(mo.polys, A, (p["wp"], 0.0), (p["cx"], p["dy"]))
    out["rho_strip_x"] = sd
    out["strip_info"] = info
    return out


def refine_cand(P0, c, modes=("plane", "strip")):
    A = P0.area
    res = []
    if "plane" in modes:
        p = optimise(P0, c, "plane")
        if p is not None:
            res.append(finalize(P0, p, c["kind"], A) | dict(opt="plane"))
    if "strip" in modes:
        hP = c.get("h")
        mo, h = build_motif(P0, c["kind"], c["th"], c.get("t", (0, 0)))
        m_est = int((H - h) // c["dy"]) + 1
        for mt in (m_est + 1, m_est):
            if mt < 2:
                continue
            p = optimise(P0, c, "strip", m_target=mt)
            if p is not None:
                res.append(finalize(P0, p, c["kind"], A) | dict(opt=f"strip{mt}"))
    return res


def strip_pieces(motif_polys, a, c, info, xlo, xhi):
    """pieces (shapely) of the strip pattern defined by strip_info, with x-range of reference covering [xlo,xhi]"""
    i, j = info["i"], info["j"]
    kl = None
    for k_ in range(-15, 16):
        for l_ in range(-15, 16):
            if i * l_ - j * k_ == 1:
                kl = (k_, l_); break
        if kl: break
    k_, l_ = kl
    a = np.array(a, float); c = np.array(c, float)
    w = i * a + j * c
    z = k_ * a + l_ * c
    al = math.atan2(w[1], w[0])
    ca, sa = math.cos(-al), math.sin(-al)
    rot = lambda v: np.array([ca * v[0] - sa * v[1], sa * v[0] + ca * v[1]])
    z2 = rot(z)
    if z2[1] < 0:
        z2 = -z2
    lw = float(np.hypot(*w))
    z2 = np.array([z2[0] - round(z2[0] / lw) * lw, z2[1]])
    rp = [affinity.affine_transform(p_, [ca, -sa, sa, ca, 0, 0]) for p_ in motif_polys]
    out = []
    ylo = [p_.bounds[1] for p_ in rp]; yhi = [p_.bounds[3] for p_ in rp]
    zy = z2[1]
    vr = int(H / max(zy, 5.0)) + 6
    ur = int((xhi - xlo + 6000) / lw) + 30
    for v in range(-vr, vr):
        for u in range(-ur, ur):
            x0 = u * lw + v * z2[0]
            if x0 < xlo - 2500 or x0 > xhi + 2500:
                continue
            y0 = v * zy + info["y0"]
            for k, p_ in enumerate(rp):
                if y0 + ylo[k] >= -1e-7 and y0 + yhi[k] <= H + 1e-7:
                    out.append(affinity.translate(p_, x0, y0))
    return out, lw


def check_patch(pieces, xlo, xhi):
    """pieces whose bbox min-x lies in [xlo,xhi]; verify pairwise distance >= 1 (incl. neighbours outside window) and bounds"""
    from shapely.strtree import STRtree
    tree = STRtree(pieces)
    mind = 1e9
    bad = 0
    for g in pieces:
        b = g.bounds
        if not (xlo <= b[0] <= xhi):
            continue
        if b[1] < -1e-6 or b[3] > H + 1e-6:
            bad += 1
        for idx in tree.query(g.buffer(1.5)):
            o = pieces[idx]
            if o is g:
                continue
            d = g.distance(o)
            mind = min(mind, d)
            if d < GAP - 1e-6:
                bad += 1
    return mind, bad


def analyse_type(args):
    inst, ti, quick = args
    pcs = load(inst)
    P0 = pcs[ti][0]
    A = P0.area
    logf = open(f"{TMP}/log_{inst}_{ti}.txt", "w")

    def log(m):
        logf.write(m + "\n"); logf.flush()
    t0 = time.time()
    ths = np.arange(0, 180, 2.0 if not quick else 6.0)
    thd = np.arange(0, 180, 3.0 if not quick else 12.0)
    cands = screen_type(P0, ths, thd, ntd=6, log=log)
    log(f"screen done {time.time()-t0:.0f}s, {len(cands)} cands")
    npool = 24 if not quick else 4
    done = []
    for kind in ("single", "double"):
        ck = sorted([c for c in cands if c["kind"] == kind], key=lambda c: -c["rho_plane"])
        pool = []
        for c in ck:
            if all(abs(c["th"] - q["th"]) > 1.5 or abs(c["wp"] - q["wp"]) > 5 or c.get("t") != q.get("t") for q in pool):
                pool.append(c)
            if len(pool) >= npool:
                break
        for c in pool:
            t1 = time.time()
            rs = refine_cand(P0, c, modes=("plane",))
            for r in rs:
                done.append(r)
                log(f"{kind} th0={c['th']} plane: {r['rho_plane_x']:.4f} strip {r['rho_strip_x']:.4f} th={r['th']:.2f} ({time.time()-t1:.1f}s)")
    # strip-mode polish for the best few by strip density
    top = sorted(done, key=lambda r: -r["rho_strip_x"])[:6 if not quick else 2]
    for r0 in top:
        c = dict(kind=r0["kind"], th=r0["th"], wp=r0["wp"], cx=r0["cx"], dy=r0["dy"])
        if r0["kind"] == "double":
            c["t"] = r0["t"]
        rs = refine_cand(P0, c, modes=("strip",))
        for r in rs:
            done.append(r)
            log(f"polish {r['kind']} {r['opt']}: plane {r['rho_plane_x']:.4f} strip {r['rho_strip_x']:.4f}")
    # verify best strip patterns on a patch
    done.sort(key=lambda r: -r["rho_strip_x"])
    verified = []
    for r in done[:4]:
        mo, h = build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
        info = r["strip_info"]
        xlo, xhi = 0.0, 3 * info["period"]
        pcs_ = strip_pieces(mo.polys, (r["wp"], 0.0), (r["cx"], r["dy"]), info, xlo - 3000, xhi + 3000)[0]
        pcs_ = [g for g in pcs_ if xlo - 2000 <= g.bounds[0] <= xhi + 2000]
        inner = [g for g in pcs_ if xlo <= g.bounds[0] <= xhi]
        md, bad = check_patch(pcs_, xlo, xhi)
        r["patch"] = dict(n=len(inner), min_dist=md, violations=bad, n3=len(inner))
        r["patch_density_check"] = len(inner) * A / (3 * info["period"] * H)
        log(f"patch {r['kind']} strip {r['rho_strip_x']:.4f}: n_in_3_periods={len(inner)}, min_dist={md:.4f}, violations={bad}, density_check={r['patch_density_check']:.4f}")
        verified.append(r)
    res = dict(inst=inst, ti=ti, A=A, raster_best_plane=max(c["rho_plane"] for c in cands) if cands else None,
               refined=sorted(done, key=lambda r: -r["rho_strip_x"])[:30], best_plane=max((r["rho_plane_x"] for r in done), default=None),
               best_plane_single=max((r["rho_plane_x"] for r in done if r["kind"] == "single"), default=None),
               best_plane_double=max((r["rho_plane_x"] for r in done if r["kind"] == "double"), default=None),
               best_strip_single=max((r["rho_strip_x"] for r in done if r["kind"] == "single"), default=None),
               best_strip_double=max((r["rho_strip_x"] for r in done if r["kind"] == "double"), default=None),
               verified=verified, time=time.time() - t0)
    json.dump(res, open(f"{TMP}/res_{inst}_{ti}.json", "w"), default=float)
    return res


# ---------------------------------------------------------------- C3: kit blocks from sections
def section(P0, r, count, flip=False):
    """`count` consecutive pieces (x order) of the strip pattern r; returns (pieces shifted so minx=0, extent) best start phase"""
    mo, h = build_motif(P0, r["kind"], r["th"], r.get("t", (0, 0)))
    info = r["strip_info"]
    per = info["period"]
    nper = info["count"]
    X = (count / max(nper, 1) + 3) * per
    ps, lw = strip_pieces(mo.polys, (r["wp"], 0.0), (r["cx"], r["dy"]), info, 0.0, X)
    ps = sorted([g for g in ps if -per <= g.bounds[0] <= X + per], key=lambda g: g.bounds[0])
    best = None
    for s0 in range(0, len(ps) - count):
        # starting inside a period; restrict to the first period's worth of starts
        if ps[s0].bounds[0] > ps[0].bounds[0] + per + 1:
            break
        sel = ps[s0:s0 + count]
        x0 = min(g.bounds[0] for g in sel); x1 = max(g.bounds[2] for g in sel)
        if best is None or x1 - x0 < best[0]:
            best = (x1 - x0, sel, x0)
    ext, sel, x0 = best
    sel = [affinity.translate(g, -x0, 0) for g in sel]
    if flip:
        sel = [affinity.rotate(g, 180, origin=(ext / 2, H / 2)) for g in sel]
    return sel, ext


def slide_in(prev, sec, start_x):
    """smallest x offset for sec (x-translation) such that dist(prev, sec) >= GAP; approach from the right"""
    if not prev:
        return 0.0
    pm = shapely.union_all(prev) if len(prev) > 1 else prev[0]
    x = max(g.bounds[2] for g in prev) + 5.0
    step = 8.0
    last_ok = x
    while x > -1000:
        sh = [affinity.translate(g, x, 0) for g in sec]
        if min(pm.distance(g) for g in sh) >= GAP - 1e-9:
            last_ok = x
            x -= step
        else:
            break
    lo, hi = x, last_ok
    for _ in range(14):
        mid = (lo + hi) / 2
        sh = [affinity.translate(g, mid, 0) for g in sec]
        if min(pm.distance(g) for g in sh) >= GAP:
            hi = mid
        else:
            lo = mid
    return hi + 1e-4


def assemble(secs, order, flips):
    placed = []
    for idx, fl in zip(order, flips):
        sec, ext = secs[idx][fl]
        x = slide_in(placed, sec, 0)
        placed += [affinity.translate(g, x, 0) for g in sec]
    L = max(g.bounds[2] for g in placed) - min(g.bounds[0] for g in placed)
    return placed, L


def section_options(P0, q, k, cands, nvar=4):
    """options (pieces, extent, descr) for one type: pattern variants (ranked by section extent among the top-14
    by strip density, plus the densest) x flip x y-shift"""
    pool = []
    seen = []
    for r in cands:
        key = (r["kind"], round(r["th"], 0), round(r["wp"], -1))
        if key in seen:
            continue
        seen.append(key)
        pool.append(r)
        if len(pool) >= 14:
            break
    scored = []
    for r in pool:
        sel, ext = section(P0, r, q * k, False)
        scored.append((ext, r))
    scored.sort(key=lambda x: x[0])
    chosen = [r for _, r in scored[:nvar]]
    if pool[0] not in chosen:
        chosen.append(pool[0])
    opts = []
    for r in chosen:
        for fl in (False, True):
            sel, ext = section(P0, r, q * k, fl)
            mb = min(g.bounds[1] for g in sel); mt = max(g.bounds[3] for g in sel)
            for name, dy in (("flushbottom", -mb), ("centre", (H - mt - mb) / 2.0), ("flushtop", H - mt)):
                if dy < -mb - 1e-9 or mt + dy > H + 1e-9:
                    continue
                opts.append(([affinity.translate(g, 0, dy) for g in sel], ext, (r["kind"], round(r["th"], 1), round(r["rho_strip_x"], 4), fl, name)))
    return opts


def verify_layout(placed):
    from shapely.strtree import STRtree
    tree = STRtree(placed)
    md = 1e9; bad = 0
    for g in placed:
        b = g.bounds
        if b[1] < -1e-6 or b[3] > H + 1e-6:
            bad += 1
        for idx in tree.query(g.buffer(1.5)):
            o = placed[idx]
            if o is g:
                continue
            d = g.distance(o); md = min(md, d)
            if d < GAP - 1e-6:
                bad += 1
    return md, bad


def block(inst, types, best, k, budget=120, seed=0, nvar=4):
    import random
    rnd = random.Random(seed)
    pcs = load(inst)
    opts = {ti: section_options(pcs[ti][0], pcs[ti][1], k, best[ti], nvar) for ti in types}

    def build(order, choice):
        placed = []
        for ti in order:
            sec = opts[ti][choice[ti]][0]
            x = slide_in(placed, sec, 0)
            placed += [affinity.translate(g, x, 0) for g in sec]
        L = max(g.bounds[2] for g in placed) - min(g.bounds[0] for g in placed)
        return L, placed

    order = sorted(types, key=lambda ti: -pcs[ti][0].area)
    # start: first option (best variant, no flip, flushbottom)
    choice = {ti: 0 for ti in types}
    cur, placed = build(order, choice)
    bestv = (cur, list(order), dict(choice), placed)
    for _ in range(budget):
        o2 = list(bestv[1]); c2 = dict(bestv[2])
        if rnd.random() < 0.35 and len(o2) > 1:
            a_, b_ = rnd.sample(range(len(o2)), 2)
            o2[a_], o2[b_] = o2[b_], o2[a_]
        else:
            ti = rnd.choice(types)
            c2[ti] = rnd.randrange(len(opts[ti]))
        L, pl = build(o2, c2)
        if L < bestv[0] - 1e-9:
            bestv = (L, o2, c2, pl)
    L, order, choice, placed = bestv
    md, bad = verify_layout(placed)
    return dict(L=L, order=order, choice={ti: opts[ti][choice[ti]][2] for ti in types}, min_dist=md, violations=bad,
                npieces=len(placed), sections={ti: opts[ti][choice[ti]][1] for ti in types}, placed=placed)


# ---------------------------------------------------------------- C4 / C5 helpers and the per-instance driver
SOLVER_N = {"596": 15, "227": 13, "232": 12, "441": 22, "295": 33}   # n_300s / best known, upper_bounds.csv


def max_inscribed_radius(g):
    from shapely.ops import polylabel
    pt = polylabel(g, tolerance=0.05)
    return g.exterior.distance(pt)


def void_stats(placed, Lx, small_polys, k_kits, pxmm=2.0):
    """rasterise the layout in [0,Lx]x[0,H]; void = not covered by a piece (no gap added)."""
    from scipy import ndimage
    W = int(Lx / pxmm) + 1; Hh = int(H / pxmm)
    img = Image.new("1", (W, Hh))
    dr = ImageDraw.Draw(img)
    for g in placed:
        dr.polygon([(x / pxmm, y / pxmm) for x, y in g.exterior.coords], fill=1)
    occ = np.array(img, bool)
    void = ~occ
    edt = ndimage.distance_transform_edt(void) * pxmm
    total_void = void.sum() * pxmm * pxmm
    out = dict(void_area=total_void, void_frac=void.mean())
    # area of void where a disc of radius rho fits (opening)
    def opening_area(rho):
        cen = edt >= rho
        if not cen.any():
            return 0.0
        d2 = ndimage.distance_transform_edt(~cen) * pxmm
        return float(((d2 <= rho) & void).sum()) * pxmm * pxmm
    out["opening"] = {rho: opening_area(rho) for rho in (5, 10, 20, 40, 80)}
    small = []
    for ti, g, q in small_polys:
        r_in = max_inscribed_radius(g)
        abuf = g.buffer(GAP / 2, quad_segs=8).area
        need = q * k_kits * abuf
        small.append(dict(t=ti, A=g.area, q=q, r_in=r_in, need=need, open_area=opening_area(r_in + GAP)))
    out["small"] = small
    return out


def run_instance(inst, ks=(2, 4, 8, 16), budget=120):
    pcs = load(inst)
    tot = sum(g.area * q for g, q in pcs)
    types = [i for i, (g, q) in enumerate(pcs) if g.area * q / tot >= 0.08]
    best = {}
    rows = []
    for ti in types:
        r = json.load(open(f"{TMP}/res_{inst}_{ti}.json"))
        best[ti] = sorted(r["refined"], key=lambda x: -x["rho_strip_x"])
        P0, q = pcs[ti]
        A = P0.area
        hullfill = A / P0.convex_hull.area
        abuf = P0.buffer(GAP / 2, quad_segs=16).area
        b = best[ti][0]
        v = r["verified"][0] if r["verified"] else {}
        rows.append(dict(inst=inst, type=ti, qty=q, area=A, share=A * q / tot, hullfill=hullfill, band_ratio=abuf / A,
                         plane_single=r["best_plane_single"], plane_double=r["best_plane_double"],
                         strip_single=r["best_strip_single"], strip_double=r["best_strip_double"],
                         strip_best=b["rho_strip_x"], strip_best_kind=b["kind"], strip_period=b["strip_info"]["period"],
                         strip_count=b["strip_info"]["count"], patch_min_dist=v.get("patch", {}).get("min_dist"),
                         patch_violations=v.get("patch", {}).get("violations")))
    # asymptotic per-kit length of the large set (full periods, no end losses)
    lam = {ti: pcs[ti][0].area / (best[ti][0]["rho_strip_x"] * H) for ti in types}      # mm of strip length per piece
    ell = sum(pcs[ti][1] * lam[ti] for ti in types)
    Alarge = sum(pcs[ti][0].area * pcs[ti][1] for ti in types)
    Alarge_buf = sum(pcs[ti][0].buffer(GAP / 2, quad_segs=16).area * pcs[ti][1] for ti in types)
    res = dict(inst=inst, types=types, rows=rows, ell_asym=ell, rho_asym=Alarge / (ell * H),
               rho_asym_gap=Alarge_buf / (ell * H), A_large=Alarge, A_kit=tot, small_share=1 - Alarge / tot)
    # finite blocks
    blocks = {}
    for k in ks:
        t0 = time.time()
        b = block(inst, types, best, k, budget=budget)
        blocks[k] = dict(L=b["L"], min_dist=b["min_dist"], violations=b["violations"], npieces=b["npieces"],
                         rho=k * Alarge / (H * b["L"]), rho_gap=k * Alarge_buf / (H * b["L"]), order=b["order"],
                         t=time.time() - t0)
        print(inst, "k", k, "L", round(b["L"], 1), "rho", round(blocks[k]["rho"], 4), "viol", b["violations"], flush=True)
    res["blocks"] = blocks
    ksort = sorted(blocks)
    if len(ksort) >= 2:
        k1, k2 = ksort[-2], ksort[-1]
        slope = (blocks[k2]["L"] - blocks[k1]["L"]) / (k2 - k1)
        res["slope_fit"] = slope
        res["overhead_fit"] = blocks[k2]["L"] - slope * k2
    res["overhead_vs_asym"] = blocks[ksort[-1]]["L"] - ell * ksort[-1]
    # void analysis at k = solver n kits (smalls = non-large types)
    n_s = SOLVER_N[inst]
    kk = min(n_s, max(ksort)) if n_s in ksort else n_s
    b = block(inst, types, best, n_s, budget=budget)
    res["layout_n"] = dict(k=n_s, L=b["L"], violations=b["violations"], min_dist=b["min_dist"], rho=n_s * Alarge / (H * b["L"]))
    small_polys = [(i, g, q) for i, (g, q) in enumerate(pcs) if i not in types]
    Lx = max(6000.0, b["L"])
    vs = void_stats(b["placed"], 6000.0, small_polys, n_s)
    res["voids"] = vs
    json.dump(res, open(f"{TMP}/final_{inst}.json", "w"), default=float)
    return res


def capacity_rows(r):
    """kits per 6000 mm sheet implied by the constructions (large skeleton + smalls cost model)"""
    n_s = SOLVER_N[r["inst"]]
    ell = r["ell_asym"]; sh = r["small_share"]
    ell_tot = ell * (1 + 0.65 * sh / (1 - sh))         # assumption: smalls cost 0.65 x their area share in length (D2)
    out = dict(ell_large=ell, ell_total_cost065=ell_tot, solver_n=n_s)
    for tag, o in (("meas", r["overhead_vs_asym"]), ("o300", 300.0), ("o0", 0.0)):
        out[f"cap_large_only_{tag}"] = math.floor((6000 - o) / ell)
        out[f"cap_smalls_free_{tag}"] = math.floor((6000 - o) / ell)
        out[f"cap_smalls_065_{tag}"] = math.floor((6000 - o) / ell_tot)
    out["breakeven_overhead_smalls_free"] = 6000 - (n_s + 1) * ell
    out["breakeven_overhead_smalls_065"] = 6000 - (n_s + 1) * ell_tot
    out["layout_n_L"] = r["layout_n"]["L"]
    return out


def write_csv(path, insts):
    import csv
    rows = []
    for inst in insts:
        f = f"{TMP}/final_{inst}.json"
        if not os.path.exists(f):
            continue
        r = json.load(open(f))
        for x in r["rows"]:
            rows.append(dict(row="type", **{k: (round(v, 5) if isinstance(v, float) else v) for k, v in x.items()}))
        for k, b in sorted(r["blocks"].items(), key=lambda kv: int(kv[0])):
            rows.append(dict(inst=inst, row="block", k=k, L=round(b["L"], 1), rho_raw=round(b["rho"], 4), rho_gap=round(b["rho_gap"], 4),
                             min_dist=round(b["min_dist"], 4), violations=b["violations"]))
        cap = capacity_rows(r)
        rows.append(dict(inst=inst, row="kit", rho_asym_raw=round(r["rho_asym"], 4), rho_asym_gap=round(r["rho_asym_gap"], 4),
                         small_share=round(r["small_share"], 4), slope_fit=round(r.get("slope_fit", 0), 1),
                         overhead_fit=round(r.get("overhead_fit", 0), 1), overhead_vs_asym=round(r["overhead_vs_asym"], 1),
                         **{k: (round(v, 1) if isinstance(v, float) else v) for k, v in cap.items()}))
        v = r["voids"]
        rows.append(dict(inst=inst, row="void", k=r["layout_n"]["k"], void_frac=round(v["void_frac"], 4), void_area=round(v["void_area"]),
                         layout_L=round(r["layout_n"]["L"], 1), layout_rho_raw=round(r["layout_n"]["rho"], 4),
                         **{f"open_r{int(float(rho))}": round(a) for rho, a in v["opening"].items()}))
        for sm in v["small"]:
            rows.append(dict(inst=inst, row="small", type=sm["t"], area=round(sm["A"], 1), qty=sm["q"], r_in=round(sm["r_in"], 2),
                             need_area_gap=round(sm["need"]), open_area_rin=round(sm["open_area"])))
    keys = []
    for x in rows:
        for k in x:
            if k not in keys:
                keys.append(k)
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inst", default="596")
    ap.add_argument("--types", default="")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--ks", default="2,4,8,16")
    a = ap.parse_args()
    if a.csv:
        write_csv(os.path.join(ROOT, "results/dataset_analysis/large_density_constructive.csv"), ["596", "227", "232", "441", "295"])
        sys.exit(0)
    if a.final:
        r = run_instance(a.inst, ks=tuple(int(x) for x in a.ks.split(",")))
        print(json.dumps({k: v for k, v in r.items() if k not in ("rows", "voids")}, default=float))
        sys.exit(0)
    pcs = load(a.inst)
    tot = sum(g.area * q for g, q in pcs)
    types = [int(x) for x in a.types.split(",")] if a.types else [i for i, (g, q) in enumerate(pcs) if g.area * q / tot >= 0.08]
    print("large types", types)
    from multiprocessing import Pool
    with Pool(a.workers) as pool:
        for r in pool.imap_unordered(analyse_type, [(a.inst, ti, a.quick) for ti in types]):
            print(r["inst"], r["ti"], "time", round(r["time"]), "plane s/d", r["best_plane_single"], r["best_plane_double"],
                  "strip s/d", r["best_strip_single"], r["best_strip_double"], flush=True)
