"""Endgame that also makes new markers out of the best ones (issue #123; CFG end_swap = share of the endgame for it, 0 = off).

The search ends with a few well compressed markers and many poor ones. A size swap (swap.py) copies the arrangement of a good marker to another mix,
so it is worth most when the markers of the plan have just been compressed:
  1. compress the markers of the plan (endgame.py);
  2. column generation: all threads swap sizes in the best markers, or put two good blocks in a row (often the same one twice) and swap sizes there.
     The duals of the layer LP say which mixes would shorten the plan; a new marker that is close to entering the plan may be compressed further;
  3. solve the plan again and compress its markers, the new ones included.
In 1 and 3 every marker has WORKERS threads; threads that no marker needs go on with 2.
Markers enter only through planner.accept(), and the old ones stay available, so the plan never gets longer than it was when a step began."""
from __future__ import annotations
import itertools, random, threading, time
import numpy as np
from scipy.optimize import linprog
from . import endgame, swap
from .core import MarkerRun

FIRST = .5                  # share of the compression time that comes before the swaps
MIN_SECONDS = 12.0          # shortest useful step 2, and shortest swap job (s)
ROUNDS = 2                  # a swap job takes 1 / ROUNDS of step 2, so that later jobs can start from the results of earlier ones;
LARGE = 6                   # a marker with more sets than this gets all of step 2
FLOOR = -.02                # predicted reduced cost below which a mix is not worth a job
MOST = 3                    # most sets exchanged
SOURCES = 12                # best markers, and best pairs of blocks, that serve as sources
LOSS = (.004, .002, 3)      # density lost against the source: per job (learned during the run, this value counts as 3 jobs) and per exchanged set
CONT = .006                 # expected gain of compressing a new marker once more
NOISE = .002                # spread of the predicted gains, for variety
AGAIN = .004                # a mix that was tried already is this much less attractive, per time


def possible(p):
    """Sizes must be exchangeable: the same pieces in every size, no fixed turn per piece or per set."""
    return p.mode != "per_set" and not p.prot and len(p.S) > 1 and swap.same_kit(p.o)


