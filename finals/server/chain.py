"""Chains of compressed blocks inside one marker (issue #83).

A block is a finished layout. Blocks are put side by side along the cloth, each as far left as the edge profiles of ALL earlier blocks
allow, and the order (with half turns where the direction mode allows them) is chosen by annealing. A chain is worth
pi . n - (1 - gain) * length, with pi the LP price of one set of each size, so the search looks for the marker the cutting plan
misses and not for the densest one. Frames, turning and seams are those of Planner.concat: every seam keeps .05 mm of air.
"""
from __future__ import annotations
import itertools, math, random
from dataclasses import dataclass
from typing import Hashable
import numpy as np
from scipy.optimize import linprog
from .core import build_items, edge_profile, rot, to_placements

GAP = .05          # air at every seam (mm), as in Planner.concat
EXACT = 7          # best_order enumerates everything up to this many blocks


@dataclass(frozen=True, eq=False)
class Block:
    """uid names the layout in every cache: a layout that changes (a column got shorter) needs a new uid. Compared and hashed by identity."""
    uid: Hashable
    n: tuple
    L: float
    flips: tuple
    placed: list     # engine frame of build_items(n, flips), leftmost point at x = 0


def _items(o, mode, prot, n, flips):
    return build_items(o, dict(zip(o.sizes, n)), mode, dict(zip(o.sizes, flips)) if flips else None, prot)


def make_block(o, mode, prot, n, flips, placed, uid) -> Block:
    xs = [x for q in to_placements(_items(o, mode, prot, n, flips), placed, shift=False) for x, _ in q["vertices"]]; x0 = min(xs)
    return Block(uid, tuple(n), max(xs) - x0, tuple(flips or ()), [(int(i), r, x - x0, y) for i, r, x, y in placed])


class Seams:
    def __init__(self, o, mode, prot, step=4.0):
        self.o, self.mode, self.prot, self.step = o, mode, prot or {}, step
        self.can_turn = mode != "one_way" and not self.prot
        self._prof, self._off = {}, {}

    def items(self, n, flips): return _items(self.o, self.mode, self.prot, n, flips)

    def placed(self, b, turn):
        if not turn: return b.placed
        if not self.can_turn: raise ValueError("blocks may not be turned in this mode")
        return [(i, (r + 180) % 360, b.L - x, self.o.W - y) for i, r, x, y in b.placed]

    def profiles(self, b, turn):
        """(right, left): furthest right x per band and MINUS the furthest left x, so right_a + left_b is the start b needs after a."""
        k = (b.uid, bool(turn)); p = self._prof.get(k)
        if p is None:
            it = self.items(b.n, b.flips)
            polys = [[[px + x, py + y] for px, py in rot(it[i].piece["vertices"], int(round(r)) % 360)] for i, r, x, y in self.placed(b, turn)]
            p = self._prof[k] = tuple(edge_profile(polys, self.o.W, side, self.step) for side in (1, -1))
        return p

    def offset(self, a, b):
        """Smallest distance between the starts of a and a later b, both (Block, turn). Never negative: starts follow the order."""
        k = (a[0].uid, bool(a[1]), b[0].uid, bool(b[1])); d = self._off.get(k)
        if d is None: d = self._off[k] = float(np.max(self.profiles(*a)[0] + self.profiles(*b)[1], initial=0.0)) + GAP   # empty bands are -inf
        return d

    def starts(self, seq, overlap=0.0):
        """Each block is tested against all earlier ones: behind a short block, its two neighbours can touch each other.
        overlap > 0 lets every pair of blocks go that much deeper (a warm start the engine has to repair); no start is left of 0."""
        x = []
        for j, b in enumerate(seq): x.append(max((x[i] + max(0.0, self.offset(seq[i], b) - overlap) for i in range(j)), default=0.0))
        return x, max((v + b.L for v, (b, _) in zip(x, seq)), default=0.0)

    def length(self, seq): return self.starts(seq)[1]

    def table(self, blocks):
        """(states, D, L) for the searches: states = [(Block, turn)], D[a, b] = offset(states[a], states[b])."""
        st = [(b, t) for b in blocks for t in ((False, True) if self.can_turn else (False,))]
        R, F = (np.array([self.profiles(*s)[k] for s in st]) for k in (0, 1))
        return st, np.array([np.maximum((r + F).max(1), 0.0) for r in R]) + GAP, np.array([b.L for b, _ in st])


