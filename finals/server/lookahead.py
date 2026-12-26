"""Look-ahead for single pieces (issue F45; CFG look, off): is a piece that sits well now still in the right place once the others have moved?

A marker is searched as a sequential decision process. The unit is a line: a layout that the engine goes on compressing, step after step.
  action       move one or two of the pieces that hold the length (critical.weights) somewhere else (critical.moves): a new line starts there;
  consequence  in every step each line gets one engine run of look_secs with one thread: it removes the overlaps, then compresses the whole marker;
  value        the length after look_depth runs, the first one included. Until then a new line is only given up when it is more than LAG longer than
               the best one. What was shorter right after the move does not decide.
The line a move started from goes on without the move and gets the same runs, so both are compared after equal engine time. After look_depth runs
the look_beam shortest lines that really differ stay, and new moves start from them; the shortest line of all may be a starting point earlier.
A step has look_beam * (look_width + 1) runs, rounded up so that no core is idle: first the lines there are, the rest is filled with new moves. Most
moves therefore start in one step out of look_depth. Lines are kept when the search turns to another marker and comes back.

Counters: moves_won / plain_won = new best layouts with / without a move since the last one, late_won = those not reached in the first run after the
move. There are many more moves than plain lines, so these cannot be compared with each other. fair_* can: of the moves from one line in one step a
single one, fixed before its result is known, against that line after look_depth runs each (gain = mean shortening in % per run).

Layouts enter the plan only through planner.accept(), so a marker never gets longer and a failure changes nothing.
"""
from __future__ import annotations
import math, threading, time
from collections import deque
from dataclasses import dataclass, field
import numpy as np
from . import critical
from .core import MarkerRun, area, rot, to_placements

MARGIN = .4           # an engine run lasts 0.10 to 0.33 s longer than asked (see endgame_replan.py)
MIN_SECS = 1.0        # shortest run worth starting (s), unless look_secs itself is shorter
POWER = .7            # time per marker ~ (length x layers) ** POWER, as in endgame.py
SLACK = (.003, .01)   # room for a moved piece, by turns
# The engine first separates the pieces and prints its first layout the moment that succeeds. At a width that is too tight it can search until the
# time is over (three times 200 rounds without progress before it widens the strip by 4 %), and then it returns nothing at all.
PATIENCE = .4         # so a branch without a layout after this share of its time starts again
WIDE = .03            # with this much room, for the rest of the time
LAG = .015            # a line longer than the best one by more than this share is given up
SAME = .02            # a piece within this share of the cloth width is where it was
DIFFERENT = .01       # share of the piece area that must lie elsewhere to make another layout
PAIR = .3             # share of the moves that take two pieces
QUICK = 1.0           # limit (s) for solving the plan again; it happens beside the engines
AGAIN = .3            # a recently chosen piece is this much less likely to be chosen, per time


@dataclass(eq=False)
class Line:
    L: float
    placed: list
    at: list                                  # [(item, centre x, centre y, area)]
    ran: int = 0                              # engine runs, those of the line it came from included: equal numbers = equal engine time
    born: int | None = None                   # `ran` when it left the line it came from; None = the marker of the plan
    since: int | None = None                  # `ran` at the oldest move that has not yet led to a new best layout
    hold: np.ndarray | None = None            # critical.weights of this layout, computed once


@dataclass
class Result:
    line: Line                                # the line that ran, or from which the new one starts
    new: bool                                 # starts a new line
    moved: bool
    fair: bool                                # the move that is compared with its line for the fair_ counters
    L: float = math.inf                       # inf: nothing found, or refused by the plan
    placed: list | None = None


def run(planner, seconds: float) -> int:
    """Search around the markers of the current plan for at most `seconds`. Returns how many became shorter."""
    from .planner import CFG
    look = _Look(planner, seconds, CFG)
    try: look.run()
    except Exception as e: planner.last_err = f"lookahead {e!r}"           # the plan found so far is still there
    look.report(); return len(look.better)


