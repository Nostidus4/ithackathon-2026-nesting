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
    so = os.path.join(HERE, "libovl.dylib")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        tmp = so + ".%d.tmp" % os.getpid()
        subprocess.check_call(["clang", "-O3", "-march=native", "-shared", "-fPIC", "-o", tmp, src])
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
    L.seed_rng.argtypes = [ctypes.c_uint64]
    L.get_counter.argtypes = [ctypes.c_int]; L.get_counter.restype = ctypes.c_longlong
    _lib = L
    return L


def _dp(a): return a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
def _ip(a): return a.ctypes.data_as(ctypes.POINTER(ctypes.c_int))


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


def run(inst, time_limit_s, seed, cfg):
    t0 = time.time()
    deadline = t0 + time_limit_s - cfg.get("reserve", 4.0)
    ctx = prepare(inst, cfg)
    L = ctx.L
    L.seed_rng(seed + 1)
    L.set_disrupt(cfg.get('disrupt', 0))
    kit = pieces_of_kit(inst)
    UB = inst.UB_area
    cap = (UB + 4) * len(kit) + 8
    L.init_state(cap, ctx.cell)
    ng, nf, stg, sw = cfg.get("ng", 40), cfg.get("nf", 40), cfg.get("stagn", 25), cfg.get("swap", 60)
    cont = 1 if cfg.get("rot", "cont") == "cont" else 0
    hb = ctypes.c_double(0)
    types = []

    def add_kits(k):
        for _ in range(k):
            for ti in kit:
                L.insert_piece(ti, cfg.get("ng_ins", 150)); types.append(ti)

    def sep(budget):
        b = min(budget, deadline - time.time())
        if b <= 0.05:
            return 1.0
        return L.separate(b, ng, nf, stg, sw, cont, ctypes.byref(hb))

    best = None; best_n = 0
    log = []
    n = max(1, int(cfg.get("start_frac", 0.5) * UB))
    add_kits(n)
    step = 0; vf = 0
    while time.time() < deadline:
        rem = deadline - time.time()
        budget = rem if step <= 1 else max(6.0, 0.3 * rem)
        ts = time.time()
        ov = sep(budget)
        ok = ov <= 0
        if ok:
            snap = get_snapshot(ctx, types)
            if not verify(ctx, snap):
                STATS["verify_fail"] = STATS.get("verify_fail", 0) + 1
                ok = False
                vf += 1
                if vf < 6:
                    continue
        log.append((n, ok, round(time.time() - ts, 2)))
        if ok:
            best, best_n = snap, n
            if n >= UB:
                break
            step = max(1, int(cfg.get("grow", 0.08) * n)) if step != 1 or n < 8 else 1
            if n < 6: step = 1
            n_new = min(n + step, UB)
            add_kits(n_new - n); n = n_new
        else:
            if best is None:  # even start failed: restart smaller
                n = max(1, n // 2)
                L.init_state(cap, ctx.cell); types.clear(); add_kits(n); step = 0
                continue
            if step > 1:
                step = max(1, step // 2)
                load_snapshot(ctx, best); types[:] = best[0]; n = best_n
                n_new = min(n + step, UB)
                add_kits(n_new - n); n = n_new
            else:
                if time.time() >= deadline: break
                # step==1 and ran out of its budget -> nothing more to do
                break
    STATS.update(dict(log=log, evals=L.get_counter(0), moves=L.get_counter(1), pairs=L.get_counter(2),
                      iters=L.get_counter(3), swaps=L.get_counter(4), swapacc=L.get_counter(5), best_n=best_n))
    d = os.environ.get('OVL_LOG')
    if d:
        import json
        json.dump(dict(inst=inst.name, t=[time.time() - t0], **{k: (v if k != 'log' else v) for k, v in STATS.items()}), open(os.path.join(d, inst.name + '.json'), 'w'), default=float)
    if best is None:
        return Solution()
    return to_solution(inst, ctx, best)


def solve(inst, time_limit_s, seed):
    return run(inst, time_limit_s, seed, {})
def solve_d2(inst, time_limit_s, seed):
    return run(inst, time_limit_s, seed, {"rot": "d2"})
def solve_d4(inst, time_limit_s, seed):
    return run(inst, time_limit_s, seed, {"rot": "d4"})
def solve_noswap(inst, time_limit_s, seed):
    return run(inst, time_limit_s, seed, {"swap": 0})
