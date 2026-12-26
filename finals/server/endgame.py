"""The last part of the search: the markers of the best plan are compressed further, a few at a time with several engine threads each.

Two markers usually carry about three quarters of the wasted fabric, and during the search every marker gets a single thread. At equal total
time this part gave +0.18 points of pooled efficiency (issue #79: 140 s, 8 cores, 10 orders x 2 seeds, 95 % CI 0.05 to 0.30, 15 of 20 pairs):
+0.59 from the compression, -0.33 because the search before it was cut to 65 % of its time, and -0.08 because the final shortening found less.
The side lane avoids that cut: from CFG["side_from"] on, WORKERS of the threads compress markers of the plan found so far while the others go on
searching on the full schedule, so that new merges can also start from well compressed blocks."""
from __future__ import annotations
import threading, time
from concurrent.futures import ThreadPoolExecutor
from .core import MarkerRun

WORKERS = 4               # engine threads per marker; 8 on one marker at a time was no better (+0.09)
SIDE_JOB = .11           # length of one side-lane job, share of the search time
MIN_SECONDS = 15.0        # shorter than this the search uses the time better (not measured below 49 s)


def share(planner, wanted: float) -> float:
    """Part of the planner's time for the endgame; 0 when the budget is short or there are too few cores to give one marker several."""
    return wanted if planner.procs >= WORKERS and wanted * planner.budget >= MIN_SECONDS else 0.0


def side_lane(planner, until: float):
    """Compress markers of the best plan so far, one after another, until planner.elapsed() reaches `until`."""
    while not planner.stop_flag and until - planner.elapsed() > 2:
        left = until - planner.elapsed()
        with planner.lock: usable = planner.usable(); busy = {j[1] for j in planner.running.values()}        # the search adds markers meanwhile
        layers = planner.ilp(usable) if usable else None
        free = [n for n in layers or () if n not in busy]
        if not free: time.sleep(min(.5, left)); continue
        # fabric of the marker, discounted by the engine time already spent on it
        n = max(free, key=lambda n: planner.cols[n].L * layers[n] / (60 + planner.squeezed.get(n, 0)))
        T = min(max(2.0, SIDE_JOB * planner.budget), until - planner.elapsed() - .3)
        if until - planner.elapsed() - T < 4: T = until - planner.elapsed() - .3
        try: squeeze(planner, n, T, time.time() + until - planner.elapsed())
        except Exception as e: planner.last_err = f"side lane {e!r}"; time.sleep(.2)


def squeeze(planner, n, T: float, end: float) -> bool:
    """One compression of marker n with WORKERS threads for T seconds, stopped at `end`. True when it became shorter."""
    with planner.lock:
        if planner.stop_flag or T < 1: return False
        c = planner.cols[n]; flips = c.flips; planner.jobs += 1; key = planner.jobs; planner.stats["end"] = planner.stats.get("end", 0) + 1
        job = MarkerRun(planner.o, planner.items(n, flips), T, key * 7919 % 100003, WORKERS, .2, {"strip_width": c.L + .05, "items": planner.shifted(c)})
        planner.running[key] = (job, n)
    kill = threading.Timer(max(.5, min(T + 2, end - time.time())), job.stop); kill.start()
    try:
        found = job.run(); shorter = bool(found) and planner.accept(n, flips, found[1])
    finally:
        kill.cancel()
        with planner.lock: planner.running.pop(key, None); planner.cols[n].seconds += T * WORKERS; planner.squeezed[n] = planner.squeezed.get(n, 0) + T * WORKERS
    if shorter: planner.improved("end", n)
    return shorter


def run(planner, seconds: float) -> int:
    """Compress the markers of the current best plan until `seconds` have passed. Returns how many became shorter."""
    layers = planner.ilp(planner.usable())
    if not layers or planner.stop_flag: return 0
    end = time.time() + seconds; lanes = max(1, planner.procs // WORKERS); done = set(); better = []
    weight = {n: (planner.cols[n].L * v) ** .7 for n, v in layers.items()}

    def one(n):
        left = end - time.time() - .3; waiting = sum(w for m, w in weight.items() if m not in done)
        try:
            if left >= 1 and squeeze(planner, n, min(left, max(2.0, left * lanes * weight[n] / waiting)), end): better.append(n)
        except Exception as e: planner.last_err = f"endgame {e!r}"        # the plan found by the search is still there
        done.add(n)
    with ThreadPoolExecutor(lanes) as pool: list(pool.map(one, sorted(layers, key=lambda n: -weight[n])))
    return len(better)
