"""Filling the holes of a compressed marker all at once (issue F54, #126). A job that replaces "go on compressing" for one known marker:
  1. the small pieces (area < SMALL of the largest piece) leave, the large ones are compressed a little further (engine, warm start) to L * (1 - D),
  2. on a raster of R mm every small piece type and angle gets the places where it fits into the free cloth (FFT correlation); a diverse sample is kept,
  3. one integer program (HiGHS) picks non-conflicting places, as many copies as possible by area,
  4. copies without a place go where they overlap least,
  5. the engine separates and compresses everything from this start for the rest of the job.
Everything stops at once on stop(); a prelude that fails or takes too long falls back to plain compression of the given start. The planner keeps the
result only if it is a shorter valid layout (Planner.accept), so a worse result costs time but never length."""
from __future__ import annotations
import math, threading, time
import numpy as np, shapely
from scipy import sparse
from scipy.ndimage import binary_erosion, label
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.signal import fftconvolve
from shapely import STRtree
from shapely.geometry import Polygon
from .core import MarkerRun, rot

SMALL = .15      # a piece is small when its area is below this share of the largest piece
R = 4.0          # raster (mm)
D = 1.0          # the large pieces are compressed to this many percent below the given length
PER, CAP = 4, 24 # candidates: border and inner points per free component, and at most CAP per piece type and angle
MIN_SECONDS = 40.0
IP_SECONDS, IP_SHARE = 10.0, .15


class Abort(Exception): pass


def area(v): return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, v[1:] + v[:1]))) / 2


def small_mask(items):
    A = [area([list(p) for p in t.piece["vertices"]]) for t in items]; m = max(A); return [a < SMALL * m for a in A]


def supported(items) -> bool:
    """Needs at least one small and one large piece type, and angles of 0 or 180 only (the layouts the engine and the raster know)."""
    if not items or any(int(round(a)) % 360 not in (0, 180) for t in items for a in t.angles): return False
    s = small_mask(items); return any(s) and not all(s)


def poly(v, deg, tx, ty): return Polygon([(x + tx, y + ty) for x, y in rot(v, int(round(deg)) % 360)]).buffer(0)


def _box(v, d):
    s = -1 if int(round(d)) % 360 == 180 else 1; X = [s * a for a, _ in v]; Y = [s * b for _, b in v]; return min(X), max(X), min(Y), max(Y)


def clamp(items, placed, W, sx=1., L=None):
    """Scale the x of the box centres, then push every piece inside 0..W (and 0..L)."""
    out = []
    for i, d, x, y in placed:
        a, b, c, e = _box(items[int(i)].piece["vertices"], d); X = (x + (a + b) / 2) * sx - (a + b) / 2; Y = y
        Y += max(0, .01 - c - Y) - max(0, Y + e - W + .01); X += max(0, .01 - a - X)
        if L: X -= max(0, X + b - L + .01)
        out.append((int(i), d, X, Y))
    return out


def mask(v, deg):
    w = np.array(rot(v, deg), float); bx, by = w.min(0); h, wd = int(math.ceil((w[:, 1].max() - by) / R)) or 1, int(math.ceil((w[:, 0].max() - bx) / R)) or 1
    X, Y = np.meshgrid(bx + (np.arange(wd) + .5) * R, by + (np.arange(h) + .5) * R); g = Polygon(w).buffer(0).buffer(.25 * R); shapely.prepare(g)
    return shapely.contains_xy(g, X.ravel(), Y.ravel()).reshape(h, wd).astype(float), bx, by


def blocked(polys, Nx, Ny):
    X, Y = np.meshgrid((np.arange(Nx) + .5) * R, (np.arange(Ny) + .5) * R); B = np.zeros((Ny, Nx))
    for p in polys:
        g = p.buffer(.25 * R); a, b, c, e = g.bounds; x0, x1, y0, y1 = max(0, int(a / R) - 1), min(Nx, int(c / R) + 2), max(0, int(b / R) - 1), min(Ny, int(e / R) + 2)
        if x1 <= x0 or y1 <= y0: continue
        shapely.prepare(g); B[y0:y1, x0:x1] = np.maximum(B[y0:y1, x0:x1], shapely.contains_xy(g, X[y0:y1, x0:x1].ravel(), Y[y0:y1, x0:x1].ravel()).reshape(y1 - y0, x1 - x0))
    return B


