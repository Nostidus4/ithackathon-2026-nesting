"""F18 (#78): critical chain of a compressed marker, from the duals of the length LP, and a neighbourhood search built on it.

Geometry: exact no-fit polygons (pyclipper, 1 um grid) between all piece types, so one contact = one linear row with a signed depth.
LP(P): min L + MU * sum(slack) over small translations of all pieces; a row n.(dq - dp) + s >= margin - gap per local contact. At a
compressed layout slack = 0, the row duals are contact forces, and the horizontal forces through any vertical cut add up to 1 (the
"critical path" flow). squeeze() repeats that LP with a trust region and an exact-penalty merit, from feasible OR overlapping layouts.

  diag    layouts.jsonl OUT   step 1 (duals) and step 2 (remove one piece, compact, length freed)
  search  layouts.jsonl OUT   step 4: arms eng (engine continuation), crit, rand, equal core-seconds from the same layout
"""
import sys, os, json, math, time, random, argparse, threading, pickle
sys.path.insert(0, '.')
import numpy as np
import pyclipper
import shapely
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from scipy.optimize import linprog
try: import highspy                       # about 1.7 times faster than through scipy
except ImportError: highspy = None
from scipy.sparse import coo_matrix
from server.core import Order, MarkerRun, Item, build_items, to_placements, rot
from server.polish import _polys, _check, _length, slp

SHARE = 10          # the no-fit polygons of an order are built once; each search is charged 1/SHARE of that time
EPS = .02           # a contact shallower than this counts as touching (mm)
SC = 1000.0; MU = 10.0; MARGIN = 5e-4; TOL = .006


CACHE = os.environ.get("F18_NFP", "")          # folder of prebuilt no-fit polygons, one file per order (op "nfp")


# ------------------------------------------------------------------ no-fit polygons
def _ring(V):
    """integer ring, counter-clockwise, no repeated points; edge vectors, edge angles, turn at the start of every edge"""
    V = V[np.any(V != np.roll(V, 1, 0), 1)]
    if (V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]).sum() < 0: V = V[::-1]
    d = np.roll(V, -1, 0) - V; th = np.arctan2(d[:, 1], d[:, 0]); turn = (th - np.roll(th, 1) + np.pi) % (2 * np.pi) - np.pi; return V, th, turn


def convolution(A, B):
    """closed curves whose winding number is the number of pieces of A & (x - B): the no-fit region is where it is not 0
    (Guibas, Ramshaw, Stolfi). An edge of one ring is run through at every vertex of the other whose turn covers its direction, backwards at
    concave vertices."""
    A, ta, ua = _ring(A); B, tb, ub = _ring(B); n, m = len(A), len(B); tb = tb + 1e-10; w = 2 * np.pi          # tiny turn: no equal directions
    def cover(phi, th, turn):                                                                                 # (edges, vertices): +1, -1, 0
        prev = np.roll(th, 1); return ((phi[:, None] - prev) % w < turn).astype(int) - ((phi[:, None] - th) % w < -turn).astype(int)
    out = {}
    i, j = np.nonzero(c := cover(ta, tb, ub)); s = c[i, j]
    for p, q, z in zip(i.tolist(), j.tolist(), s.tolist()):
        x, y = (p, q), ((p + 1) % n, q); out.setdefault(x if z > 0 else y, []).append(y if z > 0 else x)
    j, i = np.nonzero(c := cover(tb, ta, ua)); s = c[j, i]
    for p, q, z in zip(i.tolist(), j.tolist(), s.tolist()):
        x, y = (p, q), (p, (q + 1) % m); out.setdefault(x if z > 0 else y, []).append(y if z > 0 else x)
    paths = []
    while out:
        k = next(iter(out)); path = []
        while k in out:
            path.append(k); l = out[k]; k2 = l.pop()
            if not l: del out[k]
            k = k2
        if k != path[0]: raise ValueError("open convolution")
        ij = np.array(path); paths.append((A[ij[:, 0]] + B[ij[:, 1]]).tolist())
    return paths