class _Look:
    def __init__(self, planner, seconds, cfg):
        self.p = planner; self.end = time.time() + seconds; self.W = planner.o.W; self.procs = max(1, int(planner.procs))
        self.width, self.beam, self.depth = (max(1, int(cfg[k])) for k in ("look_width", "look_beam", "look_depth")); self.secs = float(cfg["look_secs"])
        self.lock = threading.Lock(); self.cv = threading.Condition(self.lock)     # never held while waiting for planner.lock
        self.plan = {}; self.first = 0.0; self.spent = {}; self.better = set(); self.steps = 0
        self.lines = {}; self.pairs = {}                                           # mix -> lines / [(moved line or None, its control, length at the start, ran when due)]
        self.rest = set(); self.plainly = set(); self.idle = 0                     # markers whose last step gave nothing / that go on without moves for a round; such steps in a row
        self.news = None; self.clerk = False                                       # what the background thread has to do / whether it runs
        self.pieces = {}; self.places = {}                                         # mix -> recently chosen pieces / places already tried
        self.closing = .5                                                          # seconds needed after a step to check and hand in its best layout
        self.seed = int(planner.rng.integers(2**31))
        self.count = dict.fromkeys(("steps", "runs", "plain_runs", "failed", "retries", "moves_won", "plain_won", "late_won", "fair_move", "fair_plain"), 0); self.gain = [0.0, 0.0, 0]

    def left(self): return self.end - time.time() - self.closing
    def cloth(self, plan): return sum(self.p.cols[n].L * v for n, v in plan.items())
    def report(self):
        saved = 100 * (1 - self.cloth(self.plan) / self.first) if self.first else 0.0; a, b, k = self.gain; per = 100 / (max(1, k) * self.depth)
        self.p.stats.update({f"look_{k}": v for k, v in self.count.items()}, look_fair_move_gain=round(a * per, 4), look_fair_plain_gain=round(b * per, 4), look_saved_pct=round(saved, 3))

    # ---- the plan, in a thread of its own: the cores go on meanwhile
    def tell(self, n):
        """Marker n is shorter (() = just solve). Only the latest news counts."""
        with self.cv:
            self.news = n
            if not self.clerk: self.clerk = True; threading.Thread(target=self.office, daemon=True).start()

    def office(self):
        while True:
            with self.cv:
                n, self.news = self.news, None
                if n is None or self.p.stop_flag: self.clerk = False; self.cv.notify_all(); return
            try: self.solve(n)
            except Exception as e: self.p.last_err = f"lookahead plan {e!r}"

    def solve(self, n):
        """The plan again (after an improvement other markers may carry the fabric) and the progress report. Like Planner.improved, but without holding
        planner.lock while solving: every engine run needs it to start, and stop() too."""
        p = self.p; us = p.usable(); limit = min(QUICK, .3 * (self.end - time.time())); y = None
        if us and (limit > .1 or not self.plan): y = p.ilp(us, limit=max(.1, limit), retry=False) or (None if self.plan else p.single_plan(us))
        if y and (not self.plan or self.cloth(y) < self.cloth(self.plan) - 1e-6): self.plan = y
        if not n or not self.plan or p.stop_flag: return
        u = p.total_area / (self.cloth(self.plan) * p.o.W)
        with p.lock:
            if u > p.best_u + 1e-6:
                p.best_u = u
                if p.on_update: p.on_update(p, "end", n, u)

    def wait(self, busy, until):
        with self.cv:
            while busy() and not self.p.stop_flag and time.time() < until: self.cv.wait(.05)

    # ---- which marker
    def pick(self):
        """The marker that is furthest behind its share of the time. When the last step of every marker gave nothing, all go on, without moves for a round."""
        w = {n: (self.p.cols[n].L * v) ** POWER for n, v in self.plan.items()}
        if all(n in self.rest for n in w): self.plainly = set(w); self.rest.clear()
        w = {n: v for n, v in w.items() if n not in self.rest}; total = sum(w.values()); time_ = sum(self.spent.get(n, 0.0) for n in w) + self.depth * self.secs
        return max(w, key=lambda n: time_ * w[n] / total - self.spent.get(n, 0.0))

    def run(self):
        if self.p.stop_flag or not self.fit(): return
        self.tell(()); self.wait(lambda: self.clerk, self.end); self.first = self.cloth(self.plan)
        while self.plan and not self.p.stop_flag and self.fit():
            t = time.time(); n = self.pick()
            try: self.round(n)
            except Exception as e: self.p.last_err = f"lookahead {e!r}"; self.rest.add(n); self.idle += 1
            if n in self.rest: self.wait(lambda: True, min(self.end, time.time() + min(2.0, .05 * 2 ** min(self.idle, 9))))         # a broken engine must not be started in a tight loop
            self.spent[n] = self.spent.get(n, 0.0) + time.time() - t
        self.wait(lambda: self.clerk, self.end)

    # ---- one marker
    def fit(self):
        """(runs, engine seconds) of a step that still ends in time; None: too late. Every core has the same number of runs, one thread each."""
        left = self.left(); waves = min(math.ceil(self.beam * (self.width + 1) / self.procs), int(left / (self.secs + MARGIN)))
        if waves > 0: return waves * self.procs, self.secs
        return (self.procs, left - MARGIN) if left - MARGIN >= min(MIN_SECS, self.secs) else None

    def round(self, n):
        """look_depth steps. The lines stay for the next round, however young they are."""
        p = self.p
        with p.lock: c = p.cols[n]; L, flips, placed = c.L, c.flips, list(c.placed)
        items = p.items(n, flips); lines = self.lines.setdefault(n, [])
        if all(s.L > L + 1e-6 for s in lines): lines.append(Line(L, placed, self.where(items, placed), max((s.ran for s in lines), default=0)))
        for _ in range(self.depth):
            size = self.fit()
            if p.stop_flag or size is None: return
            runs, secs = size; t = time.time(); go = sorted(lines, key=lambda s: s.L)[:runs]
            res = self.step(n, items, go, self.starts(go), runs - len(go), secs, n not in self.plainly); t1 = time.time()
            won = self.learn(n, items, flips, res); self.closing = max(self.closing, min(3.0, time.time() - t1 + .1))
            if not won and (all(r.L == math.inf for r in res) or t1 - t < .3 * secs): self.rest.add(n); self.idle += 1; return       # engine broken, or every run at its lower bound at once
            self.idle = 0
        self.plainly.discard(n)

    def starts(self, lines):
        """The look_beam shortest lines that differ, among those that have had their look_depth runs; the shortest of all is always one of them."""
        out = []
        for s in sorted(lines, key=lambda s: s.L):
            if len(out) == self.beam: break
            if (not out or not self.young(s)) and all(self.differ(s, o) for o in out): out.append(s)
        return out

    def young(self, s): return s.born is not None and s.ran - s.born < self.depth

    def learn(self, n, items, flips, res):
        """Hand in the best result, bring the lines up to date and drop those that have had their chance. True when the marker got shorter."""
        p = self.p; lines = self.lines[n]; pairs = self.pairs.setdefault(n, []); best = None; before = {r.line: (r.line.L, r.line.ran) for r in res}
        for r in sorted(res, key=lambda r: r.L):
            if r.L >= p.cols[n].L - 1e-6: break
            if p.accept(n, flips, r.placed): best = r; break
            r.L = math.inf                                                         # refused = not valid: the line keeps its last layout
        for r in res:
            L0, ran = before[r.line]; s = None
            if not r.new:
                s = r.line; s.ran += 1
                if r.L <= s.L + 1e-6: s.L, s.placed, s.at, s.hold = r.L, r.placed, self.where(items, r.placed), None
            elif r.L < math.inf: s = Line(r.L, r.placed, self.where(items, r.placed), ran + 1, ran, ran if r.moved and r.line.since is None else r.line.since); lines.append(s)
            if r.fair: pairs.append((s, r.line, L0, ran + self.depth))
            if r is best: win = s
        if best:
            self.better.add(n); self.count["plain_won" if win.since is None else "moves_won"] += 1; self.count["late_won"] += win.since is not None and win.ran - win.since > 1
            win.since = None; self.tell(n)
        for q in [q for q in pairs if q[1].ran >= q[3]]:                           # a move that failed gained nothing; one that was given up counts with its last length
            s, control, L0, _ = q; pairs.remove(q)
            if s in lines and s.ran != control.ran: continue                       # the last steps may not have room for every line
            L = s.L if s else L0; self.gain[0] += 1 - L / L0; self.gain[1] += 1 - control.L / L0; self.gain[2] += 1
            self.count["fair_move"] += L < control.L - 1e-6; self.count["fair_plain"] += control.L < L - 1e-6
        most = min(s.L for s in lines) * (1 + LAG); near = [s for s in lines if s.L <= most]; start = self.starts(near); controls = [q[1] for q in pairs]
        lines[:] = [s for s in lines if s in start or s in controls or s.L <= most and self.young(s)]
        return bool(best)

    def where(self, items, placed, shift=True):
        out = []; box = {}
        for i, deg, tx, ty in placed:
            k = int(i), int(round(deg)) % 360
            if k not in box: v = items[k[0]].piece["vertices"]; xs, ys = zip(*rot(v, k[1])); box[k] = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, area(v)
            x, y, a = box[k]; out.append((k[0], x + tx, y + ty, a))
        x0 = min(x for _, x, *_ in out) if shift else 0.0; return [(i, x - x0, y, a) for i, x, y, a in out]

    def near(self, a, b): return a[0] == b[0] and abs(a[1] - b[1]) < SAME * self.W and abs(a[2] - b[2]) < SAME * self.W

    def differ(self, s, o):
        """Copies of a piece are interchangeable, and the engine returns the pieces in any order."""
        rest = list(o.at); moved = 0.0
        for q in s.at:
            hit = next((r for r in rest if self.near(q, r)), None)
            if hit: rest.remove(hit)
            else: moved += q[3]
        return moved > DIFFERENT * sum(q[3] for q in s.at)

    # ---- one step: all runs in parallel
    def step(self, n, items, lines, start, fresh, secs, moving=True):
        """One run for every line and `fresh` new lines from the layouts in `start`. The lines run at once; the moves follow as they are found, and what
        is missing is filled with runs without a move from another seed, so no core waits for the end of the step."""
        self.steps += 1; self.count["steps"] += 1; share = [fresh // len(start) + (i < fresh % len(start)) for i in range(len(start))]
        jobs = deque((Result(s, False, False, False), None, 0.0) for s in lines); found = []; state = {"thinking": len(start), "working": self.procs}

        def think(k, s):
            made = 0; rng = np.random.default_rng([self.seed, self.steps, k]); first = int(rng.integers(len(SLACK)))
            try:
                for placed in self.propose(n, items, s, share[k], rng) if moving and share[k] else ():
                    with self.cv: jobs.append((Result(s, True, True, not made), placed, SLACK[(first + made) % len(SLACK)])); made += 1; self.cv.notify_all()
            except Exception as e: self.p.last_err = f"lookahead moves {e!r}"
            finally:
                with self.cv: jobs.extend((Result(s, True, False, False), None, 0.0) for _ in range(share[k] - made)); state["thinking"] -= 1; self.cv.notify_all()

        def work():
            try:
                while True:
                    with self.cv:
                        while not jobs and state["thinking"] and not self.p.stop_flag and self.left() > 0: self.cv.wait(.1)
                        if not jobs or self.p.stop_flag: return
                        r, placed, slack = jobs.popleft()
                    try: self.branch(n, items, r, placed, slack, secs)
                    except Exception as e: self.p.last_err = f"lookahead {e!r}"
                    with self.cv: found.append(r); self.count["failed"] += r.L == math.inf
            finally:
                with self.cv: state["working"] -= 1; self.cv.notify_all()
        # daemon threads: a slow search for moves is left behind when the time is over or the job is stopped
        for k, s in enumerate(start): threading.Thread(target=think, args=(k, s), daemon=True).start()
        for _ in range(self.procs): threading.Thread(target=work, daemon=True).start()
        with self.cv:
            while state["working"] and time.time() < self.end: self.cv.wait(.1)
            return list(found)

    def branch(self, n, items, r, placed, slack, secs):
        """The engine continues the line, or `placed` (after a move, may overlap), for `secs`; fills in the result."""
        p = self.p; L = r.line.L; warm = self.inside(items, placed or r.line.placed); T = min(secs, self.left() - MARGIN)
        if T < min(MIN_SECS, self.secs) * .5: return
        if placed: warm["strip_width"] = max(warm["strip_width"], L * (1 + slack))
        with p.lock: self.count["plain_runs"] += not placed; self.count["runs"] += 1; p.cols[n].runs += 1; p.cols[n].seconds += T
        t = time.time(); job, res = self.engine(n, items, warm, T, 1, PATIENCE * T if placed else None); rest = T - (time.time() - t)
        if placed and not res and rest > .4 * T and not p.stop_flag:
            with p.lock: self.count["retries"] += 1
            job, res = self.engine(n, items, {**warm, "strip_width": max(warm["strip_width"], L * (1 + WIDE))}, rest, 1)
        if res: L = max(x for q in to_placements(items, res[1]) for x, _ in q["vertices"]); r.placed = res[1]; r.L = L
        elif job and job.err and not job.stopped: p.last_err = job.err

    def engine(self, n, items, warm, T, threads, patience=None):
        """(run, result) of one engine process that the planner can stop. patience: it is ended when it has no layout after so many seconds."""
        p = self.p
        with p.lock:
            if p.stop_flag: return None, None
            p.jobs += 1; key = p.jobs; job = MarkerRun(p.o, items, T, key * 7919 % 100003, threads, .2, warm); p.running[key] = (job, n)
        timers = [threading.Timer(max(.1, min(T + 2, self.end - self.closing - time.time())), job.stop)]
        if patience: timers.append(threading.Timer(patience, lambda: None if job.best else job.stop()))
        for k in timers: k.daemon = True; k.start()
        try: return job, job.run()
        finally:
            for k in timers: k.cancel()
            with p.lock: p.running.pop(key, None)

    def inside(self, items, placed):
        """Warm start whose strip holds every piece: the engine refuses pieces that lie outside."""
        out = []; x0, x1 = math.inf, -math.inf
        for i, deg, tx, ty in placed:
            xs, ys = zip(*rot(items[int(i)].piece["vertices"], int(round(deg)) % 360)); lo, hi = -min(ys), self.W - max(ys)
            ty = min(max(ty, lo), hi) if lo <= hi else (lo + hi) / 2; x0 = min(x0, min(xs) + tx); x1 = max(x1, max(xs) + tx); out.append((int(i), float(deg), float(tx), float(ty)))
        return {"strip_width": x1 - x0 + .05, "items": [(i, d, x - x0 + .01, y) for i, d, x, y in out]}

    # ---- actions
    def propose(self, n, items, s, width, rng):
        """Up to `width` layouts in which one or two of the pieces that hold the length lie somewhere else."""
        if s.hold is None: s.hold = np.nan_to_num(np.maximum(np.asarray(critical.weights(items, s.placed, self.W), float), 0.0), posinf=0.0)
        with self.lock: old = self.pieces.setdefault(n, deque(maxlen=4 * self.width * self.beam)); tried = self.places.setdefault(n, deque(maxlen=400))
        made = 0; at = s.at
        for _ in range(3 * width):
            if made == width or self.p.stop_flag or self.left() <= 0: return
            placed = None; used = []
            for _ in range(2 if len(at) > 1 and rng.random() < PAIR else 1):
                with self.lock: w = s.hold * np.array([0.0 if k in used else AGAIN ** sum(self.near(q, o) for o in old) for k, q in enumerate(at)])
                if not w.sum() > 0: break
                k = int(rng.choice(len(w), p=w / w.sum())); used.append(k)
                with self.lock: old.append(at[k])
                now = self.action(items, placed or s.placed, k, tried, rng)
                if now is None: break
                placed = now
            if placed: made += 1; yield placed

    def action(self, items, placed, k, tried, rng):
        """A move of piece k that has not been tried lately, else the one tried longest ago; None when there is none at all. The proposals come with the least overlap first, but only the
        steps that follow tell what a move is worth: the first is the most likely one, not the only one."""
        offers = critical.moves(items, placed, self.W, 4, k, rng, self.p.mode == "free")
        if not offers: return None
        p = .6 ** np.arange(len(offers)); known = []
        for j in rng.choice(len(offers), len(offers), replace=False, p=p / p.sum()):
            kind, new = offers[j]
            if not self.legal(items, placed, new): continue
            place = (*self.where(items, [new[k]], False)[0][:3], kind, int(round(new[k][1])) % 360)
            with self.lock:
                last = max((i for i, o in enumerate(tried) if self.near(place, o) and place[3:] == o[3:]), default=-1)
                if last < 0: tried.append(place); return list(new)
            known.append((last, place, new))
        if not known: return None
        _, place, new = min(known, key=lambda q: q[0])
        with self.lock: tried.append(place)
        return list(new)

    def legal(self, items, old, new):
        """Same pieces in the same order, only directions the mode allows, and something has changed."""
        return len(new) == len(old) and all(int(a[0]) == int(b[0]) and any(abs((b[1] - d) % 360) < .5 for d in items[int(b[0])].angles) and all(map(math.isfinite, b[2:]))
                                            for a, b in zip(old, new)) and any(tuple(a) != tuple(b) for a, b in zip(old, new))