def overlap(B, M):
    if M.shape[0] > B.shape[0] or M.shape[1] > B.shape[1]: return None
    return fftconvolve(B, M[::-1, ::-1], mode="valid")


def candidates(B, kinds, rng, chk):
    """kinds: (type, deg, mask, bx, by). Places with no overlap with B: some at the border of the free region, some inside, spread over its components."""
    out = []
    for t, deg, M, bx, by in kinds:
        chk(); O = overlap(B, M)
        if O is None: continue
        F = O < .5
        if not F.any(): continue
        edge = F & ~binary_erosion(F, border_value=0); lab, k = label(F); pts = []
        for c in range(1, k + 1):
            ys, xs = np.nonzero(lab == c); e = edge[ys, xs]
            for sel, m in ((np.nonzero(e)[0], PER // 2 + 1), (np.arange(len(ys)), PER // 2)):
                if len(sel): pts += [(ys[j], xs[j]) for j in rng.choice(sel, min(m, len(sel)), replace=False)]
        if len(pts) > CAP: pts = [pts[j] for j in rng.choice(len(pts), CAP, replace=False)]
        out += [(t, deg, gx * R - bx, gy * R - by) for gy, gx in set(pts)]
    return out


def choose(items, cand, demand, tlim, chk, thr=R * R):
    """Maximum area of non-conflicting candidates, at most demand[type] of each type. Returns the chosen indices."""
    P = [poly(items[t].piece["vertices"], d, x, y) for t, d, x, y in cand]; chk(); tree = STRtree(P); a, b = tree.query(P, predicate="intersects"); m = a < b; a, b = a[m], b[m]
    ar = shapely.area(shapely.intersection(np.array(P, object)[a], np.array(P, object)[b])); E = [(int(i), int(j)) for i, j, q in zip(a, b, ar) if q > thr]; chk()
    n = len(cand)
    if not n: return []
    w = np.array([p.area for p in P]); rows, cols = [], []
    for k, (i, j) in enumerate(E): rows += [k, k]; cols += [i, j]
    A1 = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(E), n)); types = sorted({c[0] for c in cand}); tr = {t: k for k, t in enumerate(types)}
    A2 = sparse.csr_matrix((np.ones(n), ([tr[c[0]] for c in cand], range(n))), shape=(len(types), n))
    cons = [LinearConstraint(A2, 0, [demand[t] for t in types])] + ([LinearConstraint(A1, 0, 1)] if E else [])
    res = milp(-w, constraints=cons, integrality=np.ones(n), bounds=Bounds(0, 1), options=dict(time_limit=max(1., tlim), disp=False))
    return [] if res.x is None else [i for i in range(n) if res.x[i] > .5]