class Geo:
    """types = (size, piece id, deg); nfp(a, b): t_b - t_a strictly inside <=> overlap"""
    def __init__(s, pp, W, name=None):
        s.W = W; s.v = {}; s.poly = {}; s.bb = {}; s._n = {}; s._e = {}; s._in = {}
        for it in pp:
            for d in (0, 180):
                k = (it.size, it.piece["id"], d)
                if k not in s.v:
                    s.v[k] = np.array(rot(it.piece["vertices"], d), float); s.poly[k] = Polygon(s.v[k]).buffer(0)
                    s.bb[k] = (*s.v[k].min(0), *s.v[k].max(0))
        f = f"{CACHE}/{name}.pkl"
        if CACHE and name and os.path.exists(f): c = pickle.load(open(f, "rb")); s._n, s._e, s.build_s = c["n"], c["e"], c["cpu_s"]
        else: s.build_s = 0.0

    def nfp(s, a, b):
        if (a, b) in s._n: return s._n[a, b]
        T = lambda k: (*k[:2], 180 - k[2]); src = next((q for q in ((b, a), (T(a), T(b)), (T(b), T(a))) if q in s._n), None)
        if src: g = s._n[src] if src == (T(b), T(a)) else shapely.affinity.scale(s._n[src], -1, -1, origin=(0, 0))      # half-turn of both and swap: point mirrors
        else:
            A = np.round(s.v[a] * SC).astype(np.int64); B = np.round(-s.v[b] * SC).astype(np.int64)
            pc = pyclipper.Pyclipper()                             # 0.3 ms a pair; same result as the union of all parallelograms within 4 um (4000 pairs)
            pc.AddPaths(convolution(A, B), pyclipper.PT_SUBJECT, True)
            tree = pc.Execute2(pyclipper.CT_UNION, pyclipper.PFT_NONZERO, pyclipper.PFT_NONZERO)
            ps = pyclipper.PolyTreeToPaths(tree); best = max((p for p in ps if pyclipper.Orientation(p)), key=pyclipper.Area)
            ext = Polygon(np.array(best) / SC).buffer(0); holes = []
            for p in ps:                                             # a hole is a real pocket only if the pieces do not overlap there
                if pyclipper.Orientation(p): continue
                h = Polygon(np.array(p) / SC).buffer(0)
                if h.is_empty or h.area < 1: continue
                q = h.representative_point()
                if s.poly[a].intersection(shapely.affinity.translate(s.poly[b], q.x, q.y)).area < 1e-3: holes.append(h)
            g = ext
            for h in holes: g = g.difference(h)
            if g.geom_type != "Polygon": g = max(g.geoms, key=lambda x: x.area)
        s._n[a, b] = g; return g

    def edges(s, a, b):
        """(E, 6): ax ay bx by, concave corner at the start / end; rings oriented with the forbidden side on the left"""
        if (a, b) not in s._e:
            g = shapely.geometry.polygon.orient(s.nfp(a, b), 1.0); out = []
            for r in [g.exterior, *g.interiors]:
                c = np.asarray(r.coords); c = c[np.r_[True, np.hypot(*(c[1:] - c[:-1]).T) > 1e-9]]
                c = c if np.allclose(c[0], c[-1]) else np.vstack([c, c[:1]]); d = c[1:] - c[:-1]; q = np.roll(d, 1, 0); d /= np.hypot(*d.T)[:, None]; q /= np.hypot(*q.T)[:, None]
                cc = q[:, 0] * d[:, 1] - q[:, 1] * d[:, 0] < -1e-9; out.append(np.column_stack([c[:-1], c[1:], cc, np.roll(cc, -1)]))
            s._e[a, b] = np.vstack(out)
        return s._e[a, b]

    def shrunk(s, a, b, h):
        if (a, b, h) not in s._in: s._in[a, b, h] = s.nfp(a, b).buffer(-h, join_style=2) if h else s.nfp(a, b)
        return s._in[a, b, h]


class Lay:
    """types K (list of keys) and translations T (N, 2)"""
    def __init__(s, geo, pp, P=None, K=None, T=None):
        s.g = geo; s.pp = pp
        if P is not None:
            s.K = [(it.size, it.piece["id"], int(round(p[1])) % 360) for it, p in zip(pp, P)]; s.T = np.array([[p[2], p[3]] for p in P], float)
        else: s.K = list(K); s.T = T.copy()
        s.sync()
    def sync(s): s.BB = np.array([s.g.bb[k] for k in s.K])
    def copy(s): return Lay(s.g, s.pp, K=s.K, T=s.T)
    def P(s): return [(i, float(k[2]), float(t[0]), float(t[1])) for i, (k, t) in enumerate(zip(s.K, s.T))]
    def box(s): return s.BB + np.hstack([s.T, s.T])
    def L(s): b = s.box(); return b[:, 2].max() - b[:, 0].min()
    def without(s, k): m = [i for i in range(len(s.K)) if i != k]; return Lay(s.g, [s.pp[i] for i in m], K=[s.K[i] for i in m], T=s.T[m])


