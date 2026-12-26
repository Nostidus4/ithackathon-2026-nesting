"""F8: chains of good markers with an optimised, reusable seam.

A seam a|b is optimised once on the pair (local coordinates, short layout): only pieces whose centroid lies inside the
window around the junction may move, pieces to the left stay, pieces to the right move rigidly with the shrinking strip
(engine job option "seam"). The result is cut back into two sets of changed pieces (right fringe of a, left fringe of b)
and a pitch (distance between the origins of a and b). A chain a a a a re-uses the same seam for every junction;
the whole chain is assembled in f64 and checked exactly, so no long layout ever passes through the f32 engine.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np
from scipy.optimize import linear_sum_assignment
from .core import MarkerRun, rot, to_placements, max_overlap
from .planner import edge_profile

CHANGED = 0.02     # mm: a piece moved more than this relative to its rigid position counts as changed


def _centroid(v):
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(v, v[1:] + v[:1]):
        c = x1 * y2 - x2 * y1; a += c; cx += (x1 + x2) * c; cy += (y1 + y2) * c
    return (cx / (3 * a), cy / (3 * a)) if abs(a) > 1e-9 else (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))


def placed_polys(items, placed):
    """Absolute vertices (engine frame, f64) of every entry of `placed`."""
    return [[[x + tx, y + ty] for x, y in rot(items[int(i)].piece["vertices"], int(round(r)) % 360)] for i, r, tx, ty in placed]


class Block:
    """A column laid out in its own frame (min x = 0), optionally half-turned about the centre of the strip."""
    def __init__(self, P, col, turn=False):
        W = P.o.W; self.col, self.turn, self.L = col, turn, col.L
        self.items = P.items(col.n, col.flips); pl = P.shifted(col, 0.0)
        if turn: pl = [(i, (r + 180) % 360, col.L - x, W - y) for i, r, x, y in pl]
        self.placed = pl
        polys = placed_polys(self.items, pl)
        self.pr, self.pl_ = edge_profile(polys, W, 1), edge_profile(polys, W, -1)
        self.n = col.n
        self.flips = tuple((v - f if turn else f) for v, f in zip(col.n, col.flips)) if col.flips else ()


def combine(P, blocks):
    """Items and key map of the union of blocks: returns (n, flips, items, key) with key[(size, piece id, angle|0)] = item index."""
    n = tuple(sum(b.n[i] for b in blocks) for i in range(len(P.S)))
    flips = tuple(sum(b.flips[i] for b in blocks) for i in range(len(P.S))) if P.mode == "per_set" else ()
    items = P.items(n, flips); fixed = P.mode == "per_set"
    key = {(it.size, it.piece["id"], it.angles[0] if fixed else 0): i for i, it in enumerate(items)}
    return n, flips, items, key


def map_index(P, blocks, items_key):
    """For each block: function (block item index, rotation) -> index in the combined items."""
    n, flips, items, key = items_key; fixed = P.mode == "per_set"
    def f(b, i, r):
        it = b.items[i]; return key[(it.size, it.piece["id"], float(round(r) % 360) if fixed else 0)]
    return f


@dataclass
class Pair:
    A: Block
    B: Block
    off: float                # origin of B relative to the origin of A (no seam optimisation)
    tot: float                # length of the concatenation
    n: tuple
    flips: tuple
    items: list
    warm: dict                # {"strip_width", "items"}: engine warm start, A starts at x = .01
    na: int


def pair_up(P, A: Block, B: Block, gap=.05):
    """Edge-profile concatenation of two blocks (same method as Planner.concat, with explicit orientations)."""
    W = P.o.W
    s = A.pr + B.pl_; off = float(np.max(s[np.isfinite(s)], initial=0.0)) + gap
    tot = max(A.L, off + B.L)
    ik = combine(P, [A, B]); n, flips, items, key = ik; fx = map_index(P, [A, B], ik)
    out = [(fx(b, i, r), r, x + dx + .01, y) for b, dx in ((A, 0.0), (B, off)) for i, r, x, y in b.placed]
    return Pair(A, B, off, tot, n, flips, items, {"strip_width": tot + .06, "items": out}, len(A.placed))


def run_engine(P, pair, seconds, mode, seed=0, margin=300.0, attempt=2.0, step0=4.0, workers=1, explore_frac=.4):
    """mode 'seam': window recompression; 'full': ordinary warm start run (explore + compress). Returns MarkerRun."""
    run = MarkerRun(P.o, pair.items, seconds, seed, workers, explore_frac if mode == "full" else 1.0, pair.warm)
    if mode == "seam":
        lo, hi = pair.off - margin + .01, max(pair.A.L, pair.off) + margin + .01
        run.job["seam"] = {"lo": lo, "hi": hi, "attempt": attempt, "step0": step0}
    run.run(); return run


@dataclass
class Seam:
    pair: Pair
    shrink: float
    placed: list              # engine result
    match: list               # warm index -> result index
    chA: list                 # warm indices (< na) of A pieces that changed
    chB: list                 # warm indices (>= na) of B pieces that changed
    pitch: float              # origin of B relative to origin of A after the seam
    L: float = 0.0            # exact length of the pair layout (f64)
    overlap: float = 0.0


def make_seam(P, pair: Pair, placed, strip_width):
    """Cut an engine result of `pair` back into per-piece changes (f64)."""
    s = pair.warm["strip_width"] - strip_width
    wp = pair.warm["items"]; w_poly = placed_polys(pair.items, wp); r_poly = placed_polys(pair.items, placed)
    wc = np.array([_centroid(v) for v in w_poly]); rc = np.array([_centroid(v) for v in r_poly])
    wid = np.array([int(w[0]) for w in wp]); rid = np.array([int(r[0]) for r in placed])
    match = [-1] * len(wp)
    for t in set(wid):
        wi = np.where(wid == t)[0]; ri = np.where(rid == t)[0]
        if len(wi) != len(ri): raise ValueError("piece count changed")
        d0 = np.linalg.norm(rc[ri][None] - wc[wi][:, None], axis=2)
        d1 = np.linalg.norm(rc[ri][None] - (wc[wi] - [s, 0])[:, None], axis=2)
        r, c = linear_sum_assignment(np.minimum(d0, d1))
        for a, b in zip(r, c): match[wi[a]] = ri[b]
    chA, chB = [], []
    for j in range(len(wp)):
        ref = wc[j] if j < pair.na else wc[j] - [s, 0]
        if np.linalg.norm(rc[match[j]] - ref) > CHANGED: (chA if j < pair.na else chB).append(j)
    pl = to_placements(pair.items, placed)
    L = max(x for q in pl for x, _ in q["vertices"]); ov, out = max_overlap(pl, P.o.W)
    return Seam(pair, s, placed, match, chA, chB, pair.off - s, L, max(ov, out))


def assemble(P, seq, seams):
    """seq: blocks in order; seams[i] joins seq[i] and seq[i+1] (its pair must be (seq[i], seq[i+1])).
    Returns (n, flips, items, placed) of the chain; raises ValueError if one piece is changed by two seams."""
    ik = combine(P, seq); n, flips, items, key = ik; fx = map_index(P, seq, ik)
    X = [.0]
    for sm in seams: X.append(X[-1] + sm.pitch)
    out = []
    for bi, b in enumerate(seq):
        pos = {j: (fx(b, i, r), r, x + X[bi], y) for j, (i, r, x, y) in enumerate(b.placed)}
        done = set()
        for side, k in ((0, bi), (1, bi - 1)):
            if k < 0 or k >= len(seams): continue
            sm = seams[k]
            idx = sm.chA if side == 0 else sm.chB
            for j in idx:
                jb = j if side == 0 else j - sm.pair.na
                if jb in done: raise ValueError("a piece is moved by both seams")
                done.add(jb)
                i, r, tx, ty = sm.placed[sm.match[j]]
                it = sm.pair.items[int(i)]
                pos[jb] = (key[(it.size, it.piece["id"], float(round(r) % 360) if P.mode == "per_set" else 0)], r, tx - .01 + X[k], ty)
        out += [pos[j] for j in range(len(b.placed))]
    return n, flips, items, out


def chain_check(P, seq, seams):
    """Exact (f64) length and overlap of an assembled chain."""
    n, flips, items, placed = assemble(P, seq, seams)
    pl = to_placements(items, placed); L = max(x for q in pl for x, _ in q["vertices"]); ov, out = max_overlap(pl, P.o.W)
    return n, flips, items, placed, L, max(ov, out)
