"""The last part of the search: the markers of the best plan are compressed further, a few at a time with several engine threads each.

Two markers usually carry about three quarters of the wasted fabric, and during the search every marker gets a single thread. At equal total
time this part gave +0.18 points of pooled efficiency (issue #79: 140 s, 8 cores, 10 orders x 2 seeds, 95 % CI 0.05 to 0.30, 15 of 20 pairs)."""
from __future__ import annotations
import threading, time
from concurrent.futures import ThreadPoolExecutor
from .core import MarkerRun

WORKERS = 4               # engine threads per marker; 8 on one marker at a time was no better (+0.09)
MIN_ROUND = 10.0          # no further round with less time than this
MIN_SECONDS = 15.0        # shorter than this the search uses the time better (not measured below 49 s)


def share(planner, wanted: float) -> float:
    """Part of the planner's time for the endgame; 0 when the budget is short or there are too few cores to give one marker several."""
    return wanted if planner.procs >= WORKERS and wanted * planner.budget >= MIN_SECONDS else 0.0


def run(planner, seconds: float) -> int:
    """Compress the markers of the current best plan until `seconds` have passed. Returns how many became shorter."""
    from .planner import CFG                                 # planner imports this module
    fill = bool(CFG["end_fill"]); t0 = time.time(); layers = planner.ilp(planner.usable()); planner.prof["end_ilp"] = time.time() - t0
    if not layers or planner.stop_flag: return 0
    end = time.time() + seconds; lanes = max(1, planner.procs // WORKERS); done = set(); started = set(); better = []
    weight = {n: (planner.cols[n].L * v) ** .7 for n, v in layers.items()}

    def squeeze(n):
        with planner.lock:
            left = end - time.time() - .3; waiting = sum(w for m, w in weight.items() if m not in done)
            if planner.stop_flag or left < 1: return
            T = min(left, max(2.0, left * lanes * weight[n] / waiting)); c = planner.cols[n]
            if fill and started.issuperset(m for m in weight if m != n): T = left                 # the last one to start takes what is left: a lane that ends early idles
            started.add(n); planner.prof["end_planned"] = planner.prof.get("end_planned", 0.0) + T
            planner.jobs += 1; key = planner.jobs; planner.stats["end"] = planner.stats.get("end", 0) + 1
            job = MarkerRun(planner.o, planner.items(n, c.flips), T, key * 7919 % 100003, WORKERS, .2, {"strip_width": c.L + .05, "items": planner.shifted(c)})
            flips = c.flips; planner.running[key] = (job, n)
        kill = threading.Timer(max(.5, min(T + 2, end - time.time())), job.stop); kill.start()
        t1 = time.time()
        try: found = job.run()
        finally: kill.cancel(); planner.tick("end_job", t1)
        shorter = bool(found) and planner.accept(n, flips, found[1])
        with planner.lock: planner.running.pop(key, None); done.add(n); planner.cols[n].seconds += T * WORKERS
        if shorter: better.append(n); planner.improved("end", n)

    def safe(n):
        try: squeeze(n)
        except Exception as e: done.add(n); planner.last_err = f"endgame {e!r}"        # the plan found by the search is still there
    for _ in range(3 if fill else 1):                       # lanes that finish early: another round with the time left, from the layouts reached
        with ThreadPoolExecutor(lanes) as pool: list(pool.map(safe, sorted(layers, key=lambda n: -weight[n])))
        if planner.stop_flag or end - time.time() < MIN_ROUND: break
        done.clear(); started.clear(); planner.prof["end_rounds"] = planner.prof.get("end_rounds", 0) + 1
    return len(better)
