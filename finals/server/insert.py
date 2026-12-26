"""Post-compression by valid insertion (issue #74).  Experimental; not installed in planner.py.

    insert(items, placed, W, seconds, seed) -> (placed, length, stats)      # never longer than the input
    probe(items, placed, W)                 -> how much room a finished layout leaves for single-piece relocation

Pieces are taken out and put back one at a time, only at positions that overlap nothing: no "overlap first, separate later".
The set of ALL valid positions of a piece is computed exactly: inner rectangle of the cloth minus the no-fit polygons (NFP) of
the pieces lying on it. The right side of that rectangle is the target length, so every position in it is short enough and the
piece takes the one nearest to its old place ("near"), the leftmost one ("left") or a random corner ("rand").

One step, from a valid layout of length L:
  shorten   target = L - step; take out the pieces beyond the target plus a few neighbours, insert them large to small
  shuffle   target = L; take out a small group, insert it elsewhere (same length, other structure)
A piece without room may push out one or two smaller movable pieces, which are then inserted again; if anything is left over the
step is undone. After some accepted steps the SLP of polish.py moves all pieces at once (also without overlap).
`items`/`placed` are in the engine frame (core.build_items, MarkerRun.best): placed = [(item, deg, tx, ty)]."""
from __future__ import annotations
import math, random, time
import numpy as np
import shapely
from shapely.geometry import Polygon, box
from .core import rot
from . import polish

EPS = 0.0005          # mm: NFPs are shrunk by this much, so that exact fits (a slot as wide as the piece) are not lost to rounding
TOL = polish.SAFE     # accepted overlap depth (mm); the exam allows 0.01


# ---------------------------------------------------------------- no-fit polygons
def convex_parts(poly):
    """Convex pieces covering `poly` exactly: triangles merged greedily while the union stays convex. List of (n,2) arrays."""
    parts = [shapely.get_coordinates(t)[:3] for t in shapely.get_parts(shapely.constrained_delaunay_triangles(poly))]
    parts = [p for p in parts if Polygon(p).area > 1e-9]; ar = [Polygon(p).area for p in parts]
    i = 0
    while i < len(parts):
        merged = False
        keys = {tuple(v) for v in parts[i]}
        for j in range(i + 1, len(parts)):
            if len(keys & {tuple(v) for v in parts[j]}) < 2: continue
            h = shapely.convex_hull(shapely.multipoints(np.vstack([parts[i], parts[j]])))
            if h.area - ar[i] - ar[j] < 1e-6:
                parts[i] = shapely.get_coordinates(h)[:-1]; ar[i] = h.area; del parts[j], ar[j]; merged = True; break
        if not merged: i += 1
    return parts


def nfp0(pa, pb, rel):
    """NFP of parts pb turned by rel against parts pa at 0, shrunk by EPS: translations of b for which the interiors overlap."""
    s = 1 if rel == 180 else -1                                  # Minkowski sum of a and minus (b turned by rel)
    sums = [(p[:, None] + s * q[None]).reshape(-1, 2) for p in pa for q in pb]
    g = shapely.multipoints(np.vstack(sums), indices=np.repeat(np.arange(len(sums)), [len(x) for x in sums]))
    return shapely.union_all(shapely.convex_hull(g)).buffer(-EPS, join_style="mitre")


def _parts_of(v):
    p = Polygon(v); return convex_parts(p if p.is_valid else p.buffer(0))


def _table_row(a):
    parts, k, keys = a
    return {(keys[k], keys[m], rel): nfp0(parts[k], parts[m], rel) for m in range(k, len(parts)) for rel in (0, 180)}


def nfp_table(items, procs=1):
    """All NFPs of an order (items of every size), once: they depend on the pieces only, so every marker and process can share them."""
    from concurrent.futures import ProcessPoolExecutor
    vs = {}
    for it in items: v = np.asarray(it.piece["vertices"], float); vs[v.tobytes()] = v
    keys = list(vs); out = {}
    with ProcessPoolExecutor(procs) as ex:
        parts = list(ex.map(_parts_of, vs.values()))
        for d in ex.map(_table_row, [(parts, k, keys) for k in range(len(keys))]): out.update(d)
    return out