class FillRun:
    """Same interface as MarkerRun: run() -> (length, placed) or None, best, stop(), stopped, err. `warm` = {"strip_width": L + .05, "items": placed}
    of the marker to improve (as for a continuation job)."""

    def __init__(self, o, items, seconds, seed, workers, warm, explore=.4):
        self.o, self.items, self.seconds, self.seed, self.workers, self.warm, self.explore = o, items, seconds, seed, workers, warm, explore
        self.best = None; self.err = ""; self.stopped = False; self.cur = None; self.lk = threading.Lock(); self.info = {}; self.used = False

    def stop(self):
        with self.lk:
            self.stopped = True
            if self.cur: self.cur.stop()

    def _engine(self, items, T, seed, warm, explore):
        r = MarkerRun(self.o, items, T, seed, self.workers, explore, warm)
        with self.lk:
            if self.stopped: r.stopped = True
            self.cur = r
        try: return r.run()
        finally:
            with self.lk: self.cur = None

    def _chk(self):
        if self.stopped or time.time() > self.deadline: raise Abort()

    def run(self):
        t0 = time.time(); self.end = t0 + self.seconds; res = None
        try: res = self._fill()
        except Abort: pass
        except Exception as e: self.err = "fill " + repr(e)[:200]
        if res is None and not self.stopped and self.end - time.time() >= 3.:             # the prelude failed or was cut: plain compression for the rest
            res = self._engine(self.items, self.end - time.time(), self.seed + 5, self.warm, self.explore)
        elif res is not None: self.used = True
        self.best = res; return res

    def _fill(self):
        o, it, s0 = self.o, self.items, time.time(); small = small_mask(it); L0 = self.warm["strip_width"] - .05; tg = L0 * (1 - D / 100); T = self.seconds
        keep = [i for i, s in enumerate(small) if not s]; mp = {i: k for k, i in enumerate(keep)}; sub = [it[i] for i in keep]
        pl = [(mp[int(i)], dd, x, y) for i, dd, x, y in self.warm["items"] if int(i) in mp]; c = None; stage = s0 + max(2., min(.12 * T, 12.))
        for k, g in enumerate((1.0, 1.03, 1.08)):                                       # 1. the large pieces alone, a little shorter
            left = stage - time.time()
            if self.stopped or left < 1.: break
            r = self._engine(sub, max(1., left / (3 - k)), self.seed + 1 + k, {"strip_width": tg * g, "items": clamp(sub, pl, o.W, sx=(1 - D / 100) * g, L=tg * g)}, .2)
            if r: c = (r[0], [(keep[int(i)], dd, x, y) for i, dd, x, y in r[1]]); break
        if self.stopped: raise Abort()
        if not c: return None
        Lt, lp = c; Lc = max(Lt, tg); self.deadline = s0 + .42 * T                         # 2.-4., in a thread: the program cannot be interrupted, but the job can stop
        box: dict = {}
        def prelude():
            try: box["P"] = self._places(small, Lc, lp)
            except Abort: box["abort"] = True
            except Exception as e: box["err"] = "places " + repr(e)[:200]
        th = threading.Thread(target=prelude, daemon=True); th.start()
        while th.is_alive():
            th.join(.05)
            if self.stopped: raise Abort()
            if time.time() > self.deadline + 1.: break
        if "P" not in box:
            self.err = box.get("err", self.err); return None
        P = box["P"]; self.deadline = math.inf; res = None
        for k, g in enumerate((1.0, 1.02, 1.05, 1.1)):                                  # 5. the engine from the new start
            left = self.end - time.time()
            if self.stopped or left < 3.: break
            T_ = left if g == 1.1 else left * .6
            res = self._engine(it, T_, self.seed + 9 + k, {"strip_width": Lc * g, "items": clamp(it, P, o.W, sx=g, L=Lc * g)}, .2)
            if res: break
        return res

    def _places(self, small, Lc, large_pl):
        o, it = self.o, self.items; rng = np.random.default_rng(self.seed); Nx, Ny = int(Lc // R), int(o.W // R); s_ = [i for i, s in enumerate(small) if s]
        B = blocked([poly(it[int(i)].piece["vertices"], dd, x, y) for i, dd, x, y in large_pl], Nx, Ny); self._chk()
        degs = {t: sorted({int(round(a)) % 360 for a in it[t].angles}) for t in s_}; M = {}
        for t in s_:
            for deg in degs[t]: self._chk(); M[t, deg] = mask(it[t].piece["vertices"], deg)
        kinds = [(t, deg, *M[t, deg]) for t in s_ for deg in degs[t]]; cand = candidates(B, kinds, rng, self._chk); demand = {t: len(it[t].slots) for t in s_}
        sel = choose(it, cand, demand, min(IP_SECONDS, IP_SHARE * self.seconds), self._chk); out = [cand[i] for i in sel]; cnt = {t: 0 for t in s_}
        for t, *_ in out: cnt[t] += 1
        ar = {t: area([list(p) for p in it[t].piece["vertices"]]) for t in s_}; self.info = dict(small=sum(demand.values()), placed=len(out), cand=len(cand))
        B2 = np.maximum(B, blocked([poly(it[t].piece["vertices"], d_, x, y) for t, d_, x, y in out], Nx, Ny))
        for t in sorted(s_, key=lambda t: -ar[t]):                                      # the rest: where the overlap is least
            for _ in range(demand[t] - cnt[t]):
                self._chk(); best = None
                for deg in degs[t]:
                    O = overlap(B2, M[t, deg][0])
                    if O is None: continue
                    k = np.argmin(O + rng.random(O.shape) * 1e-3); gy, gx = np.unravel_index(k, O.shape)
                    if best is None or O[gy, gx] < best[0]: best = (O[gy, gx], deg, gx * R - M[t, deg][1], gy * R - M[t, deg][2])
                if best is None: best = (0, degs[t][0], 0., 0.)
                out.append((t, best[1], best[2], best[3])); B2 = np.maximum(B2, blocked([poly(it[t].piece["vertices"], best[1], best[2], best[3])], Nx, Ny))
        return [(int(i), float(dd), x, y) for i, dd, x, y in large_pl] + [(t, float(dd), x, y) for t, dd, x, y in out]
