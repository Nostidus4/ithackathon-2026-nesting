"""CFG["rollout"]: the next engine job chosen by what follows it (issue F45).

Planner.choose() is myopic: it takes the job with the best expected plan right after it. Here choose() is the base policy of a rollout
(Bertsekas): a few different jobs that it could take are each followed by simulated futures of the rest of the search, in which choose() decides
everything else, and the job with the least fabric at the end is taken.

The simulator has no geometry. The length of a fresh marker is drawn from the utilisation model, the gain of a merge or cont job from what such
jobs gained in this run (a prior at first); the clock is virtual, with one lane per thread. Future number k uses the same true model, the same gains
and the same luck per job for every candidate (common random numbers), so differences between candidates are far less noisy than the values.

The futures run in helper processes (Crew): in threads they would share one interpreter lock with all lanes. A lane gives its snapshot to a free
helper and waits; its core has nothing else to do meanwhile. Without a free helper the lane takes choose()'s job at once, it never queues.

A worker calls decide() without the lock and commit() with it. Not simulated: the endgame, and that some pairs merge better than others.
"""
from __future__ import annotations
import copy, heapq, math, os, pickle, queue, random, subprocess, sys, threading, time, types, weakref
from dataclasses import dataclass
import numpy as np
from scipy.special import stdtrit
from .core import ROOT
from .planner import CFG, GAIN_WEIGHT, Column, Gain, Model, Planner

SURE = .95                # a job replaces choose()'s own only when it is better with this one-sided confidence (paired t test over the futures)
WORLDS = 8                # futures per candidate that must fit into the time; the horizon is cut when full futures are too slow
FORGET = 30.0             # seconds after which a reservation whose worker never came back is void
JOB_SHARE, SHORTEST = .1, .15      # a decision may last this share of a usual job (a short search has short jobs), but at least so many seconds
LATE = .3                 # seconds a lane waits for an answer beyond the time given to the helper
KINDS = {"fresh": 0, "merge": 1, "cont": 2}
SHARED = ("S", "q", "A", "pc", "lim", "mode", "prot", "budget", "procs", "km", "kf", "cand", "cand_set", "singles")


@dataclass
class Choice:
    kind: str
    n: tuple
    ab: tuple = None      # the two mixes of a merge
    T: float = 0.0
    base: float = None    # length that a merge or cont job has to beat
    token: int = 0

    @property
    def key(self): return self.kind, self.n, self.ab


@dataclass
class Job:
    """A job of the simulator."""
    kind: str
    n: tuple
    T: float
    base: float = None
    w: float = 1.0        # share of the usual gain: nearly exhausted marker, short job
    less: float = 0.0     # taken off the usual gain: this pair was tried before
    seen: float = math.inf        # length its engine has already reached
    expect: tuple = None  # as Planner.expect


class Desk:
    """What the workers of one planner tell each other (guarded by planner.lock)."""
    def __init__(self):
        self.crew = None; self.seq = 0; self.held = {}; self.recent = []; self.info = {}       # held: token -> (choice, time, thread); info: job number -> (choice or None, start)

    def active(self, now):
        self.held = {t: h for t, h in self.held.items() if now - h[1] < FORGET}; return [h[0] for h in self.held.values()]

    def reserve(self, c, now):
        self.seq += 1; c.token = self.seq; self.held[c.token] = (c, now, threading.get_ident()); self.recent = self.recent[-63:] + [(c.token, c.key)]

    def release_mine(self):
        me = threading.get_ident(); self.held = {t: h for t, h in self.held.items() if h[2] != me}


def desk(planner):                                           # the lock is held
    d = planner.__dict__.get("roll_desk")
    if d is None: d = planner.roll_desk = Desk()
    return d


