"""Which pieces hold the length of a marker, and where else such a piece could stand (issue #120, idea measured in #78).

weights(): the length LP of polish.py is solved around the layout; its duals are contact forces. The marker is pushed shut from the
right with force 1, and the horizontal force that goes through a piece says how much that piece holds the length: without it (weight 0)
the marker would be just as long.
moves(): other places for one piece, as whole layouts that may overlap: the engine separates them. Everything is scored on pixels (one
correlation gives the overlap at every position of the marker), then the few best are measured on the outlines.

`placed` = [(item, deg, tx, ty)] in the engine frame, as in polish.py. The order of the list is kept, so every copy keeps its set.
"""
from __future__ import annotations
import math
import numpy as np
import shapely
from scipy import fft
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from .polish import _constraints, _polys
from .raster import rasterise

TOUCH = 0.05          # a gap below this (mm) counts as contact: engine layouts are never closed exactly
TR = (2.0, 10.0)      # largest shift (mm) in the first round of the LP, and the most it grows to while the layout is loose
CELLS = 120_000       # pixels of the overlap map (at least 5 mm each)
GAIN = 0.25           # worth of freeing the whole width of the piece, in shares of its area that may overlap for it
MOST = 0.5            # a place where more than this share overlaps is offered only when there is nothing better


# ---------------------------------------------------------------- who holds the length
def _edge(B):
    """Fallback: the pieces at the right edge, fading out over 2 % of the length."""
    r = B[:, 2].max(); return np.maximum(0.0, 1 - (r - B[:, 2]) / max(1.0, .02 * (r - B[:, 0].min())))


def _forces(polys, B, W, tr=TR[0]):
    """One LP round: (force that pushes each piece to the left, shifts [N, 2], share of the force that ends at the shift limit)."""
    N = len(polys); rows = _constraints(polys, 2 * tr + 1, 4); x0 = min(0.0, B[:, 0].min()); right = B[:, 2].max(); n = len(rows)
    R = np.array(rows, float).reshape(-1, 5); p, q = R[:, 0].astype(int), R[:, 1].astype(int); mx, my = R[:, 2], R[:, 3]; r = np.arange(n); k = np.arange(N)
    ri = np.concatenate([r, r, r, r, n + k, n + k]); ci = np.concatenate([2 * p, 2 * p + 1, 2 * q, 2 * q + 1, 2 * k, np.full(N, 2 * N)])
    A = coo_matrix((np.concatenate([-mx, -my, mx, my, np.ones(N), -np.ones(N)]), (ri, ci)), shape=(n + N, 2 * N + 1)).tocsr()
    b = np.concatenate([np.where(R[:, 4] < TOUCH, 0.0, R[:, 4]), right - B[:, 2]])          # last variable = change of the length; staying put is always allowed, also with overlaps
    lo = np.empty(2 * N + 1); hi = np.full(2 * N + 1, tr); hi[-1] = 0.0; lo[-1] = -2 * tr
    wall = x0 - B[:, 0]; lo[:-1:2] = np.maximum(-tr, wall); lo[1::2] = np.clip(-B[:, 1], -tr, 0); hi[1::2] = np.clip(W - B[:, 3], 0, tr)
    c = np.zeros(2 * N + 1); c[-1] = 1
    res = linprog(c, A_ub=A, b_ub=b, bounds=np.stack([lo, hi], 1), method="highs", options={"time_limit": 5.0})
    if res.status != 0: raise RuntimeError(res.message)
    f = np.maximum(-res.ineqlin.marginals, 0.0); fx = f[:n] * mx; load = f[n:].copy()                     # the right edge pushes to the left
    np.add.at(load, p, np.maximum(-fx, 0)); np.add.at(load, q, np.maximum(fx, 0))
    held = np.maximum(res.lower.marginals[:-1:2], 0)
    return load, res.x[:-1].reshape(-1, 2), float(held[wall < -tr + 1e-9].sum())


def weights(items, placed, W) -> np.ndarray:
    """How much each placed piece holds the marker length, 0..1 (1 = the most loaded piece)."""
    if not len(placed): return np.zeros(0)
    polys = _polys(items, placed); B = shapely.bounds(np.array(polys, object)); w = None
    try:
        for r in range(12):                                  # a loose layout is closed a little first, else the force ends at the shift limit and not at the left edge
            load, d, loose = _forces(polys, B, W, min(TR[1], TR[0] * 1.5 ** r)); w = load
            if loose < .1: break
            polys = [shapely.affinity.translate(g, *v) for g, v in zip(polys, d)]; B = shapely.bounds(np.array(polys, object))
    except Exception: pass                                   # the last round that worked, or the right edge
    if w is None or not np.isfinite(w).all() or w.max() < 1e-9: w = _edge(B)
    w = np.where(w < 1e-6 * w.max(), 0.0, w); return w / w.max()