class Shapes:
    """Item shapes at 0/180 and their NFPs: from `table` (nfp_table) or computed on first use."""
    def __init__(self, items, table=None):
        self.key, self.v, self.parts, self.table, seen = [], [], [], table or {}, {}
        for it in items:                                        # the same piece may appear as two items (per_set mode)
            v = np.asarray(it.piece["vertices"], float); k = v.tobytes()
            if k not in seen: seen[k] = len(self.v); self.v.append(v); self.parts.append(None)
            self.key.append(seen[k])
        self.hash = list(seen); self.area = [Polygon(v).area for v in self.v]; self.cache = {}; self.t_nfp = 0.0

    def bounds(self, i, deg):
        v = self.v[self.key[i]] * (-1 if deg == 180 else 1); return (*v.min(0), *v.max(0))

    def _parts(self, k):
        if self.parts[k] is None: self.parts[k] = _parts_of(self.v[k])
        return self.parts[k]

    def nfp(self, i, di, j, dj):
        """Region of (t_j - t_i) for which item j at angle dj overlaps item i at angle di."""
        a, b = self.key[i], self.key[j]; rel = (dj - di) % 360; c = self.cache.get((a, b, rel, di))
        if c is None:
            t = time.perf_counter(); neg = lambda g: shapely.transform(g, lambda x: -x); ha, hb = self.hash[a], self.hash[b]
            base = self.table.get((ha, hb, rel))
            if base is None:
                o = self.table.get((hb, ha, rel))                # b against a: the same region mirrored (rel 0), or the same (rel 180)
                base = nfp0(self._parts(a), self._parts(b), rel) if o is None else o if rel == 180 else neg(o)
                self.table[ha, hb, rel] = base
            c = self.cache[a, b, rel, di] = base if di == 0 else neg(base); self.t_nfp += time.perf_counter() - t
        return c


# ---------------------------------------------------------------- layout
class Layout:
    def __init__(self, items, placed, W, shapes=None):
        self.items, self.W, self.sh = items, W, shapes or Shapes(items)
        self.P = [(int(i), int(round(d)) % 360, float(x), float(y)) for i, d, x, y in placed]
        x0 = min(self.box(k)[0] for k in range(len(self.P)))
        self.P = [(i, d, x - x0, y) for i, d, x, y in self.P]

    def box(self, k):
        i, d, x, y = self.P[k]; b = self.sh.bounds(i, d); return b[0] + x, b[1] + y, b[2] + x, b[3] + y

    def length(self): return max(self.box(k)[2] for k in range(len(self.P)))

    def free_region(self, k, deg, others, x_max, window=None):
        """Every valid translation of piece k at angle deg, right edge <= x_max, against `others` (indices)."""
        i = self.P[k][0]; b = self.sh.bounds(i, deg)
        lo = [-b[0], -b[1]]; hi = [x_max - b[2], self.W - b[3]]
        if hi[1] < lo[1] and hi[1] > lo[1] - TOL: hi[1] = lo[1]   # piece as wide as the cloth
        if window:
            (cx, cy), r = window; lo = [max(lo[0], cx - r), max(lo[1], cy - r)]; hi = [min(hi[0], cx + r), min(hi[1], cy + r)]
        if hi[0] < lo[0] or hi[1] < lo[1]: return None
        g, off = [], []
        for o in others:
            io, do, xo, yo = self.P[o]; n = self.box(o)
            # translations that can touch o at all: bounding boxes overlap
            if n[0] - b[2] > hi[0] or n[2] - b[0] < lo[0] or n[1] - b[3] > hi[1] or n[3] - b[1] < lo[1]: continue
            g.append(self.sh.nfp(io, do, i, deg)); off.append((xo, yo))
        pad = 1e-7                                                # keeps a zero-width rectangle a polygon
        room = box(lo[0] - pad, lo[1] - pad, hi[0] + pad, hi[1] + pad)
        if not g: return room
        g = np.array(g, dtype=object); off = np.repeat(np.array(off), shapely.get_num_coordinates(g), axis=0)
        r = room.difference(shapely.union_all(shapely.transform(g, lambda c: c + off)))
        return None if r.is_empty else r

    def find(self, k, others, x_max, how, rnd, window=None, ref=None):
        """Best valid (deg, x, y) for piece k or None. ref = old (x, y) for how='near'."""
        i, d0, x, y = self.P[k]; best = None; angles = [int(a) % 360 for a in self.items[i].angles]
        c0 = self.sh.bounds(i, d0); c0 = (x + (c0[0] + c0[2]) / 2, y + (c0[1] + c0[3]) / 2)     # centre of the old bounding box
        for deg in angles:
            b = self.sh.bounds(i, deg); t0 = (c0[0] - (b[0] + b[2]) / 2, c0[1] - (b[1] + b[3]) / 2)
            r = self.free_region(k, deg, others, x_max, (t0, window) if window else None)
            if r is None: continue
            if how == "near":
                q = shapely.get_coordinates(shapely.shortest_line(shapely.points(t0), r))[1]; s = math.dist(q, t0)
            else:
                c = shapely.get_coordinates(r)
                n = int(np.argmin(c[:, 0] + 1e-3 * c[:, 1])) if how == "left" else rnd.randrange(len(c))
                q = c[n]; s = (q[0] + b[2]) if how == "left" else rnd.random()
            if best is None or s < best[0]: best = (s, deg, float(q[0]), float(q[1]))
        return best and best[1:]

    def ok(self, ks, tol=TOL):
        """Exact recheck of the pieces ks against everything (does not trust the NFPs)."""
        polys = np.array([self.poly(k) for k in range(len(self.P))], dtype=object); t = shapely.STRtree(polys)
        for k in ks:
            b = polys[k].bounds
            if b[0] < -tol or b[1] < -tol or b[3] > self.W + tol: return False
            for j in t.query(polys[k], predicate="intersects"):
                if j != k and polish._check([polys[k], polys[j]], self.W)[0] > tol: return False
        return True

    def poly(self, k):
        i, d, x, y = self.P[k]; return Polygon(np.asarray(rot(self.items[i].piece["vertices"], d)) + (x, y))