def steps(k, most=MOST):
    """All exchanges of at most `most` sets between k sizes: [(change per size, exchanged sets)], the empty one included."""
    return [(np.array(d), sum(map(abs, d)) // 2) for d in itertools.product(range(-most, most + 1), repeat=k) if not sum(d) and sum(map(abs, d)) <= 2 * most]


class Generator:
    """Step 2. Threads take jobs from pick() until the time is over."""

    def __init__(self, p, job_seconds):
        self.p, self.T = p, job_seconds; self.lock = threading.Lock(); self.rng = random.Random(p.jobs * 31 + 7); self.moves = steps(len(p.S)); self.tried: dict = {}; self.new: set = set()
        self.loss = [LOSS[0] * LOSS[2], LOSS[2]]; self.flying: dict = {}      # mix -> length it is expected to reach

    def duals(self, L):
        """Value of one set of each size. The markers being made count as if they had succeeded, so that the threads do not all go after the same gain."""
        cols = {**L, **{m: min(v, L.get(m, v)) for m, v in self.flying.items()}}
        r = linprog(list(cols.values()), A_eq=np.array(list(cols), float).T, b_eq=self.p.q, method="highs"); return r.eqlin.marginals if r.status == 0 else None

    def pick(self):
        """(kind, mix, source): the job with the best predicted reduced cost; None when there is none."""
        p = self.p
        with p.lock: us = p.usable(); L = {n: c.L for n, c in us.items()}; secs = {n: c.seconds for n, c in us.items()}; busy = {n for _, n in p.running.values()}
        y = self.duals(L) if us else None
        if y is None: return None
        Lm = p.lim["max_length"] or float("inf"); dens = {n: p.util(n, L[n]) for n in us}; S = sorted((n for n in us if sum(n) > 1), key=lambda n: -dens[n])
        src = [("swap", n, n, dens[n]) for n in S[:SOURCES]]; blocks = [n for n in S if 2 * sum(n) <= p.km or sum(n) <= p.km // 2][:9]
        pairs = [("clone", (a, b), tuple(u + v for u, v in zip(a, b)), float(p.A @ a + p.A @ b) / ((L[a] + L[b]) * p.o.W)) for a, b in itertools.combinations_with_replacement(blocks, 2)]
        src += sorted((s for s in pairs if 4 <= sum(s[2]) <= p.km), key=lambda s: -s[3])[:SOURCES]; lost = self.loss[0] / self.loss[1]; best = None
        for kind, s, n, d in src:
            base = np.array(n)
            for dm, h in self.moves:
                if kind == "swap" and not h: continue
                m = base + dm
                if (m < 0).any() or (m > p.q).any(): continue
                m = tuple(int(v) for v in m)
                if m in self.flying: continue
                Lp = float(p.A @ m) / (d * (1 - (lost if h else 0.0) - LOSS[1] * h) * p.o.W)
                if Lp > Lm or m in L and L[m] <= Lp * 1.0005: continue
                g = float(y @ m) / Lp - 1 + self.rng.gauss(0, NOISE) - AGAIN * self.tried.get(m, 0)
                if best is None or g > best[0]: best = (g, kind, m, s, Lp)
        for n in self.new:                                   # nearly good enough: compress it further
            if n in L and n not in self.flying and n not in busy:
                g = float(y @ n) / (L[n] * (1 - CONT * 60 / (60 + secs[n]))) - 1 + self.rng.gauss(0, NOISE)
                if best is None or g > best[0]: best = (g, "cont", n, n, L[n])
        return best[1:] if best and best[0] > FLOOR else None

    def one(self, end):
        """One job; False when nothing is left to do."""
        p = self.p
        with self.lock:
            job = self.pick()
            if not job: return False
            kind, m, s, Lp = job; self.tried[m] = self.tried.get(m, 0) + 1; self.flying[m] = Lp
        try:
            with p.lock:
                left = end - time.time() - .3
                if p.stop_flag or left < 1: return False
                T = left if left < 1.6 * self.T else self.T * (ROUNDS if sum(m) > LARGE else 1); T = min(T, left); p.jobs += 1; key = p.jobs; seed = key * 7919 % 100003; name = "end_" + kind; p.stats[name] = p.stats.get(name, 0) + 1; c = None
                if kind == "cont": c = p.cols[m]; run = MarkerRun(p.o, p.items(m, c.flips), T, seed, 1, .2, {"strip_width": c.L + .05, "items": p.shifted(c)}); d = 1.0
                elif kind == "clone":
                    a, b = (p.cols[x] for x in s); n = tuple(u + v for u, v in zip(*s)); warm = p.concat(a, b)[1]; length = warm["strip_width"] - .06; d = p.util(n, length)
                    run = MarkerRun(p.o, p.items(m, ()), T, seed, 1, .4, warm) if n == m else swap.SwapRun(p, (n, (), length, warm["items"]), m, T, seed)
                else: c = p.cols[s]; n = s; d = p.util(n, c.L); run = swap.SwapRun(p, (n, c.flips, c.L, c.placed), m, T, seed)
                p.running[key] = (run, m)
            kill = threading.Timer(max(.5, min(T + 2, end - time.time())), run.stop); kill.start()
            try: res = run.run()
            finally: kill.cancel()
            ok = bool(res) and p.accept(m, (), res[1])
            with p.lock:
                p.running.pop(key, None)
                if m in p.cols: p.cols[m].seconds += T; p.cols[m].runs += 1
                if ok: p.stats["end_new"] = p.stats.get("end_new", 0) + 1
            if ok:
                with self.lock: self.new.add(m)
            if kind != "cont" and n != m and not p.stop_flag:
                h = sum(abs(u - v) for u, v in zip(n, m)) // 2; loss = min(.05, 1 - p.util(m, res[0]) / d) if res and getattr(run, "used", True) else .05
                with self.lock: self.loss[0] += loss - LOSS[1] * h; self.loss[1] += 1; p.stats["end_swap_loss"] = round(self.loss[0] / self.loss[1], 4)
            if ok: p.improved("swap", m)
            return True
        except Exception as e: p.last_err = f"end swap {e!r}"; return True            # the plan of the search is still there
        finally:
            with self.lock: self.flying.pop(m, None)
            with p.lock: p.running.pop(locals().get("key"), None)

    def work(self, end):
        bad = 0
        while not self.p.stop_flag and end - time.time() > 1.3 and bad < 5:
            t = time.time()
            try: more = self.one(end)
            except Exception as e: self.p.last_err = f"end swap {e!r}"; more = True
            if not more: time.sleep(.5)                       # every candidate is being worked on, or nothing is worth a try now
            bad = bad + 1 if more and time.time() - t < .05 else 0          # an engine that fails at once must not be called in a loop

    def start(self, threads, end):
        ts = [threading.Thread(target=self.work, args=(end,), daemon=True) for _ in range(threads)]; [t.start() for t in ts]; return ts


def compress(p, gen, seconds):
    """endgame.run, while the threads that it leaves idle go on generating."""
    end = time.time() + seconds
    with p.lock: us = dict(p.usable())
    plan = p.ilp(us, limit=1.0, retry=False) or {}
    spare = p.procs - endgame.WORKERS * min(max(1, p.procs // endgame.WORKERS), len(plan)); ts = gen.start(max(0, spare), end) if seconds > MIN_SECONDS else []
    k = endgame.run(p, end - time.time()); [t.join(max(0.0, end + .5 - time.time())) for t in ts]; return k


def run(p, seconds, part):
    """Same use as endgame.run. part: share of the time for step 2."""
    end = time.time() + seconds; B = seconds * part
    if B < MIN_SECONDS or not possible(p): return endgame.run(p, seconds)
    gen = Generator(p, max(MIN_SECONDS, B / ROUNDS)); k = compress(p, gen, (seconds - B) * FIRST)
    if p.stop_flag: return k
    stop = min(end, time.time() + B); [t.join(max(0.0, stop + .5 - time.time())) for t in gen.start(p.procs, stop)]
    if p.stop_flag or end - time.time() < 1: return k
    k += compress(p, gen, end - time.time()); p.end_new = set(gen.new); return k
