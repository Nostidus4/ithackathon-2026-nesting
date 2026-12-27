"""Size swap (issue #115): a good marker is the start for a neighbouring mix. Some sets are exchanged for other sizes, piece by piece at the
same place, the engine repairs the small overlaps and compresses. The arrangement of the large pieces, which a search from nothing finds only by
luck, is kept. Idea of copying positions from a similar marker and compacting: US patent 5703781."""
from __future__ import annotations
import random, threading, time
from .core import MarkerRun

SPREADS = (1.03, 1.06, 1.1, 1.15)          # start stretched along the length until the engine can separate the pieces; a failed try costs its whole
SHORT = 10.                                # time, so jobs shorter than this many seconds start with the second value (46 of 48 starts work, against 37)


def same_kit(o):
    """True when every size has the same pieces in the same order and number, so that one size can take the place of another."""
    k = [[(p["id"], int(p["quantity"])) for p in o.by_size[s]] for s in o.sizes]; return all(x == k[0] for x in k)


def _turn(d): return -1 if int(round(d)) % 360 == 180 else 1


def _box(v, d, x=0., y=0.):
    s = _turn(d); X = [s * a + x for a, _ in v]; Y = [s * b + y for _, b in v]; return min(X), max(X), min(Y), max(Y)


def _nth(items):
    seen, out = {}, []
    for t in items: k = seen.get(t.size, 0); seen[t.size] = k + 1; out.append((t.size, k))
    return out


def exchange(o, src, n, placed, dst, m, rng):
    """Layout of the mix n (items src) -> start for the mix m (items dst), same number of sets. Surplus sets give their places to the sizes in
    need, both in size order (nearest sizes meet). Which copies go is random. Box centres stay, every piece stays inside the width."""
    S = list(o.sizes); a, b = _nth(src), {k: i for i, k in enumerate(_nth(dst))}
    give = [i for i, (u, v) in enumerate(zip(n, m)) for _ in range(max(0, u - v))]; take = [i for i, (u, v) in enumerate(zip(n, m)) for _ in range(max(0, v - u))]
    if len(give) != len(take): return None
    P = [[*a[int(i)], float(d), x, y] for i, d, x, y in placed]
    for i, j in zip(give, take):
        for k, pc in enumerate(o.by_size[S[i]]):
            old = [q for q in P if q[0] == S[i] and q[1] == k]
            for q in rng.sample(old, int(pc["quantity"])):
                u = _box(pc["vertices"], *q[2:]); v = _box(o.by_size[S[j]][k]["vertices"], q[2])
                q[0] = S[j]; q[3] = (u[0] + u[1] - v[0] - v[1]) / 2; q[4] = (u[2] + u[3] - v[2] - v[3]) / 2
    out = []
    for s, k, d, x, y in P:
        if (s, k) not in b: return None
        i = b[s, k]; B = _box(dst[i].piece["vertices"], d, x, y); out.append((i, d, x, y + max(0., .01 - B[2]) - max(0., B[3] - o.W + .01)))
    return out if all(len(t.slots) == sum(q[0] == i for q in out) for i, t in enumerate(dst)) else None


class SwapRun:
    """Same interface as MarkerRun (run, stop, err). A start that the engine cannot separate is stretched a little more; if none works,
    the job becomes a fresh search for the time that is left."""

    def __init__(self, pl, src, n, seconds, seed, workers=1):
        self.workers = workers; self.pl, self.src, self.n, self.T, self.seed = pl, src, n, seconds, seed     # src: (mix, flips, length, placed)
        self.cur = None; self.stopped = False; self.err = ""; self.used = False; self.lock = threading.Lock()

    def stage(self, items, seconds, explore, warm=None):
        run = MarkerRun(self.pl.o, items, max(.3, seconds), self.seed, self.workers, explore, warm)
        with self.lock:
            if self.stopped: return None
            self.cur = run
        res = run.run(); self.err = run.err or self.err; return res

    def run(self):
        t0 = time.time(); p = self.pl; k, fl, L, placed = self.src; items = p.items(self.n, ())
        try:
            w = exchange(p.o, p.items(k, fl), k, placed, items, self.n, random.Random(self.seed)); L *= max(1., float(p.A @ self.n) / float(p.A @ k))
            for f in SPREADS[self.T < SHORT:] if w else ():
                left = self.T - (time.time() - t0)
                if left < .4 * self.T or self.stopped: break
                x0 = min(_box(items[i].piece["vertices"], d, x * f, y)[0] for i, d, x, y in w); q = [(i, d, x * f - x0 + .01, y) for i, d, x, y in w]
                width = max(_box(items[i].piece["vertices"], d, x, y)[1] for i, d, x, y in q) + .1
                r = self.stage(items, left, .4, {"strip_width": max(width, L * f), "items": q})
                if r: self.used = True; return r
        except Exception as e: self.err = "swap: " + repr(e)
        return None if self.stopped else self.stage(items, self.T - (time.time() - t0), .5)

    def stop(self):
        with self.lock:
            self.stopped = True
            if self.cur: self.cur.stop()