# ---------------------------------------------------------------- where else could it stand
class _View:
    """The marker as a count of pieces per pixel, and every position given as the lower left corner of a piece's bounding box."""

    def __init__(self, items, placed, W):
        self.items, self.placed, self.W = items, placed, W; self.polys = _polys(items, placed); self.B = shapely.bounds(np.array(self.polys, object))
        self.L = max(self.B[:, 2].max(), 1.0); self.res = max(5.0, math.sqrt(self.L * W / CELLS)); self.nx, self.ny = max(1, round(self.L / self.res)), max(1, round(W / self.res))
        self.rx, self.ry = self.L / self.nx, W / self.ny; self.own = {}; self.tree = shapely.STRtree(self.polys)

    def shape(self, i, turned=False):
        """(mask, width, height, outline with its bounding box at the origin) of placed piece i, as it lies or turned by 180."""
        if (i, turned) not in self.own:
            v = shapely.get_coordinates(self.polys[i])[:-1]; v = -v if turned else v; v = v - v.min(0); w, h = v.max(0)
            mx, my = min(self.nx, max(1, math.ceil(w / self.rx - .01))), min(self.ny, max(1, math.ceil(h / self.ry - .01)))
            m = rasterise([v / (self.rx, self.ry)], my, mx, 1.0)[0]; self.own[i, turned] = (m.astype(np.float32), w, h, v)
        return self.own[i, turned]

    def clip(self, i, x, y):
        _, w, h, _ = self.shape(i); top = self.W - h                                             # nothing sticks out; a piece as high as the cloth stands in the middle
        return min(max(x, 0.0), max(self.L - w, 0.0)), min(max(y, 0.0), top) if top > 0 else top / 2

    def cell(self, i, x, y):
        my, mx = self.shape(i)[0].shape
        return min(max(int(round(y / self.ry)), 0), self.ny - my), min(max(int(round(x / self.rx)), 0), self.nx - mx)

    def count(self, skip):
        """0/1 pixels of all pieces but `skip`."""
        return rasterise([shapely.get_coordinates(g)[:-1] for i, g in enumerate(self.polys) if i not in skip], self.W, self.L, self.res)[0].astype(np.float32)

    def put(self, i, turned, x, y):
        """Entry of the layout for piece i with its bounding box at (x, y)."""
        it, deg, tx, ty = self.placed[i]; b = self.B[i]
        if not turned: return (it, deg, float(tx + x - b[0]), float(ty + y - b[1]))
        now = int(round(deg)) % 360; deg = next(a for a in self.items[int(it)].angles if int(round(a)) % 360 != now)
        return (it, float(deg), float(x + (b[2] - tx)), float(y + (b[3] - ty)))                    # turned about its origin: the old right end is the new left end

    def overlap(self, new):
        """Overlap area (mm2) of the pieces in new = {i: (turned, x, y)} with the rest and with each other, on the outlines."""
        P = {i: shapely.polygons(self.shape(i, t)[3] + (x, y)) for i, (t, x, y) in new.items()}; s = 0.0; done = []
        for i, g in P.items():
            near = [self.polys[j] for j in self.tree.query(g, predicate="intersects") if j not in new] + done; done.append(g)
            if near: s += float(shapely.area(shapely.intersection(g, np.array(near, object))).sum())
        return s


def _best_near(m, j, i, r):
    """Cell of the smallest value within r cells of (j, i)."""
    j0, i0 = max(j - r, 0), max(i - r, 0); w = m[j0:j + r + 1, i0:i + r + 1]; a, b = np.unravel_index(int(np.argmin(w)), w.shape); return j0 + a, i0 + b


def _fit(occ, mask, j, i, r=2):
    """Best cell for a mask within r cells of (j, i): (cell row, cell column)."""
    my, mx = mask.shape; best = None
    for a in range(max(j - r, 0), min(j + r, occ.shape[0] - my) + 1):
        for b in range(max(i - r, 0), min(i + r, occ.shape[1] - mx) + 1):
            s = float((occ[a:a + my, b:b + mx] * mask).sum()) + .01 * (abs(a - j) + abs(b - i))
            if best is None or s < best[0]: best = (s, a, b)
    return best[1:] if best else (j, i)