def contacts(lay, thr):
    """rows p, q, nx, ny, g : gap g (negative = depth) along n, constraint n.(dq - dp) >= -g. One row per local distance minimum."""
    b = lay.box(); N = len(b); lo, hi = b[:, :2] - thr, b[:, 2:] + thr
    m = (lo[:, None, 0] < b[None, :, 2]) & (b[None, :, 0] < hi[:, None, 0]) & (lo[:, None, 1] < b[None, :, 3]) & (b[None, :, 1] < hi[:, None, 1])
    I, J = np.where(np.triu(m, 1))
    if not len(I): return np.zeros((0, 5))
    Es = [lay.g.edges(lay.K[i], lay.K[j]) for i, j in zip(I, J)]; cnt = np.array([len(e) for e in Es]); E = np.concatenate(Es); rep = np.repeat(np.arange(len(I)), cnt)
    E = E - np.tile(lay.T[J] - lay.T[I], 3)[rep] * (1, 1, 1, 1, 0, 0); ax, ay, bx, by = E[:, :4].T                        # edges seen from the relative position r
    cr = np.where((ay > 0) != (by > 0))[0]; dy = by[cr] - ay[cr]; ins = np.bincount(rep[cr], ax[cr] - ay[cr] * (bx[cr] - ax[cr]) / dy > 0, minlength=len(I)).astype(int) % 2 == 1
    near = (np.minimum(ax, bx) < thr) & (np.maximum(ax, bx) > -thr) & (np.minimum(ay, by) < thr) & (np.maximum(ay, by) > -thr)
    k = np.where(near | ins[rep])[0]                                                          # only edges within reach (all edges of overlapping pairs)
    if not len(k): return np.zeros((0, 5))
    E = E[k]; rep = rep[k]; a = E[:, :2]; d = E[:, 2:4] - a; ca = E[:, 4] > 0; cb = E[:, 5] > 0; L2 = (d * d).sum(1); ln = np.sqrt(L2); t = -(a * d).sum(1) / L2; v = -(a + np.clip(t, 0, 1)[:, None] * d); dist = np.hypot(v[:, 0], v[:, 1])
    side = (d[:, 1] * a[:, 0] - d[:, 0] * a[:, 1]) / ln; out = np.stack([d[:, 1], -d[:, 0]], 1) / ln[:, None]     # side > 0: forbidden side of this edge; out: outward normal
    rows = []; e = np.where((side <= EPS) & (dist < thr) & ((t > 0) | ca & (t * ln > -EPS)) & ((t < 1) | cb & ((t - 1) * ln < EPS)))[0]     # minima inside an edge; both edges of a concave corner in touch
    rows.append(np.column_stack([I[rep[e]], J[rep[e]], out[e], -side[e]]))
    order = np.lexsort((dist, rep)); r = rep[order]; first = order[np.r_[True, r[1:] != r[:-1]]]                      # nearest edge of every pair
    f1 = ins[rep[first]]; fo = first[~f1 & (dist[first] < thr) & ((t[first] <= 0) | (t[first] >= 1))]
    for f, sg in ((fo, 1), (first[f1], -1)):                                                                           # nearest point is a vertex / overlapping pairs
        if len(f): dd = dist[f]; rows.append(np.column_stack([I[rep[f]], J[rep[f]], np.where(dd[:, None] > 1e-6, sg * v[f] / np.maximum(dd, 1e-12)[:, None], out[f]), sg * dd]))
    return np.concatenate(rows)


def depth_sum(R):
    """sum over pairs of the penetration depth"""
    return -np.minimum(R[:, 4], 0).sum() if len(R) else 0.0


def solve(c, A, rhs, lo, hi):
    """min c x, A x <= rhs, lo <= x <= hi by the HiGHS dual simplex. Returns x, row duals (>= 0), reduced costs, or None"""
    if highspy is None:
        r = linprog(c, A_ub=A, b_ub=rhs, bounds=np.column_stack([lo, hi]), method="highs-ds")
        return None if r.status != 0 else (r.x, -r.ineqlin.marginals, r.lower.marginals + r.upper.marginals)
    h = highspy.Highs(); h.setOptionValue("output_flag", False); h.setOptionValue("threads", 1); h.setOptionValue("presolve", "off"); m = highspy.HighsLp()
    m.num_col_, m.num_row_ = A.shape[1], A.shape[0]; m.col_cost_ = c; m.col_lower_ = lo; m.col_upper_ = hi; m.row_lower_ = np.full(len(rhs), -np.inf); m.row_upper_ = rhs
    m.a_matrix_.format_ = highspy.MatrixFormat.kRowwise; m.a_matrix_.start_ = A.indptr; m.a_matrix_.index_ = A.indices; m.a_matrix_.value_ = A.data
    h.passModel(m); h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal: return None
    q = h.getSolution(); return np.array(q.col_value), -np.array(q.row_dual), np.array(q.col_dual)