def _length(s, D, L):
    """Seams.length on table indices; D and L are plain lists because that is much faster for a few blocks."""
    if not s: return 0.0
    xs = [0.0]; tot = L[s[0]]
    for c in s[1:]:
        x = 0.0
        for u, a in zip(xs, s):
            v = u + D[a][c]
            if v > x: x = v
        xs.append(x); v = x + L[c]
        if v > tot: tot = v
    return tot


def best_order(seams, blocks):
    """Shortest chain of exactly these blocks. Exact up to EXACT blocks, above that insertion plus local search. Ties: input order, unturned."""
    if not blocks: return [], 0.0
    uniq = list(dict.fromkeys(blocks)); st, D, L = seams.table(uniq); T = len(st) // len(uniq); lab = [uniq.index(b) for b in blocks]; m = len(lab)
    if m <= EXACT:
        P = np.array(list(dict.fromkeys(itertools.permutations(lab)))) * T; best = None       # equal blocks: each order once
        for turn in itertools.product(range(T), repeat=m):
            S = P + np.array(turn); X = np.zeros(S.shape); tot = L[S[:, 0]].copy()
            for j in range(1, m):
                for i in range(j): np.maximum(X[:, j], X[:, i] + D[S[:, i], S[:, j]], out=X[:, j])
                np.maximum(tot, X[:, j] + L[S[:, j]], out=tot)
            k = int(np.argmin(tot))
            if best is None or tot[k] < best[0] - 1e-9: best = (float(tot[k]), S[k])
        s = [int(c) for c in best[1]]
    else:
        D, L = D.tolist(), L.tolist(); s = []; f = lambda s: _length(s, D, L)
        for l in lab: s = min((s[:p] + [l * T + t] + s[p:] for p in range(len(s) + 1) for t in range(T)), key=f)
        cur = f(s)
        while True:                                          # move one block (any turn) or swap two, best improvement
            near = [r[:p] + [s[i] // T * T + t] + r[p:] for i in range(m) for r in (s[:i] + s[i + 1:],) for p in range(m) for t in range(T)]
            for i, j in itertools.combinations(range(m), 2): z = list(s); z[i], z[j] = z[j], z[i]; near.append(z)
            z = min(near, key=f); v = f(z)
            if v >= cur - 1e-9: break
            s, cur = z, v
    seq = [st[c] for c in s]; return seq, seams.length(seq)


def build(seams, seq, overlap=0.0):
    """Warm start of a chain, as Planner.concat for two blocks: (n, flips, warm, total)."""
    xs, tot = seams.starts(seq, overlap); n = tuple(map(sum, zip(*(b.n for b, _ in seq)))); flips = (); fixed = seams.mode == "per_set"
    if fixed:                                                # a turned block turns its sets: the unturned ones become the turned ones
        flips = tuple(map(sum, zip(*([v - f if t else f for v, f in zip(b.n, b.flips or (0,) * len(b.n))] for b, t in seq))))
    key = {(it.size, it.piece["id"], it.angles[0] if fixed else 0): i for i, it in enumerate(seams.items(n, flips))}; out = []
    for (b, t), dx in zip(seq, xs):
        it = seams.items(b.n, b.flips)
        out += [(key[(it[i].size, it[i].piece["id"], float(round(r) % 360) if fixed else 0)], r, x + dx + .01, y) for i, r, x, y in seams.placed(b, t)]
    return n, flips, {"strip_width": tot + .06, "items": out}, tot


def duals(ns, L, q):
    """Price (mm) of one more set of each size, in the order of the entries of n; None when the columns cannot make the order.
    HiGHS marginals are d(cost)/d(q), so pi . q = cost and pi . n <= L for every column. The rows are equalities: a price may be negative.
    With fewer active columns than sizes the LP is degenerate and the prices are not unique: this is one valid choice among several."""
    if not len(ns): return None
    r = linprog(np.asarray(L, float), A_eq=np.array(ns, float).T, b_eq=np.asarray(q, float), method="highs")
    return np.array(r.eqlin.marginals, float) if r.status == 0 else None


def anneal(seams, pool, pi, q, km, Lmax, gain, rng, iters, kmin=3, kmax=6, avoid=(), top=5):
    """[(score, seq)], best first, one chain per size mix n, mixes in `avoid` left out. gain(seq) must depend on seq alone (it is memoised).
    Deterministic for a given rng state and iters. The walk may pass through chains shorter than kmin and through avoided mixes at a
    penalty (the limits are only connected through smaller chains), but they are never returned."""
    q = [int(v) for v in q]; Lmax = math.inf if Lmax is None else Lmax; avoid = {tuple(int(v) for v in n) for n in avoid}
    pool = [b for b in dict.fromkeys(pool) if sum(b.n) <= km and all(v <= u for v, u in zip(b.n, q))]
    if isinstance(rng, random.Random): rng = np.random.default_rng(rng.getrandbits(64))
    if not pool or iters < 1 or kmin > kmax: return []
    st, D, L = seams.table(pool); D, L = D.tolist(), L.tolist(); S = len(st); T = S // len(pool)
    N = [b.n for b, _ in st]; val = [float(np.dot(pi, n)) for n in N]; memo, found = {(): (0.0, 0, (0,) * len(q))}, {}

    def ev(s):
        """(score, violations, n) or None when a limit is broken."""
        k = tuple(s)
        if k in memo: return memo[k]
        n = tuple(map(sum, zip(*[N[c] for c in s]))); r = None
        if sum(n) <= km and all(v <= u for v, u in zip(n, q)):
            seq = [st[c] for c in s]; l = (1 - gain(seq)) * _length(s, D, L)
            if l <= Lmax + 1e-9:
                r = (sum([val[c] for c in s]) - l, max(0, kmin - len(s)) + (n in avoid), n)
                if not r[1] and (n not in found or r[0] > found[n][0]): found[n] = (r[0], k)
        memo[k] = r; return r

    def start():
        s = []
        for c in rng.integers(S, size=4 * kmax).tolist():
            if len(s) < max(kmin, 1) and ev(s + [c]): s.append(c)
        return s

    # temperature and penalty from the spread of random chains: no length in mm enters
    probe = [ev(start())[0] for _ in range(64)]; T0 = max(float(np.std(probe)), 1e-6 * max(L)); pen = T0 + max(map(abs, probe))
    runs = max(1, min(4, iters // 2000)); per = iters // runs
    for _ in range(runs):
        s = start(); r = ev(s); e = r[0] - pen * r[1]; t = T0; cool = .003 ** (1 / per)
        for u, a, b, c in rng.random((per, 4)).tolist():
            t *= cool; k = len(s); z = s.copy(); i = int(a * k)
            if u < .4 and k: z[i] = int(b * S)                                               # replace
            elif u < .6 and k > 1: j = int(b * (k - 1)); j += j >= i; z[i], z[j] = z[j], z[i]     # swap
            elif u < .75 and k and T == 2: z[i] ^= 1                                        # half turn
            elif u < .875:                                                                  # insert
                if k >= kmax: continue
                z.insert(int(a * (k + 1)), int(b * S))
            elif k: del z[i]                                                                # remove
            r = ev(z)
            if r is None: continue
            v = r[0] - pen * r[1]
            if v >= e or c < math.exp((v - e) / t): s, e = z, v
    # the winners get their exact best order; only kept when it scores better under gain() and still fits
    for n, (v, k) in sorted(found.items(), key=lambda x: (-x[1][0], x[0]))[:2 * top]:
        if len(k) <= EXACT: at = {x: i for i, x in enumerate(st)}; ev([at[x] for x in best_order(seams, [st[c][0] for c in k])[0]])
    return [(v, [st[c] for c in k]) for n, (v, k) in sorted(found.items(), key=lambda x: (-x[1][0], x[0]))[:top]]
