"""Overlap-minimisation (GLS separation local search) solver for kit nesting.
Core in C (ovl.c, ctypes); Python orchestrates the decision loop n -> n+step."""
import ctypes, os, subprocess, sys, time, math, tempfile, shutil
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely import STRtree

from nesting import Solution
from nesting.geometry import outer_offset

HERE = os.path.dirname(os.path.abspath(__file__))
R_OFF = 0.5 + 1e-4
NA = 720                      # angle grid: 0.5 degree  (continuous mode)
_lib = None
STATS = {}


def _load():
    global _lib
    if _lib is not None:
        return _lib
    src = os.path.join(HERE, "ovl.c")
    so = os.path.join(HERE, "libovl_h1.dylib")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        tmp = so + ".%d.tmp" % os.getpid()
        subprocess.check_call(["clang", "-O2", "-shared", "-fPIC", "-o", tmp, src])
        os.replace(tmp, so)
    L = ctypes.CDLL(so)
    dp = ctypes.POINTER(ctypes.c_double); ip = ctypes.POINTER(ctypes.c_int)
    L.add_type.argtypes = [ctypes.c_int, dp, ctypes.c_int, dp, ctypes.c_int, dp]
    L.set_container.argtypes = [ctypes.c_double, ctypes.c_double, ctypes.c_int]
    L.set_allowed.argtypes = [ctypes.c_int, ip]
    L.init_state.argtypes = [ctypes.c_int, ctypes.c_double]
    L.load_state.argtypes = [ctypes.c_int, ip, ip, dp, dp]
    L.get_state.argtypes = [ip, dp, dp]
    L.insert_piece.argtypes = [ctypes.c_int, ctypes.c_int]
    L.separate.argtypes = [ctypes.c_double, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, dp]
    L.separate.restype = ctypes.c_double
    L.total_overlap.restype = ctypes.c_double
    L.compact_left.argtypes = [ctypes.c_int, ctypes.c_double]; L.compact_left.restype = ctypes.c_double
    L.set_len.argtypes = [ctypes.c_double]; L.scale_x.argtypes = [ctypes.c_double]
    L.max_x.restype = ctypes.c_double
    L.seed_rng.argtypes = [ctypes.c_uint64]
    L.get_counter.argtypes = [ctypes.c_int]; L.get_counter.restype = ctypes.c_longlong
    _lib = L
    return L


def _dp(a): return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
def _ip(a): return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))


def set_roff(r):
    global R_OFF
    R_OFF = r


def make_shape(poly, tol):
    """Conservative offset polygon (contains orig (+) disk(r)), few vertices."""
    q = outer_offset(poly, R_OFF, 2)
    if tol <= 0:
        return q
    S = Polygon(q).simplify(tol, preserve_topology=True)
    T = outer_offset(np.asarray(S.exterior.coords)[:-1], tol * 1.001 + 1e-9, 2)
    if Polygon(T).buffer(1e-9).contains(Polygon(q)):
        return T
    return q


def make_poles(T, kmax=12):
    P = Polygon(T)
    minx, miny, maxx, maxy = P.bounds
    h = max(maxx - minx, maxy - miny) / 70.0
    gx, gy = np.meshgrid(np.arange(minx + h / 2, maxx, h), np.arange(miny + h / 2, maxy, h))
    pts = np.column_stack([gx.ravel(), gy.ravel()])
    ins = shapely.contains_xy(P, pts[:, 0], pts[:, 1])
    pts = pts[ins]
    if len(pts) == 0:
        c = np.array(P.representative_point().coords[0]); return np.array([[c[0], c[1], 0.01]])
    d = shapely.distance(shapely.points(pts), P.exterior)
    out = []
    alive = np.ones(len(pts), bool)
    d0 = d.max()
    while len(out) < kmax:
        dd = np.where(alive, d, -1)
        k = int(dd.argmax())
        if dd[k] < max(0.07 * d0, 1.0) and out:
            break
        r = dd[k] * (1 - 1e-6) - 1e-9
        out.append((pts[k, 0], pts[k, 1], r))
        alive &= np.hypot(pts[:, 0] - pts[k, 0], pts[:, 1] - pts[k, 1]) > 0.8 * dd[k]
        if not alive.any():
            break
    return np.array(out)


class Ctx:
    pass


def prepare(inst, cfg):
    L = _load()
    ctx = Ctx()
    L.reset_types()
    L.set_container(inst.L, inst.W, NA)
    mode = cfg.get("rot", "cont")
    if mode == "cont":
        al = list(range(NA))
    elif mode == "d2":
        al = [0, NA // 2]
    else:
        al = [0, NA // 4, NA // 2, 3 * NA // 4]
    arr = np.array(al, dtype=np.int32)
    L.set_allowed(len(al), _ip(arr))
    ctx.shapes = []
    dims = []
    for t in inst.pieces:
        S = make_shape(t.polygon, cfg.get("tol", 0.2))
        Pk = make_poles(S, cfg.get("kmax", 12))
        G = t.centroid
        S0 = np.ascontiguousarray(S - G); O0 = np.ascontiguousarray(t.polygon - G)
        Pk0 = np.ascontiguousarray(Pk - np.array([G[0], G[1], 0.0]))
        L.add_type(len(S0), _dp(S0), len(O0), _dp(O0), len(Pk0), _dp(Pk0))
        ctx.shapes.append(S0)
        b = S0.max(0) - S0.min(0); dims.append(0.5 * (b[0] + b[1]))
    ctx.cell = max(40.0, float(np.median(dims)) * cfg.get("cellf", 1.0))
    ctx.L = L
    return ctx


def pieces_of_kit(inst):
    order = sorted(range(len(inst.pieces)), key=lambda i: -inst.pieces[i].area)
    lst = []
    for ti in order:
        lst += [ti] * inst.pieces[ti].quantity
    return lst


def get_snapshot(ctx, types):
    n = len(types)
    a = np.zeros(n, np.int32); x = np.zeros(n); y = np.zeros(n)
    ctx.L.get_state(_ip(a), _dp(x), _dp(y))
    return (list(types), a, x, y)


def load_snapshot(ctx, snap):
    types, a, x, y = snap
    t = np.array(types, dtype=np.int32)
    ctx.L.load_state(len(types), _ip(t), _ip(a), _dp(x), _dp(y))


def world_polys(ctx, snap):
    types, a, x, y = snap
    polys = []
    for k, ti in enumerate(types):
        th = 2 * math.pi * a[k] / NA
        c, s = math.cos(th), math.sin(th)
        S = ctx.shapes[ti]
        polys.append(Polygon(np.column_stack([c * S[:, 0] - s * S[:, 1] + x[k], s * S[:, 0] + c * S[:, 1] + y[k]])))
    return polys


def verify(ctx, snap):
    """Exact check (shapely) that offset shapes have no overlap of positive area."""
    polys = world_polys(ctx, snap)
    tree = STRtree(polys)
    i, j = tree.query(polys, predicate="intersects")
    m = i < j
    i, j = i[m], j[m]
    if len(i) == 0:
        return True
    ar = shapely.area(shapely.intersection(np.array(polys, dtype=object)[i], np.array(polys, dtype=object)[j]))
    return bool((ar <= 1e-6).all())


def to_solution(inst, ctx, snap):
    types, a, x, y = snap
    sol = Solution()
    cnt = {}
    for k, ti in enumerate(types):
        m = cnt.get(ti, 0); cnt[ti] = m + 1
        q = inst.pieces[ti].quantity
        sol.add(m // q, ti, 2 * math.pi * a[k] / NA, x[k], y[k])
    return sol.complete_sets(inst)