def least(ns, L, q, singles):
    """min L y, sum(n y) = q, y >= 0 by the simplex method, from the basis of single-set markers. A handful of rows: some 30 times faster than a
    call of HiGHS, and a future needs hundreds. None when that basis is missing or it does not end: the caller asks HiGHS."""
    at = {n: i for i, n in enumerate(ns)}
    if any(e not in at for e in singles): return None
    N = np.array(ns, float); L = np.asarray(L, float); B = [at[e] for e in singles]; eps = 1e-9 * float(np.abs(L).max())
    for _ in range(200):
        inv = np.linalg.inv(N[B].T); x = inv @ q; r = L - N @ (L[B] @ inv); j = int(np.argmin(r))
        if r[j] >= -eps: return float(L[B] @ x), {i: float(v) for i, v in zip(B, x) if v > 1e-6}
        d = inv @ N[j]; ratio = np.where(d > 1e-10, np.maximum(x, 0) / np.where(d > 1e-10, d, 1.0), np.inf); k = int(np.argmin(ratio))
        if not math.isfinite(ratio[k]): return None
        B[k] = j
    return None


class SimModel(Model):
    """Model with the features of the candidate mixes computed once."""
    def __init__(self, m, cand):
        self.P, self.b, self.noise, self.cand = m.P.copy(), m.b.copy(), m.noise, cand; self.X = np.array([self.x(n, .3) for n in cand])

    def twin(self): m = copy.copy(self); m.P = self.P.copy(); m.b = self.b.copy(); return m

    def sample(self, ns, spp, rng, noise):
        if ns is not self.cand: return super().sample(ns, spp, rng, noise)
        C = np.linalg.inv(self.P); th = rng.multivariate_normal(C @ self.b, C)
        return self.X[:, :-1] @ th[:-1] + th[-1] * math.log(max(spp, .01) / .3) + rng.normal(0, noise, len(ns))


class Asked(Exception): """choose() of a probing Sim has come to its LP."""


class Sim(Planner):
    """The state of a planner without geometry and with a virtual clock. choose(), job_time(), fit_time() and the learning rules are the planner's own."""
    def __init__(self, p):                                   # p: a planner (its lock is held) or another Sim
        for k in SHARED: setattr(self, k, getattr(p, k))
        own = isinstance(p, Sim); self.o = p.o if own else types.SimpleNamespace(W=p.o.W); self.vt = p.elapsed(); self.lock = p.lock if own else threading.RLock()
        self.cols = {n: Column(n, c.L, (), bool(c.placed), c.runs, c.seconds) for n, c in p.cols.items()}
        self.model = p.model.twin() if own else SimModel(p.model, p.cand)
        self.merged = dict(p.merged); self.forced = dict(p.forced); self.gains = {k: list(v) for k, v in p.gains.items()}
        self.belief = {k: copy.copy(g) for k, g in p.belief.items()}; self.law = {}; self.gapw = p.gapw if own else dict(p.gapw)
        self.running = dict(p.running) if own else {}; self.jobs = 0; self.stats = {}; self.expect = None; self.stop_flag = False; self.last_err = ""
        self.exact = self.asked = self.probe = False; self.ab = None; self.limit = .4

    def seed(self, s): self.rng = np.random.default_rng(s); self.r = random.Random(hash(tuple(s))); return self

    def __getstate__(self): return {k: v for k, v in self.__dict__.items() if k != "lock"}       # for the way to a helper
    def __setstate__(self, d): self.__dict__.update(d); self.lock = threading.RLock()

    def elapsed(self): return self.vt
    def items(self, n, flips): return None
    def rand_flips(self, n): return ()
    def shifted(self, c, dx=.01): return []
    def concat(self, a, b): self.ab = (a.n, b.n); return (), {}
    def gap_w(self, c): hit = self.gapw.get(c.n); return hit[1] if hit and hit[0] == c.L else math.nan      # known values only: a map needs geometry

    def lp(self, ns, L):
        if self.probe: raise Asked
        self.asked = True
        return (None if self.exact or not len(ns) else least(ns, L, self.q, self.singles)) or super().lp(ns, L)

    def ip(self, ns, L, limit=.4, gap=5e-4):
        if self.probe: raise Asked
        self.asked = True
        return super().ip(ns, L, min(limit, self.limit), gap) if self.exact else self.lp(ns, L)      # an integer programme per simulated decision is too slow

    def pick(self):
        """The planner's own choice as a Choice; None when a rule outside the plan applied (a mix or a size that must be tried first)."""
        self.ab = None; self.asked = False; kd, n, _, _, T = self.choose()
        return Choice(kd, n, self.ab, T, self.expect[0] if self.expect else None) if self.asked else None

    def settled(self):
        """True when a fixed rule of choose() decides (a mix or a size that must be tried first), so there is nothing to compare. Costs no LP."""
        s = Sim(self).seed([0]); s.probe = True
        try: s.choose(); return True
        except Asked: return False

    # ---- running one future
    def enter(self, c):
        """The bookkeeping of choose() for a given choice."""
        self.expect = None; self.ab = c.ab
        if c.kind == "merge": self.merged[c.ab] = self.merged.get(c.ab, 0) + 1; self.expect = (self.cols[c.ab[0]].L + self.cols[c.ab[1]].L, 1.0)
        elif c.kind == "cont": k = self.cols[c.n]; self.expect = (k.L, 60 / (60 + k.seconds))

    def launch(self, q, kind, n, T, ab=None):
        """Start a job as the worker does, after choose() or enter()."""
        full = self.job_time(n); T = self.fit_time(n, T); base, w = self.expect or (None, 1.0)
        self.begin(q, Job(kind, n, T, base, w * min(1.0, T / full), .004 * (self.merged.get(ab, 1) - 1) if ab else 0.0, expect=self.expect))

    def begin(self, q, job):
        self.jobs += 1; self.running[self.jobs] = (None, job.n); heapq.heappush(q, (self.vt + job.T, self.jobs, job))

    def finish(self, job, world, k):
        """k: how many jobs of this kind and mix ended before in this future."""
        n = job.n; spent = max(job.T, .01)
        if job.kind == "fresh":
            u = float(self.model.x(n, spent / float(self.pc @ n)) @ world.theta) + world.fresh(n, k)
            L = min(job.seen, float(self.A @ n) / (self.o.W * min(.97, max(.3, u)))); self.model.add(n, spent / float(self.pc @ n), self.util(n, L))
        else:
            m, sd = world.gain[job.kind]; z = world.luck(job.kind, n, k); L = min(job.seen, job.base * (1 - max(0.0, m - job.less + sd * z) * job.w))
            if job.expect:
                if CFG["learn_gain"] == 2: self.believe(job.kind, 1 - L / job.expect[0], job.expect[1])
                else: self.learn(job.kind, job.expect, L)
        c = self.cols.setdefault(n, Column(n)); c.runs += 1; c.seconds += job.T
        if L < c.L - 1e-6: c.L, c.placed = L, True

    def final(self, whole):
        """Fabric of the plan at the end, with whole layers where they matter."""
        us = self.usable(); L = [c.L for c in us.values()]
        return Planner.ip(self, list(us), L, .05, 1e-5)[0] if whole else self.lp(list(us), L)[0]