def moves(items, placed, W, k, piece_index, rng, turn=True):
    """At most k layouts [(kind, placed2)] with piece `piece_index` somewhere else, best first; kind = relocate, swap, turn or slide.
    They may overlap. rng: anything with .random(), it only breaks near ties, so that a second call can differ."""
    c = int(piece_index); placed = list(placed)
    if k < 1 or not 0 <= c < len(placed): return []
    V = _View(items, placed, W); B = V.B; both = lambda i: turn and len({int(round(a)) % 360 for a in items[int(placed[i][0])].angles}) > 1
    mask, w, h, _ = V.shape(c); own = max(V.polys[c].area, 1e-9); x, y = V.clip(c, B[c, 0], B[c, 1]); jc, ic = V.cell(c, x, y); free = V.count({c})
    F = fft.rfft2(free); maps = {}; cand = []                              # cand: (score, kind, {piece: (turned, x, y)}, overlap as a share of the piece)
    for t in (False, True) if both(c) else (False,):
        m = V.shape(c, t)[0]; full = fft.irfft2(F * np.conj(fft.rfft2(m, free.shape)), free.shape)
        maps[t] = np.maximum(full[:V.ny - m.shape[0] + 1, :V.nx - m.shape[1] + 1], 0)          # overlap in pixels for every position
    def add(kind, gain, new): lap = V.overlap(new) / own; cand.append((lap - GAIN * gain + .03 * rng.random(), kind, new, lap))
    at = lambda i, t, j, a: (t, *V.clip(i, a * V.rx, j * V.ry))
    # turn on the spot
    if True in maps: add("turn", 0.0, {c: at(c, True, *_best_near(maps[True], jc, ic, 3))})
    # slide: the best place a little to the left, to the right, below and above
    far = lambda s, r: max(2, int(round(s / r)))
    m = maps[False]; sx, sy = far(min(150, .5 * w), V.rx), far(min(150, .5 * h), V.ry)
    for part, dj, di in ((m[max(jc - 1, 0):jc + 2, max(ic - sx, 0):max(ic - 1, 0)], max(jc - 1, 0), max(ic - sx, 0)), (m[max(jc - 1, 0):jc + 2, ic + 2:ic + sx + 1], max(jc - 1, 0), ic + 2),
                         (m[max(jc - sy, 0):max(jc - 1, 0), max(ic - 1, 0):ic + 2], max(jc - sy, 0), max(ic - 1, 0)), (m[jc + 2:jc + sy + 1, max(ic - 1, 0):ic + 2], jc + 2, max(ic - 1, 0))):
        if part.size: a, b = np.unravel_index(int(np.argmin(part)), part.shape); add("slide", 0.0, {c: at(c, False, dj + a, di + b)})
    # relocate: the lowest places of the whole overlap map, half a piece apart, and at least as far from where it is
    ry, rx = far(.5 * h, V.ry), far(.5 * w, V.rx)
    for t, m in maps.items():
        m = m.copy(); m[max(jc - ry, 0):jc + ry + 1, max(ic - rx, 0):ic + rx + 1] = np.inf
        for _ in range(k + 2):
            j, i = np.unravel_index(int(np.argmin(m)), m.shape)
            if not np.isfinite(m[j, i]): break
            add("relocate", 1.0, {c: at(c, t, j, i)}); m[max(j - ry, 0):j + ry + 1, max(i - rx, 0):i + rx + 1] = np.inf
    # swap the centres with a piece of similar height that is not wider
    s = B[:, 2:] - B[:, :2]; r = s / np.maximum(s[c], 1e-9); ar = shapely.area(np.array(V.polys, object)); deg = np.array([int(round(p[1])) % 360 for p in placed])
    same = (np.abs(s - s[c]).max(1) < 1e-3) & (np.abs(ar - ar[c]) < 1e-3 * ar[c]) & ((deg == deg[c]) | np.array([p[0] == placed[c][0] for p in placed]))        # the same piece again: nothing would change
    ok = np.where(~same & (r[:, 0] > .4) & (r[:, 0] <= 1.02) & (r[:, 1] > .5) & (r[:, 1] < 1.2))[0]
    if len(ok):
        unlike = np.abs(1 - r[ok]).sum(1) + np.abs(1 - ar[ok] / own) + .2 * np.array([rng.random() for _ in ok]); mid = (B[:, :2] + B[:, 2:]) / 2
        for o in ok[np.argsort(unlike)[:k + 4]]:
            o = int(o); mo = V.shape(o)[0]; jo, io = V.cell(o, B[o, 0], B[o, 1]); f = free.copy(); new = {}
            f[jo:jo + mo.shape[0], io:io + mo.shape[1]] -= mo; np.maximum(f, 0, out=f)                      # the marker without both pieces
            for i, there in ((c, o), (o, c)):
                fits = []
                for t in (False, True) if both(i) else (False,):
                    mk, wi, hi, _ = V.shape(i, t); j, a = _fit(f, mk, *V.cell(i, *V.clip(i, mid[there, 0] - wi / 2, mid[there, 1] - hi / 2)))
                    fits.append((float((f[j:j + mk.shape[0], a:a + mk.shape[1]] * mk).sum()), at(i, t, j, a)))
                new[i] = min(fits)[1]
            add("swap", 1 - min(r[o, 0], 1.0), new)
    # the best of every kind first, then by score, at most half of one kind while others are left
    cand.sort(key=lambda q: q[0]); good = [q for q in cand if q[3] <= MOST] or cand[:1]; first = {q[1]: q for q in reversed(good)}
    out = sorted(first.values(), key=lambda q: q[0]); rest = [q for q in good if all(q is not a for a in out)]; most = max(1, (k + 1) // 2)
    for cap in (most, len(cand)):
        for q in rest:
            if len(out) < k and all(q is not a for a in out) and sum(a[1] == q[1] for a in out) < cap: out.append(q)
    res = []
    for _, kind, new, _ in sorted(out[:k], key=lambda q: q[0]):
        z = list(placed)
        for i, (t, a, b) in new.items(): z[i] = V.put(i, t, a, b)
        res.append((kind, z))
    return res
