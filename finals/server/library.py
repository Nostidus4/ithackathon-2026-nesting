"""Template library (issue F46): a fresh marker may start from the arrangement of the LARGE pieces of a good marker of another, similar order.

server/data/library.json.gz holds, per source order (written by experiments/build_library.py from the record files): the fabric width, the outlines of
the large pieces of every size (sizes in order of area, so names and number of sizes do not matter) and, for its good markers, the mix, the length and
the centre and turn of every large piece. No small pieces. For a new order, the similarity to every source is scored once; a job that has a
template with the same number of sets takes the large pieces' places (matched by shape, scaled to this order), puts the small pieces into the
emptiest places, pushes the frame together to 90 % density and lets the engine separate and compress. A start the engine cannot separate is stretched
and tried again; if none works the job becomes a plain run for the time that is left.

Leave-one-out: sources named in CFG lib_skip (or env LIB_SKIP, comma separated) and the source with the order's own name are never used.
"""
from __future__ import annotations
import gzip, json, os, random, threading, time
from pathlib import Path
import numpy as np, shapely
from scipy.optimize import linear_sum_assignment
from scipy.signal import fftconvolve
from shapely import affinity as af
from shapely.geometry import Polygon
from .core import MarkerRun


def _box(v, d, x=0., y=0.):
    """Bounding box (x0, x1, y0, y1) of the outline turned by d (0 or 180) and moved by (x, y)."""
    t = -1 if int(round(d)) % 360 == 180 else 1; X = [t * a + x for a, _ in v]; Y = [t * b + y for _, b in v]; return min(X), max(X), min(Y), max(Y)

PATH = Path(__file__).parent / "data" / "library.json.gz"
BIG = .25                  # a piece is large when its area is at least this share of the largest piece of its size
SIMPLIFY = 1.5             # mm, outlines of the library and of the new order for the similarity
H = 8.                     # mm, cell of the raster that places the small pieces
DENSITY = .9               # the start frame is pushed together to this density
SPREADS = (1.02, 1.06, 1.12, 1.2, 1.35)
_CACHE: dict = {}; _LOCK = threading.Lock()


# ---- outlines
def _poly(v):
    g = Polygon(v).buffer(0)
    if g.geom_type != "Polygon": g = max(getattr(g, "geoms", []), key=lambda p: p.area, default=None)
    return g if g is not None and g.geom_type == "Polygon" and g.area > 0 else None