class World:
    """One possible truth: utilisation model, mean gains, and the luck of every job. Its random stream is not the one choose() uses in the future:
    with the same stream the Thompson draw of choose() would be the truth itself."""
    def __init__(self, sim, beliefs, seed):
        g = np.random.default_rng([seed, 1]); C = np.linalg.inv(sim.model.P); self.seed = seed; self.sim = sim; self.mix = {}
        self.theta = g.multivariate_normal(C @ sim.model.b, C); self.gain = {k: b.draw(g) for k, b in beliefs.items()}

    def luck(self, kind, n, k): return random.Random(hash((self.seed, KINDS.get(kind, 9), n, k))).gauss(0.0, 1.0)

    def fresh(self, n, k):
        """Deviation of the k-th fresh marker of mix n from the regression. The noise of Model (sd .012) is that of one marker; most of it belongs to the
        mix and comes back in every repeat, so repeating a mix is not a new lottery ticket each time. The part of a single run has half the sd
        (.006, what choose() assumes too), a quarter of the variance; the two parts add up to the noise of Model."""
        run = .5 * self.sim.model.noise
        if n not in self.mix: self.mix[n] = self.effect(n, run, math.sqrt(3) * run)
        return self.mix[n] + run * self.luck("fresh", n, k)

    def effect(self, n, run, sd):
        """Effect of the mix. A mix that was nested before has shown most of it: normal posterior given its marker, less what the best of several runs
        owes to luck (about .55 run sd per doubling). A marker that was compressed further counts the same, which flatters its mix a little."""
        z = self.luck("mix", n, 0); c = self.sim.cols.get(n)
        if not (c and c.placed and c.runs and c.seconds > 0): return sd * z
        seen = self.sim.util(n, c.L) - .55 * run * min(3.0, math.log2(c.runs)) - float(self.sim.model.x(n, c.seconds / c.runs / float(self.sim.pc @ n)) @ self.theta)
        w = sd ** 2 / (sd ** 2 + run ** 2); return w * seen + math.sqrt(w) * run * z


