"""Periodic blocks (issue #132): a small block of 2 to 4 sets is nested so that it fits against its own copy moved by P, then repeated.

The engine shortens the period P instead of the length of the block, so the right edge interlocks with the left edge of the next copy and there
is no seam left to repair (unlike issue #52). m copies at x + k * P make a marker of m times the block's mix; it is valid as it is, and it is
compressed freely like any other marker afterwards. Everything enters through Planner.accept(), so a failure here costs time and nothing else.

Order of work, decided in next() whenever a planner thread is free:
  1. nest a block for a mix the current plan uses (once from the marker the planner already has and once from
     scratch, which of them first alternates because neither is better on every order; then compress the block further);
  2. ask the LP which number of copies the plan would use; none: the block is worth nothing now;
  3. compress that marker freely and compare it with what the same sets cost without it.
It ends when the time share is used up, when the engine fails, or after PATIENCE results in a row without a gain.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
import numpy as np
from scipy.optimize import linprog
from .core import max_overlap, rot, to_placements

SETS = (2, 4)             # smallest and largest block
START, END = .25, .85     # part of the search in which blocks are nested: the plan has to exist, and the result has to be merged and compressed further
PATIENCE = 6              # an unwanted or unimproved block counts like a repetition without a gain
KEPT = .3                 # share of the overhang (width - P) still there after the free compression; 0 to 0.9, mean 0.3 on 14 markers of 7 orders (40 s each)
SAFE = 0.006               # as planner.SAFE_OVERLAP


@dataclass
class Block:
    n: tuple
    flips: tuple
    P: float
    placed: list
    width: float           # from the leftmost to the rightmost point of one copy, cut where it is narrowest; more than P when the copies interlock
    asked: int = 0         # largest number of sets its repetition has been decided for; asked again when larger markers open up


@dataclass
class Task:
    """What the planner thread carries from next() to done()."""
    kind: str
    n: tuple
    seconds: float
    block: Block | None = None
    start: list = field(default_factory=list)      # repeat: the copies, before compression
    ref: float = math.inf                          # repeat: cloth for the same sets without this marker


def repeated(placed, P, m):
    """Item numbers stay the same: build_items() lists the same pieces for m times the sets and m times the turned sets."""
    return [(i, d, x + k * P, y) for k in range(m) for i, d, x, y in placed]


def cut(ends, P):
    """Where to cut the endless layout. Every piece may be taken from any copy; ends = [(left, right)] of the pieces of one copy. Returns (width, left
    end, copy of every piece) of the narrowest block: its left end is the left end of some piece, and every other piece is the first copy right of it."""
    best = None
    for x0, _ in ends:
        k = [math.ceil((x0 - a) / P - 1e-9) for a, _ in ends]; w = max(b + j * P for (_, b), j in zip(ends, k)) - x0
        if best is None or w < best[0] - 1e-9: best = (w, x0, k)
    w, x0, k = best; return w, min(a + j * P for (a, _), j in zip(ends, k)), k


def times(v, m): return tuple(int(x) * m for x in v)


class Periodic:
    def __init__(self, share, gain):
        self.share, self.gain = share, gain        # share of the thread seconds; what merging and compressing usually gains: the copies have to beat that
        self.blocks: dict[tuple, Block] = {}; self.tries: dict[tuple, int] = {}; self.gains: list = []; self.spent = 0.0; self.active = 0
        self.off = share <= 0; self.why = ""; self.failed = 0

    # ---- choosing (planner.lock is held)
    def next(self, pl, f, us, used, limit):
        """(planner job, Task) or None. used: {mix: layers} of the current LP plan; limit: most sets a marker may have now."""
        if self.off or not us or not START <= f <= END or self.active >= max(1, pl.procs // 4): return None
        for b in self.blocks.values():
            if b.asked < limit and (job := self.repeat(pl, b, us, limit)): return self.begin(job)
        job = self.nest(pl, us, used, limit)
        return self.begin(job) if job else None

    def begin(self, job): self.active += 1; self.spent += job[1].seconds; return job
    def affords(self, pl, T): return self.spent + T <= self.share * pl.procs * pl.budget
    def stop(self, why): self.off, self.why = True, why

    def mixes(self, pl, us, used, lo=SETS[0]):
        """{block mix: cloth of the plan's markers with that size ratio}, then the best small markers with a token weight. Blocks of one set only
        where two copies of a larger one are not allowed (quantities, sets per marker, table)."""
        Lm = pl.lim["max_length"] or math.inf; out = {}
        def add(n, w):
            L = us[n].L if n in us else float(pl.A @ n) / (.85 * pl.o.W)
            if lo <= sum(n) <= SETS[1] and 2 * sum(n) <= pl.km and all(2 * v <= q for v, q in zip(n, pl.q)) and 2 * L <= 1.03 * Lm: out[n] = out.get(n, 0.0) + w
        for n, y in used.items():
            g = math.gcd(*n)
            for k in range(1, SETS[1] + 1): add(tuple(v // g * k for v in n), y * us[n].L)
        total = sum(out.values()) or 1.0
        for n in sorted((n for n in us if lo <= sum(n) <= SETS[1]), key=lambda n: -pl.util(n, us[n].L))[:3]: add(n, .1 * total)
        return out if out or lo == 1 else self.mixes(pl, us, used, 1)

    def nest(self, pl, us, used, limit):
        w = self.mixes(pl, us, used); w = {n: v for n, v in w.items() if 2 * sum(n) <= max(limit, 2 * SETS[0])}
        if not w: return None
        n = max(w, key=lambda n: w[n] / (1 + self.tries.get(n, 0)) ** 2); T = pl.job_time(n)
        if not self.affords(pl, T + pl.job_time(times(n, 2))) or T + pl.job_time(times(n, 2)) > pl.left(): return None
        t = self.tries[n] = self.tries.get(n, 0) + 1; fresh = (t + list(self.tries).index(n)) % 2 == 0; b = self.blocks.get(n); c = us.get(n)
        if t > 2 and b: flips, warm = b.flips, {"strip_width": b.P + .02, "items": list(b.placed)}
        elif c and not fresh: flips, warm = c.flips, self.tiled(pl, c)
        else: flips, warm = pl.rand_flips(n), None
        return ("block", n, flips, warm, T), Task("block", n, T)

    @staticmethod
    def tiled(pl, c):
        """A finished marker as the start of a block: the shortest shift at which its copy does not touch it (by the edge profiles)."""
        from .planner import edge_profile
        it = pl.items(c.n, c.flips); placed = pl.shifted(c)
        polys = [[[px + x, py + y] for px, py in rot(it[int(i)].piece["vertices"], int(round(r)) % 360)] for i, r, x, y in placed]
        s = edge_profile(polys, pl.o.W, 1) + edge_profile(polys, pl.o.W, -1)
        return {"strip_width": float(np.max(s[np.isfinite(s)], initial=1.0)) + .05, "items": placed}

    def repeat(self, pl, b, us, limit):
        """The number of copies the plan would use, chosen by the LP among all that quantities, limits and time allow."""
        Lm = pl.lim["max_length"] or math.inf; most = min(int(q // v) for v, q in zip(b.n, pl.q) if v); ms = []
        for m in range(2, min(most, max(limit, 2 * sum(b.n)) // sum(b.n), pl.km // sum(b.n)) + 1):
            n = times(b.n, m); L = m * b.P + KEPT * (b.width - b.P); T = pl.job_time(n)
            if L <= Lm and L <= pl.longest() and T <= pl.left() and self.affords(pl, T): ms.append((m, n, L))
        first = not b.asked; b.asked = limit
        if not ms: return None
        ns = list(us) + [n for _, n, _ in ms]; k = len(us); sol = pl.lp(ns, [c.L for c in us.values()] + [L for *_, L in ms])[1]
        want = {i: y * ms[i - k][2] for i, y in sol.items() if i >= k}
        if not want:
            if first: self.note(0.0)
            return None
        m, n, _ = ms[max(want, key=want.get) - k]; T = pl.job_time(n); start = repeated(b.placed, b.P, m); L = (m - 1) * b.P + b.width
        ref = self.cloth_without(n, us) * (1 - self.gain)
        if n in us: ref = min(ref, us[n].L)
        return ("repeat", n, times(b.flips, m), {"strip_width": L + .05, "items": start}, T), Task("repeat", n, T, b, start, ref)

    @staticmethod
    def cloth_without(n, us):
        r = linprog([c.L for c in us.values()], A_eq=np.array(list(us), float).T, b_eq=np.array(n, float), method="highs")
        return float(r.fun) if r.status == 0 else math.inf

    def note(self, gain):
        self.gains.append(gain)
        if len(self.gains) >= PATIENCE and max(self.gains[-PATIENCE:]) <= 0: self.stop("no gain")

    # ---- results (planner.lock is not held)
    def make_block(self, pl, n, flips, res):
        """Block of an engine result, None when copies would overlap. Exact outlines, enough copies to see every neighbour."""
        P, placed = res; ends = [(min(x), max(x)) for q in to_placements(pl.items(n, flips), placed, shift=False) for x in [[v[0] for v in q["vertices"]]]]
        width, x0, turns = cut(ends, P); placed = [(int(i), d, x + k * P - x0 + .01, y) for (i, d, x, y), k in zip(placed, turns)]; m = math.ceil(width / P) + 1
        if max(max_overlap(to_placements(pl.items(times(n, m), times(flips, m)), repeated(placed, P, m)), pl.o.W)) > SAFE: return None
        return Block(n, flips, P, placed, width)

    def done(self, pl, task, flips, res, stopped, err=""):
        """Bookkeeping after the engine ended: a block is kept when it interlocks and is shorter than before; a repeated marker is compared with the cloth without it."""
        block = None; error = err
        if task.kind == "block" and res:
            try: block = self.make_block(pl, task.n, flips, res)
            except Exception as e: error = repr(e)
        with pl.lock:
            self.active -= 1; st = pl.stats
            if task.kind == "repeat":
                c = pl.cols.get(task.n); L = c.L if c else math.inf
                if not stopped and math.isfinite(task.ref): g = max(-.02, 1 - L / task.ref); self.note(g if g > 1e-6 else 0.0); st["repeat_won"] = st.get("repeat_won", 0) + int(g > 1e-6)
                return
            if block:
                st["blocks_ok"] = st.get("blocks_ok", 0) + 1; st["blocks_interlock"] = st.get("blocks_interlock", 0) + int(block.width > block.P + 1e-3); old = self.blocks.get(task.n)
                if old is None or block.P < old.P * (1 - 1e-4): self.blocks[task.n] = block
                else: self.note(0.0)
            elif not stopped or error:
                self.failed += 1; st["blocks_failed"] = self.failed; pl.last_err = "periodic: " + (error.strip() or "copies overlap")[-200:]
            if not self.blocks and self.failed >= 3: self.stop("engine failed")