def lp(lay, R, tr, jitter=None):
    """returns (dT, L_lp, slack sum, lam per row, residual of the piece balance taken by trust bounds). Only overlapping pairs get a slack,
    so dT = 0 is always feasible."""
    N = len(lay.T); M = len(R); b = lay.box(); W = lay.g.W; x0 = b[:, 0].min(); k = np.arange(M); p = R[:, 0].astype(int); q = R[:, 1].astype(int); sl = np.where(R[:, 4] < 0)[0]; ns = len(sl); nv = 2 * N + 1 + ns
    r1 = np.concatenate([k] * 4 + [sl] + [M + np.arange(N)] * 2); c1 = np.concatenate([2 * p, 2 * p + 1, 2 * q, 2 * q + 1, 2 * N + 1 + np.arange(ns), 2 * np.arange(N), np.full(N, 2 * N)])
    v1 = np.concatenate([R[:, 2], R[:, 3], -R[:, 2], -R[:, 3], -np.ones(ns), np.ones(N), -np.ones(N)])
    g = R[:, 4]; rhs = np.concatenate([np.where(g < 0, g - MARGIN, np.maximum(g - MARGIN, 0)), -(b[:, 2] - x0)])
    if jitter is not None: rhs[:M] += jitter
    A = coo_matrix((v1, (r1, c1)), shape=(M + N, nv)).tocsr(); T = np.broadcast_to(tr, (N,))
    lo = np.zeros(nv); hi = np.full(nv, np.inf); wallL = -(b[:, 0] - x0); wallB = -b[:, 1]; wallT = W - b[:, 3]
    lo[0:2 * N:2] = np.maximum(-T, wallL); hi[0:2 * N:2] = T; lo[1:2 * N:2] = np.maximum(-T, np.minimum(wallB, T)); hi[1:2 * N:2] = np.minimum(T, np.maximum(wallT, -T))
    c = np.zeros(nv); c[2 * N] = 1; c[2 * N + 1:] = MU
    s = solve(c, A, rhs, lo, hi)
    if s is None: return None
    x, lam, rc = s; rx, ry = rc[:2 * N:2], rc[1:2 * N:2]                                  # reduced cost > 0: at the lower bound; walls are real forces, trust bounds are not
    trb = np.abs(rx[rx < 0]).sum() + rx[(rx > 0) & (wallL < -T + 1e-9)].sum() + np.abs(ry[(ry < 0) & (wallT > T - 1e-9)]).sum() + ry[(ry > 0) & (wallB < -T + 1e-9)].sum()
    return x[:2 * N].reshape(-1, 2), x[2 * N], x[2 * N + 1:].sum(), lam, trb


def squeeze(lay, tr=4.0, iters=60, eps=1e-5, tmin=.02, deadline=None, ref=None):
    """SLP with exact penalty merit L + MU * depth. Returns (layout, L, depth)."""
    cur = lay.copy(); R = contacts(cur, 3 * tr + 1); dep = depth_sum(R); L = cur.L(); f = L + MU * dep; weak = 0
    for it in range(iters):
        if deadline and time.time() > deadline: break
        s = lp(cur, R, tr)
        if s is None: tr *= .5; continue
        n = cur.copy(); n.T += s[0]; Rn = contacts(n, 3 * tr * 1.5 + 1); dn = depth_sum(Rn); Ln = n.L(); fn = Ln + MU * dn; pred = f - (s[1] + MU * s[2])
        if fn < f - 1e-7:
            weak = weak + 1 if f - fn < eps * L else 0; good = fn < f - .5 * pred; cur, R, dep, L, f = n, Rn, dn, Ln, fn
            if good: tr = min(tr * 1.5, 25)
            else: tr *= .7; 
            R = R if good else contacts(cur, 3 * tr + 1)
        else: tr *= .35; R = contacts(cur, 3 * tr + 1)
        if tr < tmin or weak >= 3 or pred < eps * L * .1: break
        if ref and (it == 3 and f > ref * 1.02 or it == 6 and f > ref * 1.004 or it == 12 and f > ref * 1.002): break         # hopeless candidate: 9 of 10 later improvers are below these (measured)
    return cur, L, dep