# ---------------------------------------------------------------- one step
def reinsert(L, out, x_max, how, rnd, fixed=(), max_push=4, window=400.0):
    """Insert the pieces `out` into the layout L (in place), large to small. True if all of them found a valid position."""
    area = lambda k: L.sh.area[L.sh.key[L.P[k][0]]]
    todo = sorted(out, key=lambda k: -area(k)); inside = [k for k in range(len(L.P)) if k not in set(out)]; pushed = set(); moved = set(out)
    while todo:
        k = todo.pop(0); i = L.P[k][0]
        p = L.find(k, inside, x_max, how, rnd, window) if how == "near" else None
        p = p or L.find(k, inside, x_max, how, rnd)
        if p is None:                                            # no room: push out one or two smaller pieces near the old place
            if len(pushed) >= max_push: return None
            bk = L.box(k); ck = ((bk[0] + bk[2]) / 2, (bk[1] + bk[3]) / 2)
            dist = lambda j: math.dist(ck, ((L.box(j)[0] + L.box(j)[2]) / 2, (L.box(j)[1] + L.box(j)[3]) / 2))
            cand = sorted((j for j in inside if j not in pushed and j not in fixed and area(j) < area(k)), key=dist)[:6]
            groups = [(j,) for j in cand] + [(cand[a], cand[b]) for a in range(min(3, len(cand))) for b in range(a + 1, min(3, len(cand)))]
            for gr in groups:
                if len(pushed) + len(gr) > max_push: continue
                rest = [j for j in inside if j not in gr]
                p = L.find(k, rest, x_max, "near", rnd, window)
                if p: inside = rest; pushed |= set(gr); moved |= set(gr); todo = sorted(todo + list(gr), key=lambda j: -area(j)); break
            if p is None: return None
        L.P[k] = (i, *p); inside.append(k)
    return moved