def beliefs(planner):
    """Belief about the gains from the finished jobs, whatever rule choose() uses."""
    if CFG["learn_gain"] == 2: return {k: copy.copy(g) for k, g in planner.belief.items()}
    out = {}
    for k, (total, count) in planner.gains.items():          # only sum and count are kept: the scatter stays the prior one
        m, s = CFG[k + "_gain"]; g = out[k] = Gain(m, s, GAIN_WEIGHT)
        g.m = (g.k * m + total) / (g.k + count); g.k += count; g.a += count / 2; g.b = s * s * (g.a - 1); g.count = count
    return out


class Snapshot:
    """What a decision needs, copied under the lock."""
    def __init__(self, p):
        d = desk(p); now = time.time(); self.sim = Sim(p); self.beliefs = beliefs(p)
        d.info = {j: v for j, v in d.info.items() if j in p.running or j > p.jobs}
        self.jobs = [self.known(p, d, j, run, n, now) for j, (run, n) in p.running.items()]
        for c in d.active(now):                              # chosen by another worker, about to start
            w = 60 / (60 + p.cols[c.n].seconds) if c.kind == "cont" and c.n in p.cols else 1.0
            self.jobs.append(Job(c.kind, c.n, c.T, c.base, w, expect=(c.base, w) if c.base else None))
        self.seq = d.seq; self.limit = .4                     # limit: seconds for the integer programme of the first draw
        # The first draw below continues the planner's own random stream, so it is the job that choose() would take now. The planner jumps to an
        # independent part of the stream: the next worker, or choose() after a decision that came to nothing, must not repeat it.
        self.sim.rng = np.random.default_rng(); self.sim.rng.bit_generator.state = p.rng.bit_generator.state
        self.sim.r = random.Random(); self.sim.r.setstate(p.r.getstate())
        p.rng.bit_generator.state = p.rng.bit_generator.jumped().state; self.seed = p.r.getrandbits(60); p.r.seed(p.r.getrandbits(60))

    @staticmethod
    def known(p, d, jid, run, n, now):
        """A running engine job as a job of the simulator. Jobs started by choose() itself left no note: their data come from the engine job."""
        c, start = d.info.setdefault(jid, (None, now)); spec = getattr(run, "job", None) or {}; warm = spec.get("warm"); k = p.cols.get(n)
        T = float(getattr(run, "T", 0) or spec.get("explore", 0) + spec.get("compress", 0) or (c.T if c else p.job_time(n)))
        trace = getattr(run, "trace", None); start = min(start, now - trace[-1][0]) if trace else start
        if c: kind, base = c.kind, c.base
        elif warm: base = warm["strip_width"] - .05; kind = "cont" if k and k.placed and abs(k.L - base) < .02 else "merge"
        else: kind, base = "fresh", None
        w = 60 / (60 + k.seconds) if kind == "cont" and k else 1.0; best = getattr(run, "best", None)
        return Job(kind, n, max(.05, min(T - (now - start), p.left())), base, w, seen=best[0] if best else math.inf, expect=(base, w) if base else None)


def candidates(snap, k, halt):
    """Up to k different choices of choose(); the first is the one it would take now. Empty when a fixed rule decides."""
    s = Sim(snap.sim); s.rng, s.r = snap.sim.rng, snap.sim.r; s.exact = True; s.limit = snap.limit
    for j in snap.jobs: s.jobs += 1; s.running[s.jobs] = (None, j.n)
    snap.sim.running = dict(s.running); snap.sim.jobs = s.jobs
    first = s.pick()
    if not first: return []
    out = {first.key: first}
    for i in range(4 * k):
        if len(out) >= k or halt(): break
        c = Sim(snap.sim).seed([snap.seed, 2, i]).pick()
        if c: out.setdefault(c.key, c)
    return list(out.values())