def chain(lay, tr=.5, jitter=None, thr=None):
    """duals at a compressed layout. load[k] = horizontal force through piece k (cloth ends count), lam/rows of active contacts"""
    R = contacts(lay, thr or 3 * tr + 1); s = lp(lay, R, tr, jitter); lam = s[3]; M = len(R); N = len(lay.T); fx = np.abs(lam[:M] * R[:, 2]); load = np.zeros(N); lf = np.zeros(N); rf = np.zeros(N)
    p = R[:, 0].astype(int); q = R[:, 1].astype(int); fs = lam[:M] * R[:, 2]                 # force on q is +n, on p is -n
    for a, sg in ((p, -1), (q, 1)):
        np.add.at(lf, a, np.maximum(sg * fs, 0)); np.add.at(rf, a, np.maximum(-sg * fs, 0))  # pushed to the right / to the left
    rf += lam[M:]; load = np.maximum(lf, rf)
    return {"load": load, "rows": R, "lam": lam[:M], "edge": lam[M:], "gain": lay.L() - s[1], "tr_force": s[4]}


# ------------------------------------------------------------------ io
def load_layout(rec):
    o = Order.parse(json.load(open(f"data/{rec['name']}.json")), rec["name"]); by = {(p["size"], p["id"]): p for p in o.pieces}
    pp = [Item(s, by[s, i], [0.0, 180.0], [k]) for s, i, k in rec["pieces"]]; return o, pp, [tuple(p) for p in rec["P"]]


def valid(o, pp, P, n):
    from server.validate import validate
    raw = {"W": o.W, "pieces": o.pieces, "order": {s: int(c) for s, c in zip(o.sizes, n) if c}}
    return bool(validate(raw, {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(pp, P, 1)}, "free", {})["ok"])


# ------------------------------------------------------------------ steps 1 and 2
def cut_paths(lay, ch):
    """effective number of parallel force carriers per vertical cut (1 / sum of squared shares), over 40 cuts"""
    b = lay.box(); x0, x1 = b[:, 0].min(), b[:, 2].max(); out = []
    for x in np.linspace(x0, x1, 42)[1:-1]:
        w = ch["load"] * ((b[:, 0] < x) & (b[:, 2] > x)); w = w[w > 1e-9]
        if len(w): out.append(w.sum() ** 2 / (w * w).sum())
    return float(np.median(out))