def insert(items, placed, W, seconds=20.0, seed=0, pinned=(), slp_every=6, slp_seconds=3.0, p_shuffle=0.5, group=(1, 5),
           step0=0.002, min_step=0.02, table=None, log=None):
    """Improve a valid layout for `seconds`. `pinned`: indices into `placed` that must not move (then no SLP, which moves everything).
    `table`: nfp_table of the order; without it the NFPs are computed here and count against `seconds`."""
    t0 = time.time(); rnd = random.Random(seed); L = Layout(items, placed, W, Shapes(items, table)); n = len(L.P); fixed = set(pinned)
    st = {"L0": L.length(), "shorten": [0, 0], "shuffle": [0, 0], "slp": [0, 0], "gain_insert": 0.0, "gain_slp": 0.0, "nfp_s": 0.0}
    cur = L.length(); step = step0 * cur; since = 0; polys = [L.poly(k) for k in range(n)]
    tol = max(TOL, polish._check(polys, W)[0] + 1e-6)            # an engine layout may start slightly above TOL: never make it worse
    if tol > 0.006: raise ValueError(f"input layout overlaps by {tol:.4f} mm")
    st["tol"] = tol

    def slp(sec):
        nonlocal cur
        if fixed or sec <= 0.2: return
        st["slp"][0] += 1; P, l, _ = polish.slp(items, L.P, W, seconds=sec, tol=tol)
        if l < cur - 1e-6:
            st["slp"][1] += 1; L.P = Layout(items, P, W, L.sh).P; st["gain_slp"] += cur - L.length(); cur = L.length()

    slp(min(slp_seconds, seconds / 4))
    while (left := seconds - (time.time() - t0)) > slp_seconds:
        shuffle = rnd.random() < p_shuffle; kind = "shuffle" if shuffle else "shorten"; st[kind][0] += 1; save = list(L.P)
        x_max = cur if shuffle else cur - step
        out = set() if shuffle else {k for k in range(n) if L.box(k)[2] > x_max}
        if out & fixed: step = max(step / 2, min_step); continue
        free = [k for k in range(n) if k not in fixed and k not in out]
        if free:                                                 # a few neighbours of a random piece (of a beyond-target piece half of the time)
            c = {k: ((L.box(k)[0] + L.box(k)[2]) / 2, (L.box(k)[1] + L.box(k)[3]) / 2) for k in range(n)}
            s = rnd.choice(sorted(out)) if out and rnd.random() < .5 else rnd.choice(free)
            out |= set(sorted(free, key=lambda k: math.dist(c[k], c[s]))[:rnd.randint(*group) if shuffle else rnd.randint(0, group[1])])
        how = rnd.choice(["left", "rand"]) if shuffle else rnd.choice(["near", "near", "left"])
        moved = reinsert(L, out, x_max, how, rnd, fixed)
        same = moved is not None and all(math.dist(L.P[k][2:], save[k][2:]) < .01 and L.P[k][1] == save[k][1] for k in moved)
        if moved is None or same or not L.ok(moved, tol) or L.length() > x_max + 1e-6: L.P = save; good = False
        else: good = True
        if good:
            st[kind][1] += 1; since += 1; new = L.length(); st["gain_insert"] += cur - new; cur = new
            if log and not shuffle: log(f"  {time.time() - t0:6.1f}s {cur:.3f} step {step:.3f} {how} moved {len(moved)}")
        if not shuffle: step = min(step * 1.5, .01 * cur) if good else max(step * .7, min_step)
        if since >= slp_every: slp(min(slp_seconds, seconds - (time.time() - t0) - slp_seconds)); since = 0
    slp(seconds - (time.time() - t0))
    st.update(L=cur, nfp_s=L.sh.t_nfp, wall=time.time() - t0)
    return L.P, cur, st


# ---------------------------------------------------------------- step 0: is there any room at all?
def probe(items, placed, W, edge=1.0, table=None):
    """Take out one piece at a time, all others stay. edge_*: pieces within `edge` mm of the right end, and how many of them have a
    valid position ending at least 1/5/10 mm earlier. other: pieces with a valid position elsewhere (>20 mm away) inside the length."""
    L = Layout(items, placed, W, Shapes(items, table)); n = len(L.P); E = L.length(); r = {"n": n, "L": E, "edge": 0, "in1": 0, "in5": 0, "in10": 0, "other": 0}
    rnd = random.Random(0)
    for k in range(n):
        rest = [j for j in range(n) if j != k]; i, d, x, y = L.P[k]
        if L.box(k)[2] > E - edge:
            r["edge"] += 1; p = L.find(k, rest, E, "left", rnd)
            gain = E - (p[1] + L.sh.bounds(i, p[0])[2]) if p else 0
            for m in (1, 5, 10): r[f"in{m}"] += int(gain >= m)
        for a in items[i].angles:
            a = int(a) % 360; g = L.free_region(k, a, rest, E); u, v = L.sh.bounds(i, d), L.sh.bounds(i, a)
            here = (x + (u[0] + u[2] - v[0] - v[2]) / 2, y + (u[1] + u[3] - v[1] - v[3]) / 2)     # same bounding-box centre at angle a
            if g is not None and not g.within(shapely.points(here).buffer(20)): r["other"] += 1; break
    r["nfp_s"] = L.sh.t_nfp
    return r
