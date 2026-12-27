"""Skeleton flow for short budgets (issue #134; CFG skeleton = 1, 0 = off).

A search that nests every mix from nothing finds a good arrangement of the large pieces only by luck, and throws it away with the job. Here it is
looked for once and then used for every mix:
  1. race:   all threads nest a block of a few sets with different seeds; the runs that lag are stopped early and their threads go on from the leaders.
             The best few layouts that really differ are the skeletons;
  2. spread: an integer programme over all mixes that a skeleton (or several in a row) can become says which few markers fit together. Those are
             made by exchanging sizes in place (swap.py). Repeated with the measured lengths, so that a poor complement is replaced on purpose;
  3. focus:  only the markers of the plan are compressed, all threads on them, the plan is chosen again after every round.
All times are fractions of the budget. Markers enter only through Planner.accept(), and one set of every size alone is nested first, so that every
order stays reachable exactly. When a step fails, Planner.run() carries on with the usual search and keeps the markers found here."""

from __future__ import annotations
import itertools, math, os, random, threading, time
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from . import pairs, swap
from .core import MarkerRun, area, to_placements

DEFAULTS = {
    "skeleton": 0,
    "sk_min": 25.0,  # budgets of the search (s) for which the flow is used
    "sk_max": 150.0,
    "sk_pieces": 60,  # a block has about this many pieces ...
    "sk_sets": 3,  # ... and at most this many sets
    "sk_mixes": 4,  # different mixes in the race
    "sk_race": 0.25,  # end of the race (fraction of the budget)
    # steps of the spread: [end (fraction of the budget), most skeletons in a row, engine threads per job, rounds]. Exchanges pay in 5 s on one
    # thread, joins need several threads (+0.9 points in 10 s with 4, +0.45 with 1); what is left after the last step is the focus
    "sk_steps": [[0.48, 1, 1, 2], [0.8, 2, 4, 1]],
    "sk_cut": 0.4,  # sk_drop > 0: at this part of its time the race is judged and this share of the runs of every mix is stopped (gain measured: < 0.05)
    "sk_drop": 0.0,
    "sk_pairs": 0.5,  # orders with interlocking pairs (pairs.py): this share of the runs starts again with pairs when their table is ready
    "sk_keep": 6,  # skeletons kept
    "sk_most": 160,  # most pieces in one marker
    "sk_loss": [0.008, 0.002],  # density expected to be lost by an exchange: per job, per exchanged set
    "sk_gain": 0.008,  # density expected to be won at every seam between two blocks
    "sk_pen": 0.001,  # a further marker in the plan must save this share of the cloth: few markers get more time each
    "sk_focus": 3,  # rounds of the focus
    "sk_width": 4,  # engine threads per job of the focus
    "sk_explore": 0.2,  # share of a focus job that searches before it compresses
    "sk_near": 0.0,  # first round of the focus: groups on one marker start from its different layouts, if they are at most this much less dense
    "sk_weak": 0.5,  # how much more time a marker gets per percent of density below the best one
}
PRIOR = (0.85, 0.055)  # density of a marker of k sets before anything is measured: a * (1 - b / k); only the slope matters for the choice
MARGIN = 0.4  # an engine run lasts up to 0.33 s longer than asked