def diag(rec, nrem=20, seed=0):
    o, pp, P = load_layout(rec); g = Geo(pp, o.W, o.name); lay = Lay(g, pp, P); t = time.time(); ar = np.array([g.poly[k].area for k in lay.K]); N = len(ar)
    sq, L, dep = squeeze(lay, 1.0, 100, 1e-6, .005); ch = chain(sq); w = ch["load"]; rnd = np.random.default_rng(seed); T1 = time.time() - t
    d = {"name": rec["name"], "k": rec["k"], "N": N, "L_in": rec["L"], "L": L, "depth": dep, "sq_s": T1, "tr_force": ch["tr_force"], "lp_gain": ch["gain"]}
    for th in (1e-6, .02, .1): d[f"n>{th}"] = float((w > th).mean()); d[f"area>{th}"] = float(ar[w > th].sum() / ar.sum())
    s = np.sort(w)[::-1]; d["n_half"] = float((np.searchsorted(np.cumsum(s), .5 * s.sum()) + 1) / N); d["n_90"] = float((np.searchsorted(np.cumsum(s), .9 * s.sum()) + 1) / N)
    d["paths"] = cut_paths(sq, ch); d["wmax"] = float(w.max()); crit = w > .02
    # other optimal duals of the same LP (1 um noise on the right-hand sides), and small physical shakes followed by squeeze
    J = lambda a, b: float((a & b).sum() / max((a | b).sum(), 1)); jac, cor, jac2, cor2, Ls = [], [], [], [], []; freq = np.zeros(N)
    for _ in range(8):
        w2 = chain(sq, jitter=rnd.uniform(0, 1e-3, len(contacts(sq, 2.5))))["load"]; jac.append(J(crit, w2 > .02)); cor.append(float(np.corrcoef(w, w2)[0, 1])); freq += w2 > .02
    d["always"] = float((freq == 8).mean()); d["ever"] = float((freq > 0).mean())
    for mm in (.3, .3, .3, 2, 2, 2):
        z = sq.copy(); z.T += rnd.normal(0, mm, z.T.shape); z, L2, dp = squeeze(z, 3.0, 60, 1e-5); w2 = chain(z)["load"]; jac2.append(J(crit, w2 > .02)); cor2.append(float(np.corrcoef(w, w2)[0, 1])); Ls.append(L2 - L)
    d.update(jac_noise=np.mean(jac), cor_noise=np.mean(cor), jac_03=np.mean(jac2[:3]), jac_2=np.mean(jac2[3:]), cor_03=np.mean(cor2[:3]), cor_2=np.mean(cor2[3:]), dL_03=np.mean(Ls[:3]), dL_2=np.mean(Ls[3:]))
    # step 2: remove one piece. critical = highest loads; control = load < .02, matched on area
    base = squeeze(sq, 4.0, 60, 1e-5)[1]; C = [int(k) for k in np.where(crit)[0]]; NC = [int(k) for k in np.where(~crit)[0]]; rows = []
    C = sorted(C, key=lambda k: -w[k]); C = C[:nrem // 2] + [int(x) for x in rnd.permutation(C[nrem // 2:])[:nrem - nrem // 2]]
    def freed(k): z, L2, dp = squeeze(sq.without(k), 4.0, 60, 1e-5); return base - L2 if dp < .01 else None
    done = {}
    for k in C:
        rows.append({"k": k, "crit": 1, "load": float(w[k]), "area": float(ar[k]), "freed": freed(k)})
        if not NC: continue
        m = min(NC, key=lambda j: abs(math.log(ar[j] / ar[k])) + (.15 if j in done else 0)); done[m] = done.get(m) or freed(m)
        rows.append({"k": m, "crit": 0, "load": float(w[m]), "area": float(ar[m]), "freed": done[m], "of": k})
    d["base"] = base; d["removal"] = rows; d["wall"] = time.time() - t; return d


# ------------------------------------------------------------------ steps 3 and 4
MOVES = ("relocate", "swap", "turn", "slide")


def holes(lay, k, deg, h):
    """places where piece k (turned to deg) overlaps every other piece by at most h: [(area, x, y, region)] translations"""
    g = lay.g; key = (*lay.K[k][:2], deg); b = g.bb[key]; B = lay.box(); x0, x1 = B[:, 0].min(), B[:, 2].max()
    if b[3] - b[1] > g.W: return []
    dom = box(x0 - b[0] - h, -b[1], x1 - b[2] + h, g.W - b[3]); obs = [shapely.affinity.translate(g.shrunk(lay.K[j], key, h), *lay.T[j]) for j in range(len(lay.K)) if j != k]
    f = dom.difference(unary_union([q for q in obs if not q.is_empty])); out = []
    for q in getattr(f, "geoms", [f]):
        if q.is_empty or q.geom_type != "Polygon": continue
        c = q.representative_point(); out.append((q.area, c.x, c.y, q))
    return out


def recentre(lay, k, key, cx, cy):
    b = lay.g.bb[key]; h = (b[3] - b[1]) / 2; cy = min(max(cy, h), lay.g.W - h); lay.K[k] = key; lay.BB[k] = b; lay.T[k] = (cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2)


def propose(lay, w, rnd, tabu, it, free_mode=True):
    """one candidate layout (usually with overlaps); w = selection weight of the pieces. Returns (layout, move, moved pieces) or None"""
    N = len(lay.K); ww = [0 if tabu.get(i, -1) >= it else x for i, x in enumerate(w)]
    if sum(ww) <= 0: return None
    k = rnd.choices(range(N), ww)[0]; m = rnd.choices(MOVES, (4, 3, 1 if free_mode else 0, 1))[0]; z = lay.copy(); b = lay.box(); c = (b[:, :2] + b[:, 2:]) / 2; key = lay.K[k]
    flip = lambda K: (*K[:2], 180 - K[2]) if free_mode else K
    if m == "turn": recentre(z, k, flip(key), *c[k]); return z, m, [k]
    if m == "slide": recentre(z, k, key, c[k][0], c[k][1] + rnd.choice((-1, 1)) * rnd.uniform(5, 150)); return z, m, [k]
    if m == "relocate":
        h = rnd.choice((3, 10, 25)); q = key if rnd.random() < .5 else flip(key); H = [x for x in holes(lay, k, q[2], h) if q != key or x[3].distance(Point(lay.T[k])) > 5]
        if not H: return None
        x = rnd.choices(H, [math.sqrt(v[0]) + 1 for v in H])[0]; z.K[k] = q; z.sync(); z.T[k] = x[1:3]; return z, m, [k]
    sz = np.array([(lay.g.bb[K][2] - lay.g.bb[K][0], lay.g.bb[K][3] - lay.g.bb[K][1]) for K in lay.K])
    r = sz / sz[k]; ok = [j for j in range(N) if j != k and lay.K[j][:2] != key[:2] and .6 < r[j, 0] < 1.0 and .6 < r[j, 1] < 1.15 and tabu.get(j, -1) < it]
    if not ok: return None
    j = rnd.choices(ok, [1 / (.05 + abs(1 - r[x]).sum()) for x in ok])[0]
    ka, kb = (key if rnd.random() < .5 else flip(key)), (lay.K[j] if rnd.random() < .5 else flip(lay.K[j])); recentre(z, k, ka, *c[j]); recentre(z, j, kb, *c[k]); return z, m, [k, j]


def norm(pp, P, dx=.01):
    x0 = min(p.bounds[0] for p in _polys(pp, P)); return [(int(k), r, tx - x0 + dx, ty) for k, r, tx, ty in P]


def engine(o, pp, P, width, secs, seed, ef, pinned=()):
    r = MarkerRun(o, pp, secs, seed, 1, ef, {"strip_width": width, "items": [list(x) for x in norm(pp, P)]}, pinned)
    kill = threading.Timer(secs + 15, r.stop); kill.start()
    try: res = r.run()
    finally: kill.cancel()
    return [tuple(x) for x in sorted((int(k), float(round(d) % 360), x, y) for k, d, x, y in res[1])] if res else None


def search(o, pp, P0, S, seed, arm="crit", batch=3, temp=.0012, patience=6, rep=3.0, engine_share=0.0, prune=1, log=None):
    """tabu search from P0 for S seconds of one core (wall time). arm: crit = pieces drawn by their load, rand = uniformly"""
    t0 = time.time(); rnd = random.Random(seed); g = Geo(pp, o.W, o.name); cur, L, dep = squeeze(Lay(g, pp, P0), 1.0); best, Lb = cur, L; L0 = L; tabu = {}; it = 0; fails = 0; te = 0.0; pend = []
    st = {m: [0, 0, 0] for m in (*MOVES, "engine")}; trace = [(0.0, L0)]; end = t0 + S - g.build_s / SHARE; ncand = 0; crit_n = []
    while time.time() < end - .05:
        it += 1; w = chain(cur)["load"]; crit_n.append(float((w > .02).mean())); w = np.where(w > .02, w, 0) if arm == "crit" else np.ones(len(w)); T = temp * (1 - (time.time() - t0) / S); C = []
        for _ in range(int(batch)):
            if time.time() > end: break
            c = propose(cur, w, rnd, tabu, it)
            if c is None: continue
            z, L1, d1 = squeeze(c[0], 12.0, 30, 5e-5, deadline=end, ref=L if prune else None); st[c[1]][0] += 1; ncand += 1
            if L1 + MU * d1 < L * 1.02: pend.append((L1 + MU * d1, c, z))
            if d1 < 2e-3:
                C.append((L1, c, z))
                if L1 < L * (1 - 2e-5): break
        ok = min(C, key=lambda x: x[0]) if C else None
        if ok and ok[0] < L * (1 + T):
            fails = 0 if ok[0] < L * (1 - 2e-5) else fails + 1; st[ok[1][1]][1] += 1; cur, L, _ = squeeze(ok[2], 2.0, 40, 1e-5, deadline=end)
            for k in ok[1][2]: tabu[k] = it + rnd.randint(4, 10)
        else: fails += 1
        if L < Lb - 1e-3:
            if ok: st[ok[1][1]][2] += 1
            best, Lb = cur, L; trace.append((time.time() - t0, L))
            if log: log(f"{time.time()-t0:6.1f} it{it} {ok[1][1] if ok else ''} {L:.2f}")
        if fails and pend and te < engine_share * (time.time() - t0) and time.time() + rep + .5 < end:     # the promising failures go to the engine, neighbours free
            _, c, z = min(pend, key=lambda x: x[0]); pend = []; mv = c[2]; b = z.box(); fr = set(mv)
            for k in mv: fr |= {int(j) for j in np.where((b[:, 0] < b[k, 2] + 30) & (b[:, 2] > b[k, 0] - 30) & (b[:, 1] < b[k, 3] + 30) & (b[:, 3] > b[k, 1] - 30))[0]}
            t1 = time.time(); E = engine(o, pp, z.P(), max(z.L(), L) * 1.0005 + .05, rep, seed * 1000 + it, .3, [k for k in range(len(pp)) if k not in fr]); st["engine"][0] += 1
            if E:
                y, L1, d1 = squeeze(Lay(g, pp, E), 4.0, 40, 1e-5)
                if d1 < 2e-3 and L1 < L * (1 + T): cur, L = y, L1; st["engine"][1] += 1; fails = 0
                if d1 < 2e-3 and L1 < Lb - 1e-3: best, Lb = y, L1; st["engine"][2] += 1; trace.append((time.time() - t0, L1))
            te += time.time() - t1
        if len(pend) > 40: pend = sorted(pend, key=lambda x: x[0])[:20]
        if fails >= patience: cur, L = best, Lb; fails = 0
    return best.P(), Lb, {"stats": st, "its": it, "cands": ncand, "engine_s": te, "trace": trace[-60:], "L_sq": L0, "crit_share": float(np.mean(crit_n or [0]))}


def finish(o, pp, P, P0):
    """LP shift of server/polish.py and exact length; never longer than P0"""
    c = []
    for Q in (P, P0):
        if Q is None: continue
        q = _polys(pp, Q)
        if max(_check(q, o.W)) <= TOL: c.append((_length(q), Q)); R = slp(pp, Q, o.W, 5)[0]; q = _polys(pp, R); c += [(_length(q), R)] if max(_check(q, o.W)) <= TOL else []
    return min(c, key=lambda x: x[0])


def run_arm(rec, arm, S, seed):
    """arm = name[;key=value...]: eng (engine continuation), crit / rand (search), mix (engine for `share` of S, then crit)"""
    o, pp, P = load_layout(rec); name, *kv = arm.split(";"); kw = {k: float(v) for k, v in (x.split("=") for x in kv)}; t = time.time(); info = {}
    d = {"name": rec["name"], "k": rec["k"], "arm": arm, "S": S, "seed": seed, "L0": rec["L"]}
    if name == "eng": Q = engine(o, pp, P, rec["L"] + .05, S, 9000 + seed, kw.get("ef", .4))
    elif name == "mix":
        e = S * kw.pop("share", .5); Q = finish(o, pp, engine(o, pp, P, rec["L"] + .05, e, 9000 + seed, .4), P); d["L_mid"] = Q[0]; Q, _, info = search(o, pp, Q[1], S - (time.time() - t), seed, "crit", **kw)
    else: Q, _, info = search(o, pp, P, S, seed, name, **kw)
    d["wall"] = time.time() - t; L, Q = finish(o, pp, Q, P); d.update(L=L, valid=valid(o, pp, Q, rec["n"]), **info); d["P"] = [list(x) for x in Q]; return d


def build_nfp(name):
    """all pairs of an order's pieces, one file"""
    o = Order.parse(json.load(open(f"data/{name}.json")), name); pp = [Item(z, p, [0.0, 180.0], [1]) for z in o.sizes for p in o.by_size[z]]; t = time.process_time(); g = Geo(pp, o.W); ks = list(g.v)
    for a in ks:
        for b in ks: g.edges(a, b)
    c = time.process_time() - t; os.makedirs(CACHE, exist_ok=True); pickle.dump({"n": g._n, "e": g._e, "cpu_s": c}, open(f"{CACHE}/{name}.pkl", "wb")); return name, len(ks), round(c, 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("op"); ap.add_argument("inp"); ap.add_argument("out"); ap.add_argument("--only", default=""); ap.add_argument("--arms", default="eng,crit,rand"); ap.add_argument("--S", type=float, default=120); ap.add_argument("--seeds", default="0"); ap.add_argument("--procs", type=int, default=1); a = ap.parse_args()
    from concurrent.futures import ProcessPoolExecutor, as_completed
    if a.op == "nfp":                                            # inp = comma list of orders
        with ProcessPoolExecutor(a.procs) as ex:
            for r in ex.map(build_nfp, a.inp.split(",")): print(*r, flush=True)
        sys.exit()
    recs = [json.loads(l) for l in open(a.inp)]; recs = [r for r in recs if not a.only or r["name"] in a.only.split(",")]
    if a.op == "diag":
        with ProcessPoolExecutor(a.procs) as ex:
          for d in ex.map(diag, recs):
            with open(a.out, "a") as f: f.write(json.dumps(d) + "\n")
            print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items() if k != "removal"}, flush=True)
    if a.op == "search":
        with ProcessPoolExecutor(a.procs) as ex:
            fs = [ex.submit(run_arm, r, arm, a.S, sd) for sd in map(int, a.seeds.split(",")) for r in recs for arm in a.arms.split(",")]
            for f in as_completed(fs):
                d = f.result()
                with open(a.out, "a") as fh: fh.write(json.dumps(d) + "\n")
                print({k: v for k, v in d.items() if k not in ("P", "trace")}, flush=True)