def centred(g):
    b = g.bounds; return af.translate(g, -(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2)


def big_pieces(o, s):
    """[(piece index in o.by_size[s], simplified outline centred on its box, quantity)] of the large pieces of size s."""
    G = [(k, _poly(p["vertices"]), int(p["quantity"])) for k, p in enumerate(o.by_size[s])]; G = [(k, g, q) for k, g, q in G if g is not None]
    top = max(g.area for _, g, _ in G); return [(k, centred(g).simplify(SIMPLIFY), q) for k, g, q in G if g.area > BIG * top]


def size_rank(o): return sorted(o.sizes, key=lambda s: (o.kit_area[s], o.sizes.index(s)))


def rank_map(k, m):
    """Rank i of k sizes -> rank of m sizes."""
    return [min(m - 1, int(round(i * (m - 1) / (k - 1)))) if k > 1 else (m - 1) // 2 for i in range(k)]


# ---- the file
def load(path=None):
    """The sources of the library: [{name, W, sizes, big: [[{q, v}]], markers: [{n, L, u, p}]}]; [] when there is no file."""
    path = Path(path or os.environ.get("LIBRARY_FILE") or PATH)
    with _LOCK:
        if str(path) in _CACHE: return _CACHE[str(path)]
    try: d = json.loads(gzip.open(path).read())["sources"]
    except Exception: d = []
    with _LOCK: _CACHE[str(path)] = d
    return d


def source_entry(name, o, fr, p):
    """One source from an order `o`, its layouts `fr` ({mix: {L, placed}} as record.frame gives) and a planner `p` of it (for the utilisation)."""
    from .core import build_items
    R = size_rank(o); bg = {s: big_pieces(o, s) for s in R}; pos = {s: {k: i for i, (k, _, _) in enumerate(bg[s])} for s in R}; out = []
    for n, c in sorted(fr.items()):
        T = sum(n)
        if not 2 <= T <= 16: continue
        items = build_items(o, dict(zip(o.sizes, n)), "free"); pl = []
        for i, d, x, y in c["placed"]:
            it = items[int(i)]; k = next(j for j, q in enumerate(o.by_size[it.size]) if q is it.piece)
            if k in pos[it.size]:
                b = _box(it.piece["vertices"], d, x, y); pl.append([R.index(it.size), pos[it.size][k], int(round(d)) % 360, round((b[0] + b[1]) / 2, 2), round((b[2] + b[3]) / 2, 2)])
        out.append({"n": [n[o.sizes.index(s)] for s in R], "L": round(c["L"], 2), "u": round(float(p.util(n, c["L"])), 4), "p": pl})
    return {"name": name, "W": o.W, "sizes": R,
            "big": [[{"q": q, "v": [[round(x, 1), round(y, 1)] for x, y in g.exterior.coords[:-1]]} for _, g, q in bg[s]] for s in R], "markers": out}


# ---- matching of large pieces
def _copies(L): return [(i, g) for i, (g, q) in enumerate(L) for _ in range(q)]


def match(A, B):
    """A: large pieces of the new order's size [(index, outline, quantity)], B: of the source's [(outline, quantity)] -> (mean IoU weighted by area,
    {copy position in B's unique list: [(index in A, turn, IoU)]}); None when the number of large pieces differs."""
    ca = [(k, g, q) for k, g, q in A]; ua = [(g, q) for _, g, q in ca]; cb = _copies(B); cA = _copies(ua)
    if sum(q for _, q in ua) != len(cb): return None
    k = np.sqrt(sum(g.area for _, g in cA) / sum(g.area for _, g in cb)); uB = [af.scale(g, k, k, origin=(0, 0)) for g, _ in B]
    T = [[af.rotate(g, t, origin=(0, 0)) for t in (0, 180)] for g in uB]
    ga = np.array([g for g, _ in ua], dtype=object); M = np.zeros((len(ua), len(B), 2))
    for j in range(len(B)):
        for t in (0, 1):
            inter = shapely.area(shapely.intersection(ga, T[j][t])); M[:, j, t] = inter / (shapely.area(ga) + T[j][t].area - inter)
    best = M.max(2); C = np.array([[best[a, b] for a, _ in cA] for b, _ in cb])      # rows: source copies, columns: new copies
    r, c = linear_sum_assignment(-C); out = {}; w = 0.; tot = 0.
    for x, y in zip(r, c):
        b = cb[x][0]; a = cA[y][0]; t = 180 * int(M[a, b].argmax()); out.setdefault(b, []).append((ca[a][0], t, float(best[a, b])))
        w += cA[y][1].area * best[a, b]; tot += cA[y][1].area
    return w / tot, out


class Library:
    """The sources scored against one order. `sim[name]` = similarity (0 when the numbers of large pieces differ)."""

    def __init__(self, o, sources=None, skip=(), min_sim=.7):
        self.o, self.R = o, size_rank(o); self.skip = {s.strip() for s in skip if s.strip()} | {o.name}; self.min_sim = min_sim
        self.src = [s for s in (load() if sources is None else sources) if s["name"] not in self.skip]
        self.A = {s: big_pieces(o, s) for s in self.R}; self.cache = {}; self.sim = {}
        for s in self.src:
            m = rank_map(len(self.R), len(s["sizes"])); v = []
            for i, z in enumerate(self.R):
                r = self.pair(s, m[i], z); v.append(r[0] if r else 0.)
            self.sim[s["name"]] = float(np.mean(v)) if min(v) > 0 else 0.        # one size with another number of large pieces: no template
        self.ok = [s for s in self.src if self.sim[s["name"]] >= min_sim]

    def pair(self, s, ss, z):
        """match() for source size rank ss and the new order's size z (cached)."""
        k = (s["name"], ss, z)
        if k not in self.cache: self.cache[k] = match(self.A[z], [(Polygon(c["v"]), c["q"]) for c in s["big"][ss]])
        return self.cache[k]

    def __bool__(self): return bool(self.ok)

    def pick(self, n, rng):
        """(source, marker) of a similar source with the same number of sets as the mix n, or None. Sources are drawn by similarity**4."""
        T = int(sum(n)); c = [(s, [m for m in s["markers"] if sum(m["n"]) == T]) for s in self.ok]; c = [(s, m) for s, m in c if m]
        if not c: return None
        s, m = rng.choices(c, weights=[self.sim[s["name"]] ** 4 for s, _ in c])[0]; return s, rng.choice(m)

    def build(self, pl, n, fl, s, mk, seed):
        """Start layout for the mix n (planner `pl`, flips fl) from the marker mk of source s: ([(item, turn, x, y)], frame length L) or None."""
        o, r = self.o, random.Random(seed); items = pl.items(n, fl); R = self.R; W = o.W; where = {id(p): (z, j) for z in R for j, p in enumerate(o.by_size[z])}
        w = [R.index(z) for z, v in sorted(zip(o.sizes, n), key=lambda t: R.index(t[0])) for _ in range(v)]       # new sets, small sizes first
        t = [i for i, v in enumerate(mk["n"]) for _ in range(v)]; F = {}
        if len(w) != len(t): return None
        for a, b in zip(t, w): F[a, b] = F.get((a, b), 0) + 1
        mt = {}
        for a, b in F:
            z = self.pair(s, a, R[b])
            if z is None: return None
            mt[a, b] = z[1]
        cp = {}
        for ss, k, d, cx, cy in mk["p"]: cp.setdefault((ss, k), []).append((d, cx, cy))
        for v in cp.values(): r.shuffle(v)
        lsrc = lambda a: np.mean([Polygon(c["v"]).bounds[2] for c in s["big"][a]]); lnew = lambda b: np.mean([g.bounds[2] for _, g, _ in self.A[R[b]]])
        kx = float(np.average([lnew(b) / lsrc(a) for a, b in F], weights=list(F.values()))); ky = W / s["W"]
        P = []
        for (a, b), f in F.items():                                  # f sets of source size rank a become sets of the new size rank b
            for k, L in mt[a, b].items():
                q = len(L); got = cp.get((a, k), [])
                if len(got) < f * q: return None
                use = [got.pop() for _ in range(f * q)]
                for c, (d, cx, cy) in enumerate(use):
                    j, tt, _ = L[c % q]; P.append([R[b], j, (d + tt) % 360, kx * cx, ky * cy])
        slots = [len(it.slots) for it in items]; idx = {}
        for i, it in enumerate(items): idx.setdefault(where[id(it.piece)], []).append(i)
        L0 = kx * float(mk["L"]); L = float(pl.A @ np.array(n)) / W / DENSITY; sq = L / L0 if L < L0 else 1.; out = []
        for z, j, D, cx, cy in P:
            c = [i for i in idx[z, j] if slots[i] and D in [int(a) % 360 for a in items[i].angles]] or [i for i in idx[z, j] if slots[i]]
            if not c: return None
            i = c[0]; slots[i] -= 1; D = D if D in [int(a) % 360 for a in items[i].angles] else int(items[i].angles[0]) % 360
            b = _box(items[i].piece["vertices"], D); out.append([i, float(D), cx * sq - (b[0] + b[1]) / 2, cy - (b[2] + b[3]) / 2])
        self.clamp(items, out)
        nx, ny = int(L / H) + 2, int(W / H); occ = np.zeros((ny, nx), np.float32); XX, YY = np.meshgrid((np.arange(nx) + .5) * H, (np.arange(ny) + .5) * H); polys = {}
        def poly(i, d):
            if (i, d) not in polys: g = _poly(items[i].piece["vertices"]); polys[i, d] = af.rotate(g, 180, origin=(0, 0)) if d else g
            return polys[i, d]
        masks = {}
        def mask(i, d):
            if (i, d) not in masks:
                g = poly(i, d); x0, y0, x1, y1 = g.bounds; X, Y = np.meshgrid(np.arange(x0 + H / 2, x1 + H, H), np.arange(y0 + H / 2, y1 + H, H))
                m = shapely.contains_xy(g, X, Y).astype(np.float32); masks[i, d] = (m[:ny], x0, y0)
            return masks[i, d]
        for i, d, x, y in out: occ += shapely.contains_xy(af.translate(poly(i, int(d) % 360 == 180), x, y), XX, YY)
        rest = [i for i, v in enumerate(slots) for _ in range(v)]; ar = {i: _poly(items[i].piece["vertices"]).area for i in set(rest)}; rest.sort(key=lambda i: -ar[i] * r.uniform(.9, 1.1))
        for i in rest:
            best = None
            for d in sorted({int(a) % 360 == 180 for a in items[i].angles}):
                m, x0, y0 = mask(i, d); c = fftconvolve(occ, m[::-1, ::-1], mode="valid"); c = np.maximum(c.round(), 0) + 1e-4 * np.arange(c.shape[1]); u = np.unravel_index(c.argmin(), c.shape)
                if best is None or c[u] < best[0]: best = (c[u], u, d, m, x0, y0)
            _, u, d, m, x0, y0 = best; occ[u[0]:u[0] + m.shape[0], u[1]:u[1] + m.shape[1]] += m; out.append([i, 180. if d else 0., u[1] * H - x0, u[0] * H - y0])
        self.clamp(items, out)
        return [tuple(q) for q in out], L

    def clamp(self, items, out):
        """Every piece inside the width."""
        for q in out:
            B = _box(items[q[0]].piece["vertices"], q[1], q[2], q[3]); q[3] += max(0, .01 - B[2]) - max(0, B[3] - self.o.W + .01)


class LibRun:
    """One fresh job that starts from a template. Same interface as MarkerRun (run, stop, err); `used` is True when a start worked."""

    def __init__(self, pl, lib, tpl, n, fl, seconds, seed):
        self.pl, self.lib, self.tpl, self.n, self.fl, self.T, self.seed = pl, lib, tpl, n, fl, seconds, seed
        self.cur = None; self.stopped = False; self.err = ""; self.used = False; self.lock = threading.Lock()

    def stage(self, items, seconds, explore, warm=None):
        run = MarkerRun(self.pl.o, items, max(.3, seconds), self.seed, 1, explore, warm)
        with self.lock:
            if self.stopped: return None
            self.cur = run
        res = run.run(); self.err = run.err or self.err; return res

    def run(self):
        t0 = time.time(); p = self.pl; items = p.items(self.n, self.fl)
        try:
            b = self.lib.build(p, self.n, self.fl, *self.tpl, self.seed)
            if b:
                w, L = b
                for f in SPREADS:
                    left = self.T - (time.time() - t0)
                    if left < .3 * self.T or self.stopped: break
                    x0 = min(_box(items[i].piece["vertices"], d, x * f, y)[0] for i, d, x, y in w); q = [(i, d, x * f - x0 + .01, y) for i, d, x, y in w]
                    width = max(_box(items[i].piece["vertices"], d, x, y)[1] for i, d, x, y in q) + .1
                    r = self.stage(items, left, .4, {"strip_width": max(width, L * f), "items": q})
                    if r: self.used = True; return r
        except Exception as e: self.err = "library: " + repr(e)
        if self.stopped: return None
        return self.stage(items, self.T - (time.time() - t0), .5)         # the plain job, for what is left

    def stop(self):
        with self.lock:
            self.stopped = True
            if self.cur: self.cur.stop()
