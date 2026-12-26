"""F39: a start layout built from rows of long pieces (issue #112).
Long pieces (area >= 1/4 of the biggest, at least 1.5 x longer than high) are put one after another at the left front of the layout, both
turns tried, at the height where the least cloth is left empty between the front and the piece (exact band profiles, so a wide end meets a narrow end);
the order is a random order of piece types, copies of one type follow each other, which makes columns of one type. Thousands of such candidates
per few seconds; the shortest ones go on. All other pieces are put in the holes (raster, leftmost place that is free), then everything goes to the engine as a warm start.
rows_feature(items) = share of the piece area that lies in long pieces; the constructor is used when it is at least ROWS_MIN."""
import math, time
import numpy as np
from shapely.geometry import Polygon, box
import shapely
from server.core import rot

S = 6.0            # mm: height of a band and width of a raster cell (3.0 fills better but takes 15 times longer)
GAP = 0.3          # mm kept between front and piece
ROWS_MIN = 0.5


def _poly(it): return Polygon(it.piece["vertices"]).buffer(0)


def is_long(p): x0, y0, x1, y1 = p.bounds; return (x1 - x0) > 1.5 * (y1 - y0)


def rows_feature(items):
    A = [(_poly(it).area * len(it.slots), is_long(_poly(it))) for it in items]
    return sum(a for a, l in A if l) / sum(a for a, _ in A)


class Prof:
    """Band profile of one piece turned by deg: row j covers y in [y0 + jS, y0 + (j+1)S]; left/right = extreme x of the piece inside the row (relative to x0)."""
    def __init__(self, it, deg):
        v = rot(it.piece["vertices"], deg); P = Polygon(v).buffer(0)
        x0, y0, x1, y1 = P.bounds; self.x0, self.y0, self.w, self.h, self.deg = x0, y0, x1 - x0, y1 - y0, deg
        n = max(1, math.ceil(self.h / S)); self.n = n
        bands = shapely.box(x0 - 1, y0 + np.arange(n) * S, x1 + 1, y0 + np.minimum(self.h, (np.arange(n) + 1) * S))
        sec = shapely.bounds(shapely.intersection(P, bands))
        ok = np.isfinite(sec[:, 0]); self.ok = ok
        self.left = np.where(ok, sec[:, 0] - x0, 1e9); self.right = np.where(ok, sec[:, 2] - x0, -1e9)
        self.area = P.area


def build_profiles(items):
    return [[Prof(it, d) for d in (0, 180)] for it in items]


def big_index(items):
    P = [_poly(it) for it in items]; m = max(p.area for p in P)
    return [i for i, p in enumerate(P) if p.area >= .25 * m and is_long(p)]


