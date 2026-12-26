"""Beam over whole layouts (issue #118): several starts for a short time, the worse ones are dropped, the best go on with the rest of the time.

One run of the engine gets stuck in the arrangement of the large pieces; runs with different seeds share few neighbouring pairs, and the
rank after a short look predicts the final rank. The job is one thread, stage after stage, so it takes the place of one fresh job."""
from __future__ import annotations
import random, threading, time
from .core import MarkerRun, max_overlap, to_placements
from .pairs import PairRun, _Col

STAGES = ((4, 1 / 12), (2, 1 / 6), (1, 1 / 3))        # (layouts kept or started, share of the job time for each of them); the shares add up to 1 for one start per kept layout


class BeamRun:
    """One fresh job as a beam. Same interface as MarkerRun (run, stop, err). Whatever valid layout a stage has found is kept: a stage
    that fails or is stopped never loses it, and a job with no layout at all gives the plain job for the time that is left."""

    def __init__(self, pl, n, fl, seconds, seed, stages=STAGES, pairs=None):
        """pairs = (table, share of pieces, lowest gain, split, share of starts through pairs) or None."""
        self.pl, self.n, self.fl, self.T, self.seed, self.stages, self.pairs = pl, n, fl, seconds, seed, tuple(stages), pairs
        self.cur = None; self.stopped = False; self.err = ""; self.used = 0; self.lock = threading.Lock(); self.rng = random.Random(seed); self.items = None

    def one(self, run):
        with self.lock:
            if self.stopped: return None
            self.cur = run
        try: res = run.run()
        except Exception as e: self.err = "beam: " + repr(e); return None
        self.err = run.err or self.err; return res

    def start(self, seconds, seed):
        if self.pairs and self.rng.random() < self.pairs[4]:
            return self.one(PairRun(self.pl, self.n, self.fl, seconds, seed, *self.pairs[:4]))
        return self.one(MarkerRun(self.pl.o, self.items, seconds, seed, 1, .5))

    def more(self, res, seconds, seed):
        try:
            warm = {"strip_width": res[0] + .05, "items": self.pl.shifted(_Col(self.n, self.fl, res[1]))}
            r = self.one(MarkerRun(self.pl.o, self.items, seconds, seed, 1, .2, warm))
        except Exception as e: self.err = "beam: " + repr(e); return res
        return r if r and r[0] < res[0] and self.valid(r) else res

    def valid(self, res):
        try: ov, out = max_overlap(to_placements(self.items, res[1]), self.pl.o.W)
        except Exception: return False
        return max(ov, out) <= .004

    def run(self):
        t0 = time.time(); self.items = self.pl.items(self.n, self.fl); pool = []
        for i, (count, share) in enumerate(self.stages):
            if self.stopped: break
            if i == 0:
                for j in range(count):
                    r = self.start(max(.3, self.T * share), self.seed + j)
                    if r and self.valid(r): pool.append(r)
                    if self.stopped: break
            else: pool = [self.more(r, max(.3, self.T * share), self.seed + 100 * i + j) for j, r in enumerate(sorted(pool, key=lambda r: r[0])[:count])]
            if not pool: break
        if pool: return min(pool, key=lambda r: r[0])
        if self.stopped: return None
        return self.one(MarkerRun(self.pl.o, self.items, max(.5, self.T - (time.time() - t0)), self.seed, 1, .5))      # the plain job, for what is left

    def stop(self):
        with self.lock:
            self.stopped = True
            if self.cur: self.cur.stop()
