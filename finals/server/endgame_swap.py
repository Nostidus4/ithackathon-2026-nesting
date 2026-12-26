"""Endgame as column generation from excellent columns (issue F48), switched on by CFG["end_swap"] = 1.

1. endgame.run compresses the markers of the plan for a share of the time (they become the good sources);
2. rounds: the LP over all columns gives a value per set of each size (duals); the sources are the densest compressed markers, alone or two
   in a row (a cloned block); their sets are exchanged for other sizes towards the mixes whose predicted length is lowest against the duals
   (swap.SwapRun, one engine thread each), then the columns nearest to entering the plan are compressed with several threads;
3. endgame.run again on the markers of the new plan; the plan itself is the integer programme over every column (the caller solves it).
Idea of the exchange and the predicted loss per exchanged set: experiments/swap.py (F40, F43)."""
from __future__ import annotations
import itertools, random, threading, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.optimize import linprog
from .core import MarkerRun
from . import endgame, swap

LOSS = .003              # predicted loss of density per exchanged set
MOST = 3                 # most exchanged sets
CLONE = (.003, .002)     # bonus on the density of a block twice the same, of two different blocks (they have more places to match)


def usable_swap(pl):
    return pl.mode != "per_set" and not pl.prot and len(pl.S) > 1 and swap.same_kit(pl.o)


def duals(pl, us):
    ns = list(us); r = linprog([us[n].L for n in ns], A_eq=np.array(ns, float).T, b_eq=pl.q, method="highs")
    return r.eqlin.marginals if r.status == 0 else None


def targets(pl, us, y, k, rng, clone):
    """k (source, mix, predicted gain) with the best gain against the duals, one per mix, with some noise. A source is a mix, or a pair of mixes
    (two blocks in a row; the same twice = a cloned block). clone = 0: swap only; 1: clone only; 2: half and half (the caller asks twice)."""
    A, W = pl.A, pl.o.W; D = sorted(((float(A @ n) / (us[n].L * W), n) for n in us if sum(n) > 1), reverse=True)[:12]
    if clone:
        T = [n for _, n in sorted(((float(A @ n) / (us[n].L * W), n) for n in us if 2 <= sum(n) <= 7), reverse=True)][:9]; D = []
        for i, a in enumerate(T):
            for b in T[i:]:
                if 6 <= sum(a) + sum(b) <= 14: D.append((float(A @ a + A @ b) / ((us[a].L + us[b].L) * W) + CLONE[a != b], (a, b)))
        D.sort(reverse=True); D = D[:12]
    best = {}
    for d, s in D:
        n = tuple(x + y_ for x, y_ in zip(*s)) if clone else s
        for m in itertools.product(*[range(max(0, a - MOST), a + MOST + 1) for a in n]):
            h = sum(abs(a - b) for a, b in zip(n, m)) // 2
            if sum(m) != sum(n) or h > MOST or any(v > q for v, q in zip(m, pl.q)): continue
            L = float(A @ m) / (d * (1 - LOSS * h) * W)
            if m in us and us[m].L <= L * 1.0005: continue
            g = (float(y @ m) - L) / L + rng.gauss(0, .002)
            if g > best.get(m, (-9,))[0]: best[m] = (g, s)
    return [(s, m, g) for m, (g, s) in sorted(best.items(), key=lambda t: -t[1][0])[:k]]


def source(pl, us, s):
    """(mix, flips, length, placed) as swap.SwapRun wants it."""
    if not isinstance(s[0], tuple): c = us[s]; return s, c.flips, c.L, c.placed
    a, b = s; fl, w = pl.concat(us[a], us[b]); return tuple(x + y for x, y in zip(a, b)), fl, w["strip_width"] - .06, w["items"]


def _launch(pl, run, n, T):
    """Run one engine job registered with the planner (so that stop() reaches it); returns the engine result."""
    with pl.lock:
        pl.jobs += 1; key = pl.jobs; pl.running[key] = (run, n)
    kill = threading.Timer(max(.5, T + 3), run.stop); kill.start()
    try: return run.run()
    finally: kill.cancel(); pl.running.pop(key, None)


def run(pl, seconds):
    """Returns a dict of counts for the report."""
    end = time.time() + seconds; CF = pl.cfg; a, cshare, rounds = CF["end_swap_a"], CF["end_swap_c"], max(1, int(CF["end_swap_rounds"]))
    info = {"tried": 0, "hit": 0, "clone_tried": 0, "clone_hit": 0, "rounds": 0}; origin = {}; rng = random.Random(pl.jobs + 17)
    if not usable_swap(pl): endgame.run(pl, seconds); return info
    endgame.run(pl, seconds * a)
    span = (1 - a - cshare) * seconds / rounds; ts, tc = .6 * span, .4 * span; K = pl.procs; lanes = max(1, pl.procs // endgame.WORKERS); more = {}
    for r in range(rounds):
        if pl.stop_flag or end - time.time() < cshare * seconds + ts + tc: break
        us = pl.usable(); y = duals(pl, us)
        if y is None: break
        busy = set()
        T = targets(pl, us, y, K - K // 3, rng, 0); seen = {m for _, m, _ in T}
        T += [t for t in targets(pl, us, y, 3 * K, rng, 1) if t[1] not in seen][:K // 3]; srcs = []
        for s, m, g in T: srcs.append((m, isinstance(s[0], tuple), source(pl, us, s)))
        with pl.lock: base = pl.jobs * 7919 % 100003
        def one(t):
            i, (m, cl, src) = t
            if pl.stop_flag: return m, cl, None
            try: return m, cl, _launch(pl, swap.SwapRun(pl, src, m, ts, base + i), m, ts)
            except Exception as e: pl.last_err = f"endswap {e!r}"; return m, cl, None
        with ThreadPoolExecutor(K) as ex: R = list(ex.map(one, enumerate(srcs)))
        for m, cl, res in R:
            info["tried"] += 1; info["clone_tried"] += cl
            if res and pl.accept(m, (), res[1]): info["hit"] += 1; info["clone_hit"] += cl; origin[m] = "clone" if cl else "swap"
        pl.stats["end_swap"] = pl.stats.get("end_swap", 0) + len(R); info["rounds"] += 1
        if pl.stop_flag: break
        us = pl.usable(); y = duals(pl, us); plan = pl.ilp(us)
        if y is None or not plan: continue
        C = sorted(((float(y @ m) / us[m].L - 1 - .002 * more.get(m, 0), m) for m in us if m not in plan and sum(m) > 1), reverse=True)[:lanes]
        def squeeze(m):
            c = pl.cols[m]; more[m] = more.get(m, 0) + 1
            with pl.lock: base = pl.jobs * 7919 % 100003; w = {"strip_width": c.L + .05, "items": pl.shifted(c)}; fl = c.flips
            job = MarkerRun(pl.o, pl.items(m, fl), tc, base, endgame.WORKERS, .2, w)
            res = _launch(pl, job, m, tc)
            if res and pl.accept(m, fl, res[1]) and m in origin: info["hit"] += 0
            with pl.lock: pl.cols[m].seconds += tc * endgame.WORKERS
        with ThreadPoolExecutor(lanes) as ex: list(ex.map(lambda t: squeeze(t[1]), C))
    info["origin"] = origin
    if not pl.stop_flag and end - time.time() > 1: endgame.run(pl, end - time.time())
    return info