def edge_profile(polys, W, side, step=4.0):
    """The same numbers as planner.edge_profile for all edges at once: a block of 60 pieces takes milliseconds instead of a second, and the
    threads of the planner share one interpreter."""
    m = int(math.ceil(W / step)) + 1
    out = np.full(m, -np.inf)
    a = np.concatenate([np.asarray(v, float) for v in polys])
    b = np.concatenate([np.roll(np.asarray(v, float), -1, axis=0) for v in polys])
    down = a[:, 1] > b[:, 1]
    a[down], b[down] = b[down], a[down]
    i0 = np.maximum(0, (a[:, 1] // step).astype(int))
    i1 = np.minimum(m - 1, (b[:, 1] // step).astype(int))
    k = np.maximum(0, i1 - i0 + 1)
    e = np.repeat(np.arange(len(a)), k)
    i = i0[e] + np.arange(len(e)) - np.repeat(np.cumsum(k) - k, k)
    (x1, y1), (x2, y2) = a[e].T, b[e].T
    flat = y2 - y1 < 1e-9
    dy = np.where(flat, 1.0, y2 - y1)
    u = np.where(flat, 0.0, np.clip((i * step - y1) / dy, 0, 1))
    v = np.where(flat, 1.0, np.clip(((i + 1) * step - y1) / dy, 0, 1))
    np.maximum.at(out, i, np.maximum(side * (x1 + (x2 - x1) * u), side * (x1 + (x2 - x1) * v)))
    return out


def possible(p, C, budget):
    """The sizes must be exchangeable: same pieces in every size, no fixed turn per set or per piece."""
    return (
        bool(C["skeleton"])
        and C["sk_min"] <= budget <= C["sk_max"]
        and p.mode != "per_set"
        and not p.prot
        and p.km > 1
        and p.procs > 1
        and swap.same_kit(p.o)
    )


def run(p, C) -> bool:
    """Uses the whole budget of planner p. False: no complete plan came out of it, the caller has to go on searching."""
    s = Skeleton(p, C)
    try:
        s.race()
        s.spread()
        if not s.reachable():
            return False
        s.focus()
    except Exception as e:
        p.last_err = f"skeleton {e!r}"
        return False
    return s.reachable()


class Frame:
    """A layout that serves as a start: mix, length, placed list, density."""

    def __init__(self, p, n, L, placed):
        self.n, self.L, self.placed, self.u, self.flips = n, L, placed, p.util(n, L), ()

    def at(self, p):
        pl = to_placements(p.items(self.n, ()), self.placed)
        box = [(min(c), max(c)) for q in pl for c in zip(*q["vertices"])]
        return [
            (int(t[0]), sum(box[2 * i]) / 2, sum(box[2 * i + 1]) / 2, area(q["vertices"]))
            for i, (t, q) in enumerate(zip(self.placed, pl))
        ]


class Skeleton:
    def __init__(self, p, C):
        self.p, self.C = p, C
        self.rng = random.Random(p.r.randrange(10**6))
        self.salt = self.rng.randrange(100003)
        self.frames: list[Frame] = []
        self.made: dict = {}  # mix -> layouts found by the race and the spread
        self.lock = threading.Lock()
        self.debug = bool(os.environ.get("SKELETON_DEBUG"))

    def note(self, *a):
        if self.debug:
            print(f"[{self.p.elapsed():5.1f}]", *a, flush=True)

    def at(self, share):
        """Moment (time.time()) at which this fraction of the budget is used."""
        return self.p.t0 + share * self.p.budget

    # ---- running jobs
    def job(self, kind, n, make, end, workers=1):
        """One engine job until `end`; make(seconds, seed) -> run. Returns the engine's result (also of a run stopped early) or None."""
        p = self.p
        T = end - time.time() - MARGIN
        if T < 0.5 or p.stop_flag:
            return None
        with p.lock:
            p.jobs += 1
            jid = p.jobs
        run = make(T, (jid * 7919 + self.salt) % 100003)
        with p.lock:
            if p.stop_flag:
                return None
            p.running[jid] = (run, n)
            name = "sk_" + kind
            p.stats[name] = p.stats.get(name, 0) + 1
            before = p.cols[n].L if n in p.cols and p.cols[n].placed else None
            dec = p.dec_open({"race": "fresh", "pair": "fresh", "single": "fresh", "swap": "merge"}.get(kind, "end"), n, T, before)
        kill = threading.Timer(max(0.1, end - time.time()), run.stop)
        kill.daemon = True
        kill.start()
        res, ok = None, False
        try:
            live = p.on_layout and isinstance(run, MarkerRun)
            res = run.run(p.follower(jid, n, ())) if live else run.run()
            ok = bool(res) and p.accept(n, (), res[1])
        except Exception as e:
            p.last_err = f"skeleton job {e!r}"
        finally:
            kill.cancel()
        with p.lock:
            p.running.pop(jid, None)
            c = p.cols.get(n)
            if c:
                c.runs += 1
                c.seconds += T * workers
            p.dec_close(dec, n, res, ok)
        if not res and run.err and not run.stopped:
            p.last_err = run.err
            p.diagnose(n)
        if ok:
            p.improved({"race": "fresh", "pair": "fresh", "single": "fresh", "swap": "merge"}.get(kind, "end"), n)
        return res

    def crew(self, threads, work):
        """work(i) in `threads` threads; returns when all are finished."""

        def safe(i):
            try:
                work(i)
            except Exception as e:
                self.p.last_err = f"skeleton {e!r}"

        ts = [threading.Thread(target=safe, args=(i,), daemon=True) for i in range(threads)]
        for t in ts:
            t.start()
        return ts

    def marker(self, n, warm=None, workers=1, explore=0.5):
        return lambda T, seed: MarkerRun(self.p.o, self.p.items(n, ()), T, seed, workers, explore, warm)

    # ---- 1. race
    def block_mixes(self):
        from .planner import compositions

        p, C = self.p, self.C
        Lm = p.lim["max_length"] or math.inf
        k = max(1, min(C["sk_sets"], p.km, round(C["sk_pieces"] / float(p.pc.mean()))))
        L = {}
        for j in range(1, k + 1):
            if self.few(j):
                for n in compositions(j, p.q):
                    x = float(p.A @ n) / (p.o.W * PRIOR[0] * (1 - PRIOR[1] / j))
                    if x <= Lm:
                        L[n] = x
        if not L:
            return {}
        out: dict = {}
        while len(out) < C["sk_mixes"]:  # the markers of the best plan, then of another plan, and so on: the measured lengths decide later
            y = self.choice({n: x * (1.02 if n in out else 1.0) for n, x in L.items()})
            new = sorted((n for n in y if n not in out), key=lambda n: -float(p.A @ n) * y[n])
            if not new:
                break
            out.update({n: y[n] for n in new[: C["sk_mixes"] - len(out)]})
        return out

    def few(self, k):
        """Few enough mixes of k sets to look at all of them."""
        return math.comb(k + len(self.p.S) - 1, k) <= 3000

    def race(self):
        p, C = self.p, self.C
        mixes = self.block_mixes()
        end = self.at(C["sk_race"])
        if not mixes:
            raise RuntimeError("no block fits the table")
        singles = [e for e in p.singles if e in p.cand_set]
        short = min(end, time.time() + max(1.5, 0.15 * (end - time.time())) + MARGIN)
        seats = self.deal(mixes, p.procs)
        self.note("blocks", mixes)
        live: list = []  # [run, mix] of the fresh runs
        found: list = []
        turn = itertools.count()
        judged = threading.Event()
        paired: set = set()  # runs that were stopped for the pairs
        p.start_pairs()

        def fresh(n):
            def make(T, seed):
                run = MarkerRun(p.o, p.items(n, ()), T, seed, 1, 0.5)
                with self.lock:
                    live.append((run, n))
                return run

            return make

        def keep(n, res):
            if res:
                with self.lock:
                    found.append(Frame(p, n, res[0], res[1]))
                    self.made.setdefault(n, []).append(found[-1])
                with p.lock:
                    p.stats["sk_block_u"] = round(max(f.u for f in found), 4)

        def work(i):
            while True:  # one set of every size first: from then on every order can be cut exactly
                with self.lock:
                    e = singles.pop(0) if singles else None
                if e is None:
                    break
                self.job("single", e, self.marker(e), short if len(p.singles) <= p.procs else min(end, time.time() + 2))
            if not judged.is_set():
                n = seats[next(turn) % len(seats)]
                mine = []
                keep(n, self.job("race", n, lambda T, seed: mine.append(r := fresh(n)(T, seed)) or r, end))
                if mine and mine[0] in paired:
                    from .planner import CFG

                    pair = lambda T, seed: pairs.PairRun(
                        p, n, (), T, seed, p.ptab, CFG["pair_frac"], CFG["pair_gmin"], CFG["pair_split"]
                    )
                    keep(n, self.job("pair", n, pair, end))
                    return
            judged.wait(max(0.0, end - time.time()))
            while end - time.time() > 1.5 and not p.stop_flag:  # stopped as a laggard: go on from one of the leaders
                with self.lock:
                    best = [(p.util(n, r.best[0]), r.best, n) for r, n in live if r.best and not r.stopped]
                best = sorted(best, key=lambda b: -b[0])[: max(1, C["sk_keep"])]
                if not best:
                    return
                _, (L, placed), n = best[i % len(best)]
                keep(n, self.job("again", n, self.marker(n, {"strip_width": L + 0.05, "items": placed}, 1, 0.3), end))

        ts = self.crew(p.procs, work)
        cut = time.time() + C["sk_cut"] * (end - time.time())

        def last(share):
            """The runs that lag: this share of the runs of every mix, so that every mix keeps its best ones."""
            with self.lock:
                rank = sorted(live, key=lambda t: p.util(t[1], t[0].best[0]) if t[0].best else 0.0)
            out = []
            for n in mixes:
                mine = [run for run, m in rank if m == n and not run.stopped]
                out += mine[: int(share * len(mine))]
            return out

        tried = not C["sk_pairs"]
        while any(t.is_alive() for t in ts) and not p.stop_flag:
            time.sleep(0.05)
            now = time.time()
            if not tried and p.ptab is not None and len(live) >= p.procs:  # the pair table is ready (empty for most orders)
                tried = True
                if p.ptab and end - now > 3:
                    for run in last(C["sk_pairs"]):
                        paired.add(run)
                        run.stop()
            if not judged.is_set() and now > cut:
                for run in last(C["sk_drop"]):
                    run.stop()
                judged.set()
        judged.set()
        for t in ts:
            t.join()
        self.choose_frames(found)

    def choose_frames(self, found):
        """The best few that really differ: at least half of the piece area lies somewhere else, or another mix."""
        from .planner import SAME_PLACE, Layout

        p = self.p
        kept: list = []
        for f in sorted((f for f in found if p.pc @ f.n <= 1.3 * self.C["sk_pieces"]), key=lambda f: -f.u):
            lay = Layout(f.n, f.L, at=tuple(f.at(p)))
            if all(g.n != f.n or lay.differs(k, SAME_PLACE * p.o.W) for g, k in kept):
                kept.append((f, lay))
            if len(kept) >= self.C["sk_keep"]:
                break
        self.frames = [f for f, _ in kept]
        p.stats["sk_frames"] = len(kept)
        self.note("found", sorted((round(f.u, 4) for f in found), reverse=True)[:8])
        self.note("frames", [(f.n, round(f.u, 4)) for f in self.frames])

    # ---- 2. spread
    def sources(self, most):
        """Every row of 1 .. `most` skeletons: (frames, mix, density expected after a short compression)."""
        p, C = self.p, self.C
        out = []
        for j in range(1, most + 1):
            for fs in itertools.combinations_with_replacement(self.frames, j):
                n = tuple(sum(v) for v in zip(*(f.n for f in fs)))
                if sum(n) > p.km or (j > 1 and p.pc @ n > C["sk_most"]):
                    continue
                u = float(p.A @ n) / (sum(f.L for f in fs) * p.o.W)
                out.append((fs, n, u + C["sk_gain"] * (j - 1)))
        return out

    def targets(self, src):
        """{mix: (layers, sources of the same mix, sources of other mixes; best first)} of the plan with the least expected cloth. Mixes that exist count with their measured length."""
        from .planner import compositions

        p, C = self.p, self.C
        Lm = p.lim["max_length"] or math.inf
        with p.lock:
            have = {n: c.L for n, c in p.usable().items()}
        L, by = dict(have), {}
        for k in {sum(n) for _, n, _ in src}:
            if not self.few(k):
                continue
            ms = np.array(list(compositions(k, p.q)))
            if not len(ms):
                continue
            same = [s for s in src if sum(s[1]) == k]
            u = []
            for _, n, d in same:
                h = np.abs(ms - np.array(n)).sum(1) / 2
                u.append(d - C["sk_loss"][0] * (h > 0) - C["sk_loss"][1] * h)
            u = np.array(u)
            for i, m in enumerate(map(lambda r: tuple(int(v) for v in r), ms)):
                order = np.argsort(-u[:, i])
                Lp = float(p.A @ m) / (float(u[order[0], i]) * p.o.W)
                own = [same[j] for j in order if same[j][1] == m][:4]
                by[m] = own, [same[j] for j in order if same[j][1] != m][:4]
                if m not in have and Lp <= Lm:
                    L[m] = Lp
        y = self.choice(L)
        return {m: (v, *by.get(m, ([], []))) for m, v in y.items()}

    def choice(self, L):
        """{mix: layers} with the least cloth, where a further marker must save sk_pen of it."""
        p = self.p
        ns = list(L)
        m = len(ns)
        c = np.array([L[n] for n in ns])
        N = np.array(ns, float).T
        ub = np.array([min(q // v for v, q in zip(n, p.q) if v) for n in ns])
        pen = self.C["sk_pen"] * p.total_area / p.o.W
        r = milp(
            np.concatenate([c, np.full(m, pen)]),
            constraints=[
                LinearConstraint(np.hstack([N, np.zeros((len(p.S), m))]), p.q, p.q),
                LinearConstraint(np.hstack([np.eye(m), -np.diag(ub)]), -np.inf, 0),
            ],
            integrality=np.ones(2 * m),
            bounds=Bounds(0, np.concatenate([ub, np.ones(m)])),
            options={"time_limit": min(1.0, 0.02 * p.budget), "mip_rel_gap": 3e-4},
        )
        if r.x is not None:
            return {ns[i]: int(round(v)) for i, v in enumerate(r.x[:m]) if v > 0.5}
        return {ns[i]: max(1, int(v)) for i, v in p.ip(ns, list(c))[1].items()}

    def deal(self, y, seats):
        """[mix] of length `seats`: the threads (or groups of threads) divided over the markers of the plan y by cloth and weakness."""
        p = self.p
        with p.lock:
            u = {n: p.util(n, p.cols[n].L) if n in p.cols and p.cols[n].placed else 0.0 for n in y}
        top = max(u.values())
        w = {
            n: (float(p.A @ n) * v) ** 0.7 * (1 + self.C["sk_weak"] * 100 * (top - u[n]) if u[n] else 1.0)
            for n, v in y.items()
        }
        got = dict.fromkeys(y, 0)
        out = []
        for _ in range(seats):
            n = max(w, key=lambda n: w[n] / (got[n] + 1))
            got[n] += 1
            out.append(n)
        return out

    def start(self, fs):
        """The skeletons fs in a row: (mix, flips, length, placed)."""
        p = self.p
        a = fs[0]
        for b in fs[1:]:
            _, warm = p.concat(a, b, edge_profile)
            a = Frame(p, tuple(x + y for x, y in zip(a.n, b.n)), warm["strip_width"] - 0.06, warm["items"])
        return a.n, (), a.L, a.placed

    def spread(self):
        for until, most, workers, rounds in self.C["sk_steps"]:
            self.step(self.at(until), max(1, int(most)), max(1, min(int(workers), self.p.procs)), max(1, int(rounds)))

    def step(self, until, most, width, rounds):
        p = self.p
        t0 = time.time()
        for r in range(rounds):
            end = t0 + (until - t0) * (r + 1) / rounds
            if p.stop_flag or end - time.time() < 1.5 or not self.frames:
                return
            src = self.sources(most)
            y = self.targets(src)
            self.note("targets", {m: t[0] for m, t in y.items()})
            seats = self.deal({m: t[0] for m, t in y.items()}, p.procs // width)
            lost = [e for e in p.singles if e in p.cand_set and not (e in p.cols and p.cols[e].placed)]
            nth = [seats[:i].count(m) for i, m in enumerate(seats)]

            starts, source = {}, []
            for i, m in enumerate(seats):  # one after the other: this is Python work, threads would only wait for each other
                own, other = y[m][1:]
                k = nth[i]  # each layout of this very mix once, the other seats exchange sizes: that gives a new layout every time
                rows = own if k < len(own) or not other else other
                source.append(rows[(k - len(own) if rows is other else k) % len(rows)][0] if rows else None)
                if rows:
                    fs = source[-1]
                    if fs not in starts:
                        starts[fs] = self.start(fs)
            self.note(len(starts), "starts")

            def work(i):
                if i < len(lost):  # a size without a marker of its own comes first
                    self.job("single", lost[i], self.marker(lost[i]), end)
                    return
                m, k = seats[i], nth[i]
                with p.lock:
                    c = p.usable().get(m)
                    warm = {"strip_width": c.L + 0.05, "items": p.shifted(c)} if c else None
                if source[i] is None and not c:
                    return
                if c and (k == 0 or source[i] is None):  # exists already: one seat compresses it, the others try other skeletons
                    res = self.job("cont", m, self.marker(m, warm, width, 0.3), end, width)
                    if res:
                        with self.lock:
                            self.made.setdefault(m, []).append(Frame(p, m, *res))
                    return
                n, fl, L, placed = starts[source[i]]
                if n == m:
                    x = {"strip_width": L + 0.06, "items": placed}
                    make = self.marker(m, x, width, 0.4)
                else:
                    make = lambda T, seed: swap.SwapRun(p, (n, fl, L, placed), m, T, seed, width)
                res = self.job("swap", m, make, end, width)
                if res:
                    with self.lock:
                        self.made.setdefault(m, []).append(Frame(p, m, *res))
                self.note("swap", n, "->", m, round(p.util(n, L), 4), "->", round(p.util(m, res[0]), 4) if res else None)

            for t in self.crew(len(seats), work):
                t.join()
            self.choose_frames([f for fs in self.made.values() for f in fs])

    # ---- 3. focus
    def reachable(self):
        p = self.p
        us = p.usable()
        return bool(us) and (p.single_plan(us) is not None or p.ilp(us, limit=2.0, retry=False) is not None)

    def focus(self):
        p, C = self.p, self.C
        p.ending = True
        width = max(1, min(C["sk_width"], p.procs))
        rounds = max(1, C["sk_focus"])
        t0 = time.time()
        last = self.at(1.0)
        for r in range(rounds):
            end = t0 + (last - t0) * (r + 1) / rounds
            if p.stop_flag or end - time.time() < 1.5:
                continue
            with p.lock:
                L = {n: c.L for n, c in p.usable().items()}
            y = self.choice(L)
            self.note("plan", {n: (v, round(p.util(n, L[n]), 4)) for n, v in y.items()})
            seats = self.deal(y, max(1, p.procs // width))
            nth = [seats[:i].count(n) for i, n in enumerate(seats)]

            def work(i):
                n = seats[i]
                with p.lock:
                    c = p.cols[n]
                    warm = {"strip_width": c.L + 0.05, "items": p.shifted(c)}
                others = [f for f in self.made.get(n, []) if L[n] < f.L - 0.5 and f.L * (1 - C["sk_near"]) < L[n]]
                if r == 0 and 0 < nth[i] <= len(others):
                    f = sorted(others, key=lambda f: f.L)[nth[i] - 1]
                    warm = {"strip_width": f.L + 0.05, "items": f.placed}
                self.job("focus", n, self.marker(n, warm, width, C["sk_explore"]), end, width)

            for t in self.crew(len(seats), work):
                t.join()