def future(snap, c, world, until, whole, halt):
    """Fabric at the end when c is started now and choose() decides the rest in this world. Jobs start until the virtual time `until`, and all that
    started are finished. Returns (fabric, or None when the time ran out, virtual time reached)."""
    s = Sim(snap.sim).seed([world.seed, 3]); s.running = {}; s.jobs = 0; q = []; done = {}
    for j in snap.jobs: s.begin(q, j)
    s.enter(c); s.launch(q, c.kind, c.n, c.T, c.ab)
    def fill():
        while len(q) < s.procs and s.vt < until and s.left() >= 1 and not halt():
            s.ab = None; kd, n, _, _, T = s.choose(); s.launch(q, kd, n, T, s.ab)
    fill()
    while q and not halt():
        s.vt, jid, job = heapq.heappop(q); s.running.pop(jid); key = job.kind, job.n; s.finish(job, world, done.get(key, 0)); done[key] = done.get(key, 0) + 1; fill()
    return (None if halt() else s.final(whole)), s.vt


def compare(snap, cands, worlds, halt, end):
    """Values [candidate][world], None where a future was not finished. Candidates that are clearly worse than the first are dropped on the way."""
    sim = snap.sim; us = sim.usable(); ns, L = list(us), [c.L for c in us.values()]; best = sim.lp(ns, L)[0]
    if not math.isfinite(best): return None                  # the order cannot be cut yet: the rules of choose() come first
    whole = Planner.ip(sim, ns, L, .05, 1e-5)[0] > best * (1 + 2e-4)       # few layers: the plan with whole layers is another one
    # How far can a future go? One pilot tells the virtual seconds per second; every candidate must see its own job end.
    t = time.time(); pilot = t + .15 * (end - t); _, vt = future(snap, cands[0], World(sim, snap.beliefs, snap.seed), math.inf, whole, lambda: halt() or time.time() > pilot)
    speed = (vt - sim.vt) / max(1e-4, time.time() - t); each = (end - time.time()) / (len(cands) * min(worlds, WORLDS))
    until = max(sim.vt + 1.1 * max(c.T for c in cands), sim.vt + .8 * speed * each)
    V = [[] for _ in cands]; alive = list(range(len(cands)))
    for w in range(worlds):
        world = World(sim, snap.beliefs, snap.seed + w)
        for i in alive:
            v = None if halt() else future(snap, cands[i], world, until, whole, halt)[0]
            if v is None: return V
            V[i].append(v)
        if w >= 3: alive = [i for i in alive if i == 0 or not surely(V[i], V[0])]
        if len(alive) < 2: break
    return V


def surely(a, b):
    """True when the values b are lower than a (paired by world) beyond the noise."""
    m = min(len(a), len(b))
    if m < 2: return False
    d = np.array(b[:m]) - np.array(a[:m]); mean = float(d.mean())
    return mean < -1e-6 * abs(a[0]) and mean < -float(stdtrit(m - 1, SURE)) * float(d.std(ddof=1)) / math.sqrt(m)


def rank(V):
    """Candidates in the order of preference: those surely better than the first by mean difference, then the first, then the others."""
    diff = lambda i: float(np.mean(np.array(V[i]) - np.array(V[0][:len(V[i])]))) if V[i] else math.inf
    order = sorted(range(1, len(V)), key=diff); sure = [i for i in order if surely(V[0], V[i])]
    return sure + [0] + [i for i in order if i not in sure]


def think(snap, seconds, stopped=lambda: False):
    """The decision itself, in a helper or in the lane: (candidates, order of preference), or the reason why there is none."""
    t = time.time(); end = t + seconds; halt = lambda: stopped() or time.time() >= end; snap.limit = min(.4, max(.01, .3 * seconds))
    cands = candidates(snap, max(1, int(CFG["roll_cands"])), lambda: halt() or time.time() > t + .3 * seconds)
    if not cands: return "rule"
    if len(cands) == 1: return cands, [0]
    V = compare(snap, cands, max(2, int(CFG["rollout"])), halt, end)                   # one future says nothing about the noise
    if V is None: return "uncut"
    if min(len(V[0]), max(map(len, V[1:]))) < 2: return "late"
    return cands, rank(V)