def front_construct(items, prof, big, W, rng, noise=.35, beta=3.0, grav=0.3):
    """One candidate: returns (length of the big pieces, [(item, deg, tx, ty)], front)."""
    R = int(W // S); f = np.zeros(R); placed = []; Ls = 0.0
    types = sorted(big, key=lambda i: -prof[i][0].area * rng.uniform(1 - noise, 1 + noise))
    for i in types:
        for _ in range(len(items[i].slots)):
            best = None
            for k, pr in enumerate(prof[i]):
                n = pr.n
                if n > R: continue
                win = np.lib.stride_tricks.sliding_window_view(f, n)               # (R-n+1, n)
                x0 = np.max(win - pr.left, axis=1) + GAP                           # where left edge meets the front
                new = x0[:, None] + pr.right                                       # new front
                cost = np.sum(np.where(pr.ok, new - win, 0.0), axis=1) * S                 # cloth consumed: piece + empty space left behind
                cost = cost + beta * pr.h * (x0 + pr.w) + grav * pr.area * np.arange(len(cost)) / len(cost)   # keep the front low, fill from the bottom
                cost = cost + rng.uniform(0, 1, len(cost)) * 0.02 * pr.area * noise
                g = int(np.argmin(cost))
                if best is None or cost[g] < best[0]: best = (cost[g], k, g, x0[g])
            _, k, g, x0 = best; pr = prof[i][k]
            seg = f[g:g + pr.n]; np.maximum(seg, np.where(pr.ok, x0 + pr.right, seg), out=seg)
            placed.append((i, float(pr.deg), x0 - pr.x0, g * S - pr.y0))
    return float(f.max()), placed, f


def fill(items, prof, placed, W, left_items, Xmax):
    """Put the pieces of `left_items` (item index, one entry per copy) into the free places of the raster, biggest first; returns placed extra."""
    R = int(W // S); X = int(Xmax // S) + 2; occ = np.zeros((R, X), np.int32)
    def mark(i, k, tx, ty):
        pr = prof[i][k]; g = int(round((ty + pr.y0) / S)); xo = tx + pr.x0
        a = np.floor((xo + pr.left) / S).astype(int); b = np.ceil((xo + pr.right) / S).astype(int)
        for j in range(pr.n):
            if pr.ok[j] and 0 <= g + j < R: occ[g + j, max(a[j], 0):max(b[j], 0)] = 1
    for i, d, tx, ty in placed: mark(i, 0 if int(d) % 360 == 0 else 1, tx, ty)
    out = []
    for i in sorted(left_items, key=lambda i: -prof[i][0].area):
        P = np.concatenate([np.zeros((R, 1), np.int32), np.cumsum(occ, axis=1, dtype=np.int32)], axis=1)
        best = None
        for k, pr in enumerate(prof[i]):
            n = pr.n
            if n > R: continue
            a = np.floor(pr.left / S).astype(int); b = np.ceil(pr.right / S).astype(int) + 1   # +1: the piece does not start on a cell edge
            Xn = X - int(b.max()) - 1; G = R - n + 1
            if Xn < 1: continue
            bad = np.zeros((G, Xn), np.int32)
            for j in range(n):
                if pr.ok[j]: bad += P[j:j + G, b[j]:b[j] + Xn] - P[j:j + G, max(a[j], 0):max(a[j], 0) + Xn]
            free = bad == 0
            if not free.any(): continue
            xs = np.where(free.any(axis=0))[0][0]; g = int(np.argmax(free[:, xs]))
            if best is None or xs < best[0]: best = (xs, k, g)
        if best is None: raise RuntimeError("raster full")
        xs, k, g = best; pr = prof[i][k]; tx = xs * S - pr.x0; ty = g * S - pr.y0
        mark(i, k, tx, ty); out.append((i, float(pr.deg), tx, ty))
    return out


def construct(items, W, seconds, seed=0, top=1):
    """Best `top` start layouts (placed lists, all pieces) found in about `seconds`; uses time.time() so the cost is counted."""
    rng = np.random.default_rng(seed); t0 = time.time(); prof = build_profiles(items); big = big_index(items)
    cand = []
    while time.time() - t0 < seconds * .5 or len(cand) < top:
        cand.append(front_construct(items, prof, big, W, rng))
    cand.sort(key=lambda c: c[0]); n_cand = len(cand); out = []
    rest = [i for i, it in enumerate(items) if i not in big for _ in it.slots]
    for L, pl, f in cand[:top]:
        extra = fill(items, prof, pl, W, rest, 2.2 * L); allp = pl + extra
        out.append(allp)
    return out, n_cand, time.time() - t0


def beam_construct(items, prof, big, W, rng, B=12, K=4, noise=.15, tail=0.15):
    """Same placement as front_construct but B partial layouts are kept at each step; a layout is scored by the cloth under its front
    (sum of the front, that is piece area + empty space) plus a little of its longest point."""
    R = int(W // S); seq = []
    types = sorted(big, key=lambda i: -prof[i][0].area * rng.uniform(1 - noise, 1 + noise))
    for i in types: seq += [i] * len(items[i].slots)
    states = [(0.0, np.zeros(R), [])]
    for i in seq:
        kids = []
        for _, f, placed in states:
            for k, pr in enumerate(prof[i]):
                n = pr.n
                if n > R: continue
                win = np.lib.stride_tricks.sliding_window_view(f, n)
                x0 = np.max(win - pr.left, axis=1) + GAP
                inc = np.sum(np.where(pr.ok, x0[:, None] + pr.right - win, 0.0), axis=1) * S
                cost = inc + 1.0 * pr.h * (x0 + pr.w) * .5
                for g in np.argpartition(cost, min(K, len(cost) - 1))[:K]:
                    nf = f.copy(); seg = nf[g:g + n]; np.maximum(seg, np.where(pr.ok, x0[g] + pr.right, seg), out=seg)
                    sc = nf.sum() * S + tail * nf.max() * W + rng.uniform(0, 1) * 1e3
                    kids.append((sc, nf, placed + [(i, float(pr.deg), x0[g] - pr.x0, g * S - pr.y0)]))
        kids.sort(key=lambda t: t[0]); states = kids[:B]
    sc, f, placed = min(states, key=lambda t: t[1].max())
    return float(f.max()), placed, f