# ---- helper processes
class Helper:
    """One process that thinks for the lanes, one snapshot at a time. A plain interpreter, not a fork (this process has threads) and not
    multiprocessing's spawn (it would run the caller's main script again). It ends when its input closes, so also when this process dies."""
    def __init__(self, crew):
        self.crew = crew; self.box = None
        env = {**os.environ, **{k: "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}
        self.proc = subprocess.Popen([sys.executable, "-c", f"from {__name__} import serve; serve()"], cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        """Every answer, the first one is "ready", makes the helper free again, also one that nobody waits for any more."""
        try:
            while True:
                answer = pickle.load(self.proc.stdout); box, self.box = self.box, None
                if box: box.put(answer)
                self.crew.ready(self)
        except Exception: pass                               # end of file: it was ended, or it died
        self.end(); self.crew.lost(self); box = self.box
        if box: box.put("lost")
        for f in (self.proc.stdin, self.proc.stdout):
            try: f.close()
            except OSError: pass

    def think(self, snap, seconds, stopped):
        box = self.box = queue.Queue(); end = time.time() + seconds + LATE
        try: pickle.dump((dict(CFG), snap, max(.02, seconds - .02)), self.proc.stdin, 5); self.proc.stdin.flush()
        except (OSError, ValueError): return "lost"
        while not stopped() and time.time() < end:
            try: return box.get(timeout=.03)
            except queue.Empty: pass
        return "stop" if stopped() else "late"

    def end(self):
        self.proc.kill(); self.proc.wait()                   # wait: no zombie


class Local:
    """Without helpers: the lane thinks itself, one lane of this process at a time."""
    lock = threading.Lock()
    def think(self, snap, seconds, stopped):
        try: return think(snap, seconds, stopped)
        finally: self.lock.release()


class Crew:
    """The helpers of one planner. A thread starts them and ends them when the search ends: Stop, time over, endgame, planner gone."""
    def __init__(self, planner):
        self.planner = weakref.ref(planner); self.lock = threading.Lock(); self.team = []; self.free = []; self.closed = False; self.broken = False
        self.size = max(1, planner.procs // 4); threading.Thread(target=self.watch, daemon=True).start()

    def watch(self):
        try:
            for _ in range(self.size):
                h = Helper(self)
                with self.lock: self.team.append(h); late = self.closed or h.proc.poll() is not None
                if late: self.lost(h)
        except Exception: self.broken = not self.team        # no process can be started: Local
        while not self.closed:
            p = self.planner()
            if p is None or p.stop_flag or p.ending or p.left() < 1: break
            del p; time.sleep(.1)
        self.close()

    def ready(self, h):
        with self.lock:
            if not self.closed: self.free.append(h)

    def lost(self, h):
        with self.lock:
            if h in self.team: self.team.remove(h)
            if h in self.free: self.free.remove(h)
            self.broken = not self.team and not self.closed

    def claim(self):
        """Who thinks: a Helper or Local, or the reason why nobody can right now."""
        with self.lock:
            if self.closed: return "stop"
            if self.free: return self.free.pop()
            if not self.broken: return "busy" if any(h.box for h in self.team) else "starting"
        return Local() if Local.lock.acquire(blocking=False) else "busy"

    def close(self):
        with self.lock: self.closed = True; team = list(self.team); self.free.clear()
        for h in team: h.end()


def serve():
    """Main loop of a helper. The solver prints on standard output now and then, so the answers get a copy of it and the original goes nowhere.
    A thread reads: when the planner's process is gone or closes the pipe, the helper ends in the middle of a thought."""
    out = os.fdopen(os.dup(1), "wb"); null = os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1); inbox = queue.Queue()
    def read():
        try:
            while True: inbox.put(pickle.load(sys.stdin.buffer))
        except BaseException: os._exit(0)
    def answer(x): pickle.dump(x, out, 5); out.flush()
    threading.Thread(target=read, daemon=True).start(); answer("ready")
    while True:
        cfg, snap, seconds = inbox.get(); CFG.clear(); CFG.update(cfg)
        try: a = think(snap, seconds)
        except Exception as e: a = RuntimeError(repr(e))     # always possible to pickle
        answer(a)


# ---- interface to Planner.worker
def decide(planner):
    """The next job as a Choice for commit(), or None: decide as usual. Called without the lock; at most about CFG["roll_secs"] seconds.
    planner.stats: roll_decisions, roll_changed (another job than choose()'s own), roll_ms (lane time spent here, all lanes together), roll_none and
    roll_none_<why>: rule (choose() has a fixed rule now), busy (no free helper), starting, late (fewer than two futures in time), taken (another
    lane took these jobs meanwhile), uncut (no plan yet), stop, lost (helper died), lock, error."""
    t = time.time(); why, got = "error", None
    try: got = _decide(planner, t); why = got if isinstance(got, str) else None
    except Exception as e: planner.last_err = f"rollout {e!r}"
    with planner.lock:
        st = planner.stats; st["roll_ms"] = st.get("roll_ms", 0) + int(1000 * (time.time() - t))
        if why:
            for k in ("roll_none", "roll_none_" + why): st[k] = st.get(k, 0) + 1
    return None if why else got


def _decide(planner, t):
    usual = planner.job_time(planner.cand[len(planner.cand) // 2]); stopped = lambda: planner.stop_flag
    end = t + min(CFG["roll_secs"], .05 * max(0.0, planner.left()), max(SHORTEST, JOB_SHARE * usual))
    if stopped(): return "stop"
    if not planner.lock.acquire(timeout=max(0.0, end - t)): return "lock"
    who = None
    try:
        try:
            d = desk(planner); d.release_mine()
            if d.crew is None: d.crew = Crew(planner)
            sim = Sim(planner)
        finally: planner.lock.release()
        if sim.settled(): return "rule"
        who = d.crew.claim()
        if isinstance(who, str): why, who = who, None; return why
        if not planner.lock.acquire(timeout=max(0.0, end - time.time())): return "lock"
        try: snap = Snapshot(planner)
        finally: planner.lock.release()
        me, who = who, None; got = me.think(snap, max(0.0, end - time.time()), stopped)
    finally:
        if isinstance(who, Local): who.lock.release()        # claimed, but not asked
        elif who: d.crew.ready(who)
    if isinstance(got, Exception): raise got
    if isinstance(got, str): return got
    cands, order = got
    if not planner.lock.acquire(timeout=max(.05, end - time.time())): return "lock"
    try:
        if stopped() or planner.left() < 1: return "stop"    # the worker is about to end: nothing to reserve
        taken = {key for s, key in d.recent if s > snap.seq}           # chosen by others while this one was thinking
        i = next((i for i in order if cands[i].key not in taken), None)
        if i is None: return "taken"
        d.reserve(cands[i], time.time()); st = planner.stats
        st["roll_decisions"] = st.get("roll_decisions", 0) + 1; st["roll_changed"] = st.get("roll_changed", 0) + (i > 0); return cands[i]
    finally: planner.lock.release()


def commit(planner, obj):
    """The chosen job as choose() returns it; the lock is held. A choice that is no longer possible is replaced by choose()."""
    d = desk(planner); d.held.pop(obj.token, None); planner.expect = None; us = planner.usable(); n = obj.n; T = planner.job_time(n)
    if obj.kind == "fresh" and n in planner.cand_set: out = "fresh", n, planner.rand_flips(n), None, T
    elif obj.kind == "merge" and all(m in us for m in obj.ab):
        a, b = (us[m] for m in obj.ab); fl, warm = planner.concat(a, b); planner.merged[obj.ab] = planner.merged.get(obj.ab, 0) + 1
        planner.expect = (a.L + b.L, 1.0); out = "merge", n, fl, warm, T
    elif obj.kind == "cont" and n in planner.cols and planner.cols[n].placed:
        c = planner.cols[n]; warm = {"strip_width": c.L + .05, "items": planner.shifted(c)}; planner.expect = (c.L, 60 / (60 + c.seconds)); out = "cont", n, c.flips, warm, T
    else: return planner.choose()
    # the worker gives this job the next number: note what it is for the snapshots of the others
    d.info[planner.jobs + 1] = (Choice(obj.kind, n, obj.ab, T, planner.expect[0] if planner.expect else None), time.time()); return out
