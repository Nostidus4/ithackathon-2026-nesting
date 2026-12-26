"""Cutting-plan optimiser.

Column view: a marker with n_s sets of size s and length L is a column; choosing layers y >= 0 (integers) with
sum(n_s * y) = order_s and minimum sum(L * y) is an integer programme. Good columns are not known in advance, so:
  1. an online Bayesian regression (trained only on markers nested during this run) predicts the utilisation of size
     mixes that have not been nested yet;
  2. Thompson sampling: draw plausible lengths for all candidate mixes, solve the LP on the draw, and nest the mixes the
     LP wants. Exploration vs. exploitation follows from the uncertainty of the model;
  3. good markers are concatenated (matching edge profiles) and compressed together, which gives larger, denser columns;
  4. an integer programme picks the layers so that every size is cut exactly.
"""
from __future__ import annotations
import itertools, json, math, os, random, threading, time
from dataclasses import dataclass
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from .core import Item, MarkerRun, Order, area, build_items, max_overlap, rot, to_placements

PROCS = int(os.environ.get("SOLVER_PROCS", os.cpu_count() or 4))
SAFE_OVERLAP = 0.006      # exam tolerance is 0.01 mm
DEFAULT_LAYERS = 100      # proposed cap on layers per spread; it does not change fabric utilisation
KEEP_LAYOUTS = 4          # different layouts remembered per single-set marker: the best, two for alternative plans, one spare
SAME_PLACE = .02          # a piece that moved less than this share of the cloth width is where it was


GAINS = {"merge": (.007, .006), "cont": (.003, .003)}   # relative gain of a job, mean and spread: constants with learn = 0, else the prior
GAIN_WEIGHT = 3.0         # the prior weighs three jobs: a 300 s run on 8 cores ends about 20 merges, so the run itself decides
# learn = 2: share of the scatter between jobs that enters the draw of each candidate. That scatter is luck of the job, not something known about the
# pair, so it only has to break ties; the best of 105 normal draws lies 2.5 deviations up, which makes the winner's bonus a quarter of the scatter.
GAIN_JITTER = .1


# search schedule (fractions of the budget); values chosen with experiments/bench.py
CFG = {"kf": 3, "km": 12, "fresh_end": .5, "merge_from": .3, "cont_from": .5, "merge_end": .92, "noise": .006, "base": .08, "rep": .004, "small_kits": 16,
       # issue #99, off by default: share of the budget for the endgame and engine threads per marker in it (server/endgame.py); independent
       # searches whose markers are pooled (server/pool.py); learn the gains of merging and continuing during the run
       "endgame": 0.0, "width": 4, "islands": 1, "learn": 0}
CFG.update(json.loads(os.environ.get("PLANNER_CFG", "{}")))


class Infeasible(Exception): pass


@dataclass
class Column:
    n: tuple                 # sets per size
    L: float = math.inf      # exact length (mm)
    flips: tuple = ()
    placed: list = None      # engine frame: [(item, deg, tx, ty)] for build_items(n, flips)
    runs: int = 0
    seconds: float = 0.0


@dataclass
class Layout(Column):
    """A remembered layout of a single-set marker; `at` = [(piece index, centre x, centre y, area)] tells whether two layouts really differ."""
    at: tuple = ()

    def differs(self, other, tol):
        """At least half of the piece area lies somewhere else (same piece or an identical copy; a piece turned on the spot has not moved)."""
        rest = list(other.at); moved = total = 0.0
        for i, x, y, a in self.at:
            total += a; near = [q for q in rest if q[0] == i and abs(q[1] - x) < tol and abs(q[2] - y) < tol]
            if near: rest.remove(min(near, key=lambda q: abs(q[1] - x) + abs(q[2] - y)))
            else: moved += a
        return moved >= .5 * total


class Model:
    """Bayesian linear regression of marker utilisation on size-mix features."""
    def __init__(self, ns):
        d = ns + 3
        self.P = np.diag([1 / .1**2] + [1 / .15**2] + [1 / .03**2] * ns + [1 / .02**2]); self.b = np.zeros(d)
        self.b[0] = .86 / .1**2; self.noise = .012

    @staticmethod
    def x(n, sec_per_piece):
        k = sum(n)
        return np.array([1.0, 1 / k**2] + [v / k - 1 / len(n) for v in n] + [math.log(max(sec_per_piece, .01) / .3)])

    def add(self, n, spp, u):
        x = self.x(n, spp); self.P += np.outer(x, x) / self.noise**2; self.b += x * u / self.noise**2

    def sample(self, ns, spp, rng, noise):
        C = np.linalg.inv(self.P); th = rng.multivariate_normal(C @ self.b, C)
        return np.array([self.x(n, spp) for n in ns]) @ th + rng.normal(0, noise, len(ns))


class Gain:
    """Belief about the relative gain of one kind of job (merge, cont) during this run: normal-inverse-gamma, i.e. unknown mean and unknown
    scatter between jobs. The prior is centred on the constants used before and weighs GAIN_WEIGHT jobs."""
    def __init__(self, m, s, w): self.m, self.k, self.a, self.b, self.count = m, w, 1 + w / 2, s * s * w / 2, 0      # E[variance] = b / (a - 1) = s^2

    def add(self, g, w=1.0):
        """w: weight of the observation; its variance is taken as variance / w."""
        self.b += .5 * self.k * w / (self.k + w) * (g - self.m) ** 2; self.a += .5
        self.m = (self.k * self.m + w * g) / (self.k + w); self.k += w; self.count += 1

    def scatter(self): return math.sqrt(self.b / (self.a - 1))

    def draw(self, rng):
        """One plausible (mean, scatter)."""
        v = self.b / rng.gamma(self.a); return rng.normal(self.m, math.sqrt(v / self.k)), math.sqrt(v)


def edge_profile(polys, W, side, step=4.0):
    """Per horizontal band: rightmost (side=+1) or leftmost (side=-1) x of the layout. Conservative (band-wise extreme)."""
    m = int(math.ceil(W / step)) + 1; out = np.full(m, -np.inf)
    for v in polys:
        for (x1, y1), (x2, y2) in zip(v, v[1:] + v[:1]):
            if y1 > y2: x1, y1, x2, y2 = x2, y2, x1, y1
            i0, i1 = max(0, int(y1 // step)), min(m - 1, int(y2 // step))
            i = np.arange(i0, i1 + 1)
            if y2 - y1 < 1e-9: xs = np.full(len(i), max(side * x1, side * x2))
            else:
                a = x1 + (x2 - x1) * np.clip((i * step - y1) / (y2 - y1), 0, 1); b = x1 + (x2 - x1) * np.clip(((i + 1) * step - y1) / (y2 - y1), 0, 1)
                xs = np.maximum(side * a, side * b)
            out[i0:i1 + 1] = np.maximum(out[i0:i1 + 1], xs)
    return out


class Planner:
    def __init__(self, o: Order, mode="free", limits=None, piece_rot=None, budget=180.0, on_update=None, procs=PROCS, seed=0, k_cap=None):
        self.o, self.mode, self.budget, self.procs = o, mode, budget, procs
        self.lim = {k: (limits or {}).get(k) for k in ("max_layers", "max_sets", "max_length")}
        self.prot = piece_rot or {}
        self.S = o.sizes; self.q = np.array([o.order[s] for s in self.S], float)
        self.A = np.array([o.kit_area[s] for s in self.S]); self.pc = np.array([sum(int(p["quantity"]) for p in o.by_size[s]) for s in self.S])
        self.total_area = float(self.A @ self.q)
        self.rng = np.random.default_rng(seed); self.r = random.Random(seed)
        self.cols: dict[tuple, Column] = {}; self.model = Model(len(self.S))
        self.running: dict[int, tuple] = {}; self.lock = threading.RLock(); self.cv = threading.Condition(self.lock)
        self.stop_flag = False; self.t0 = time.time(); self.on_update = on_update; self.jobs = 0; self.best_u = 0.0
        self.merged: dict[tuple, int] = {}; self.last_err = ""; self.stats = {"fresh": 0, "merge": 0, "cont": 0}
        self.gains = {k: Gain(m, s, GAIN_WEIGHT) for k, (m, s) in GAINS.items()}; self.bet = None      # bet: (base length, gain weight) of the last merge or cont chosen
        # size of the search space: fresh markers up to kf sets, merges up to km sets
        ms = self.lim["max_sets"] or 10**9
        self.kf = min(ms, k_cap or CFG["kf"]); self.km = min(ms, CFG["km"])
        Lm = self.lim["max_length"] or math.inf
        if CFG["small_kits"] and not k_cap:                  # few sizes and few pieces: larger fresh markers are cheap, and three sets would leave almost nothing to choose from
            while self.kf < min(ms, CFG["small_kits"]) and (self.kf + 1) * self.pc.max() <= 66 and math.comb(self.kf + 1 + len(self.S), len(self.S)) - 1 <= 40: self.kf += 1
            self.km = max(self.km, self.kf)
        self.cand = [n for k in range(1, self.kf + 1) for n in itertools.product(range(k + 1), repeat=len(self.S))
                     if sum(n) == k and all(v <= q for v, q in zip(n, self.q)) and self.A @ n / (o.W * (1.0 if k == 1 else 0.97)) <= Lm]
        self.singles = [tuple(int(i == j) for j in range(len(self.S))) for i in range(len(self.S))]   # one set of one size each: they make every order reachable
        self.forced = {}; self.cand_set = set(self.cand)
        self.layouts: dict[tuple, list] = {}; self.probed: set = set(); self.fatal = None

    # ---- helpers
    def elapsed(self): return time.time() - self.t0
    def left(self): return self.budget - self.elapsed()
    def util(self, n, L): return float(self.A @ n) / (L * self.o.W)
    def items(self, n, flips): return build_items(self.o, dict(zip(self.S, n)), self.mode, dict(zip(self.S, flips)) if flips else None, self.prot)

    def usable(self):
        Lm = self.lim["max_length"]
        return {n: c for n, c in self.cols.items() if c.placed and (Lm is None or c.L <= Lm + 1e-9)}

    def lp(self, ns, L):
        if not len(ns): return math.inf, {}
        r = linprog(L, A_eq=np.array(ns, float).T, b_eq=self.q, method="highs")
        return (r.fun, {i: float(v) for i, v in enumerate(r.x) if v > 1e-6}) if r.status == 0 else (math.inf, {})

    def ip(self, ns, L, limit=.4, gap=5e-4):
        """Like lp() but with whole layers; falls back to the LP when the time limit leaves no solution."""
        if not len(ns): return math.inf, {}
        N = np.array(ns, float).T; ub = np.array([min(q // v for v, q in zip(n, self.q) if v) for n in ns])
        r = milp(np.array(L, float), constraints=LinearConstraint(N, self.q, self.q), integrality=np.ones(len(ns)), bounds=Bounds(0, ub), options={"time_limit": limit, "mip_rel_gap": gap})
        return self.lp(ns, L) if r.x is None else (float(r.fun), {i: float(round(v)) for i, v in enumerate(r.x) if v > .5})

    # ---- accepting engine results
    def accept(self, n, flips, placed):
        """Exact length from f64 geometry; layouts that overlap more than the safety margin are refused."""
        it = self.items(n, flips); pl = to_placements(it, placed); L = max(x for q in pl for x, _ in q["vertices"])
        with self.lock:
            c = self.cols.setdefault(n, Column(n))
            if L >= c.L - 1e-6 and sum(n) > 1: return False
        ov, out = max_overlap(pl, self.o.W)
        if ov > SAFE_OVERLAP or out > SAFE_OVERLAP: self.last_err = f"overlap {ov:.4f} out {out:.4f}"; return False
        with self.lock:
            if sum(n) == 1: self.remember(n, L, flips, placed, pl)
            better = L < c.L - 1e-6
            if better: c.L, c.flips, c.placed = L, flips, placed
        return better

    def remember(self, n, L, flips, placed, pl):
        """Keep the shortest few layouts of a single-set marker that really differ. They make the alternative plans when the limits
        leave only one set per marker (then there is one possible choice of mixes). Larger markers offer other mixes instead."""
        at = []; y0 = min(y for q in pl for _, y in q["vertices"])
        for (i, *_), q in zip(placed, pl):
            xs, ys = zip(*q["vertices"]); at.append((int(i), (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2 - y0, area(q["vertices"])))
        new = Layout(n, L, flips, placed, at=tuple(at)); keep = self.layouts.setdefault(n, [])
        same = [k for k in keep if not new.differs(k, SAME_PLACE * self.o.W)]
        if any(k.L <= L for k in same): return
        keep[:] = sorted([k for k in keep if k not in same] + [new], key=lambda k: k.L)[:KEEP_LAYOUTS]

    def other_layouts(self, n):
        """Remembered layouts of n, shortest first, that differ from the marker in use and fit the table."""
        Lm = self.lim["max_length"] or math.inf
        return [k for k in self.layouts.get(n, [])[1:] if k.L <= Lm + 1e-9]          # the first one is the marker in use

    # ---- choosing the next job
    def rand_flips(self, n):
        if self.mode != "per_set": return ()
        f = [v // 2 for v in n]; odd = [i for i, v in enumerate(n) if v % 2]; self.r.shuffle(odd)
        for i in odd[: len(odd) // 2 + (len(odd) % 2) * self.r.randint(0, 1)]: f[i] += 1
        return tuple(f)

    def job_time(self, n):
        base = min(60.0, max(2.0, self.budget * CFG["base"])) * (1 + 1.5 * self.elapsed() / self.budget)
        return base * max(.35, (float(self.pc @ n) / 60) ** .8)

    def gain_law(self):
        """(mean, spread) of the gain drawn for each candidate, per job kind. When learning, the mean is one Thompson draw shared by all candidates
        of the call: not knowing the mean is no reason to believe in one pair more than in another."""
        if not CFG["learn"]: return GAINS
        law = {k: g.draw(self.rng) for k, g in self.gains.items()}
        return law if CFG["learn"] == 1 else {k: (m, s * GAIN_JITTER) for k, (m, s) in law.items()}

    def learn_gain(self, kd, g, w):
        """g: realised gain of a finished job. A cont job is expected to gain w = 60 / (60 + seconds already spent) times the common mean, so g / w is
        observed, with weight w: a nearly exhausted marker says little about the mean (the estimate becomes sum of gains / sum of w).
        A result longer than its base counts as 0: the old markers stay available, so the job is worth nothing, not less than nothing."""
        self.gains[kd].add(max(0.0, g) / w, w); G = self.gains[kd]
        self.stats.update({f"gain_{kd}": round(G.m, 5), f"gain_{kd}_sd": round(G.scatter(), 5), f"gain_{kd}_n": G.count})

    def realised(self, n, flips, res, ok, base):
        """Gain of a finished merge or cont job over the base length used by choose(), from exact lengths; no layout or an invalid one: 0."""
        if not res: return 0.0
        pl = to_placements(self.items(n, flips), res[1]); g = 1 - max(x for q in pl for x, _ in q["vertices"]) / base
        return g if g > 0 and (ok or max(max_overlap(pl, self.o.W)) <= SAFE_OVERLAP) else 0.0

    def choose(self):
        """Returns (kind, n, flips, warm, seconds) under the lock."""
        f = self.elapsed() / self.budget; busy = [j[1] for j in self.running.values()]
        todo = [n for n in self.cand if sum(n) <= 2 and n not in self.cols and n not in busy]
        if todo and (len(self.cols) + len(busy) < len(self.S) or f < .15):
            n = todo[0]; return "fresh", n, self.rand_flips(n), None, self.job_time(n) * (.6 if sum(n) > 1 else .5)
        us = self.usable(); ns, L, kind = [], [], []
        long = {e for e in self.singles if e in self.cols and self.cols[e].placed and e not in us}      # nested, but longer than the table
        need = [e for e in self.singles if e in self.cand_set and e not in us and (e in long or e not in busy and self.forced.get(e, 0) < 8)]
        if need and f > .1 and (f < .92 or long):          # a size without any usable single-set marker may be impossible to cut exactly: make sure it exists
            # A single set too long for the table: every marker with that size is at least as long, so nothing else can help this order.
            # All workers try, by turns compressing the best layout and starting afresh (compression alone stays in one local optimum).
            e = min(need, key=lambda e: self.forced.get(e, 0)); self.forced[e] = self.forced.get(e, 0) + 1; c = self.cols.get(e)
            if e in long and self.forced[e] % 2: self.bet = (c.L, 60 / (60 + c.seconds)); return "cont", e, c.flips, {"strip_width": c.L + .05, "items": self.shifted(c)}, self.job_time(e) * 1.5
            return "fresh", e, self.rand_flips(e), None, self.job_time(e)
        for n, c in us.items(): ns.append(n); L.append(c.L); kind.append(("have", None))
        law = self.gain_law()
        if f < CFG["merge_end"]:
            spp = self.job_time((1,) + (0,) * (len(self.S) - 1)) / self.pc[0]; Lm_ = self.lim["max_length"]
            if f < CFG["fresh_end"] or not us:                                   # new or repeated mixes, drawn from the model
                u = np.clip(self.model.sample(self.cand, spp, self.rng, CFG["noise"]), .3, .97)
                for n, v in zip(self.cand, u):
                    c = self.cols.get(n)
                    pen = CFG["rep"] * (c.runs if c else 0) + .02 * busy.count(n)
                    Lp = self.A @ n / (self.o.W * max(.05, v - pen))      # few mixes, many repeats: the penalty alone must never reach v
                    if Lm_ is not None and Lp > Lm_ * 1.01: continue                  # a mix the table cannot take (1 % slack: the model is uncertain)
                    ns.append(n); L.append(Lp); kind.append(("fresh", None))
            top = sorted(us, key=lambda n: -self.util(n, us[n].L) - .002 * (sum(n) > 1))[:14]
            act = self.lp(list(us), [c.L for c in us.values()])[1] if us else {}
            pool = list(dict.fromkeys([list(us)[i] for i in act] + top))
            if f > CFG["merge_from"]:
                Lm = self.lim["max_length"] or math.inf
                for a, b in itertools.combinations_with_replacement(pool, 2):
                    n = tuple(x + y for x, y in zip(a, b)); base = us[a].L + us[b].L; m = self.merged.get((a, b), 0)
                    if sum(n) > self.km or any(v > q for v, q in zip(n, self.q)): continue
                    gain = max(0.0, self.rng.normal(*law["merge"])) - .004 * m - .02 * busy.count(n)
                    if n in us and us[n].L < base: gain -= .001
                    if base * (1 - gain) <= Lm: ns.append(n); L.append(base * (1 - gain)); kind.append(("merge", (a, b)))
        for n, c in us.items():                            # continue compressing a known marker
            if f > CFG["cont_from"]:
                g = max(0.0, self.rng.normal(*law["cont"]) * 60 / (60 + c.seconds)) - .01 * busy.count(n)
                ns.append(n); L.append(c.L * (1 - g)); kind.append(("cont", None))
        Lm_ = self.lim["max_length"]
        if Lm_ and f > .2:                                  # markers a little too long for the table: compressing them is worth a try
            for n, c in self.cols.items():
                if c.placed and Lm_ < c.L <= Lm_ * 1.04 and self.rng.random() < math.exp(-(c.L / Lm_ - 1) / .012):
                    ns.append(n); L.append(Lm_ * (.998 + .004 * c.runs)); kind.append(("cont", None))
        _, sol = (self.ip if f > .4 else self.lp)(ns, L)
        picks = [(i, y * L[i]) for i, y in sol.items() if kind[i][0] != "have"]
        if not picks:
            n = min(self.cand, key=lambda n: (self.cols[n].runs if n in self.cols else 0) + 3 * busy.count(n) + self.r.random())
            return "fresh", n, self.rand_flips(n), None, self.job_time(n)
        i = self.r.choices([p[0] for p in picks], [max(p[1], 1e-9) for p in picks])[0]
        n, (kd, ab) = ns[i], kind[i]; T = self.job_time(n)
        if kd == "fresh": return kd, n, self.rand_flips(n), None, T
        if kd == "merge":
            self.merged[ab] = self.merged.get(ab, 0) + 1; self.bet = (us[ab[0]].L + us[ab[1]].L, 1.0)
            fl, warm = self.concat(us[ab[0]], us[ab[1]]); return kd, n, fl, warm, T
        c = us.get(n) or self.cols[n]; self.bet = (c.L, 60 / (60 + c.seconds)); return kd, n, c.flips, {"strip_width": c.L + .05, "items": self.shifted(c)}, T

    def shifted(self, c, dx=0.01):
        """placed list translated so that the layout starts at x = dx."""
        it = self.items(c.n, c.flips); x0 = min(x for q in to_placements(it, c.placed, shift=False) for x, _ in q["vertices"])
        return [(int(i), r, x - x0 + dx, y) for i, r, x, y in c.placed]

    def concat(self, a: Column, b: Column):
        """Warm start for a+b: tries both orders and, where the mode allows, half-turned blocks; keeps the tightest seam."""
        W = self.o.W; best = None
        can_turn = self.mode != "one_way" and not self.prot
        def block(c, turn):
            it = self.items(c.n, c.flips); P = self.shifted(c, 0.0)
            if turn: P = [(i, (r + 180) % 360, c.L - x, W - y) for i, r, x, y in P]
            polys = [[[px + x, py + y] for px, py in rot(it[i].piece["vertices"], int(round(r)) % 360)] for i, r, x, y in P]
            return it, P, edge_profile(polys, W, 1), edge_profile(polys, W, -1)
        B = {(k, t): block(c, t) for k, c in (("a", a), ("b", b)) for t in ((False, True) if can_turn else (False,))}
        for (k1, t1), x in B.items():
            for (k2, t2), y in B.items():
                if k1 == k2 and a is not b or (a is b and (k1, k2) != ("a", "b")): continue
                s = x[2] + y[3]; off = float(np.max(s[np.isfinite(s)], initial=0.0)) + .05
                c1, c2 = (a, b) if k1 == "a" else (b, a); tot = max(c1.L, off + c2.L)
                if best is None or tot < best[0] - 1e-6: best = (tot, off, (c1, t1, x), (c2, t2, y))
        tot, off, p, q = best; n = tuple(x + y for x, y in zip(a.n, b.n)); flips = ()
        if self.mode == "per_set":
            tf = lambda c, t: [v - f if t else f for v, f in zip(c.n, c.flips)]
            flips = tuple(x + y for x, y in zip(tf(p[0], p[1]), tf(q[0], q[1])))
        new = self.items(n, flips); fixed = self.mode == "per_set"
        def names(items):
            """(size, how many-th piece of that size) of every item: two pieces of one size may carry the same id."""
            out, seen = [], {}
            for t in items: k = (t.size, t.angles[0] if fixed else 0); out.append((t.size, seen.get(k, 0))); seen[k] = seen.get(k, 0) + 1
            return out
        key = {(nm, it.angles[0] if fixed else 0): i for i, (nm, it) in enumerate(zip(names(new), new))}
        old = {id(it): names(it) for it, *_ in (p[2], q[2])}
        out = [(key[(old[id(it)][i], float(round(r) % 360) if fixed else 0)], r, x + dx + .01, y)
               for (it, P, *_), dx in ((p[2], 0.0), (q[2], off)) for i, r, x, y in P]
        return flips, {"strip_width": tot + .06, "items": out}

    # ---- main loop
    def worker(self):
        while True:
            with self.lock:
                if self.stop_flag or self.left() < 1: return
                try: kd, n, fl, warm, T = self.choose()
                except Exception as e:                       # a failed choice must not kill the worker: repeat the least tried mix instead
                    self.last_err = repr(e); self.stats["choose_errors"] = self.stats.get("choose_errors", 0) + 1
                    n = min(self.cand, key=lambda n: self.cols[n].runs if n in self.cols else 0); kd, fl, warm, T = "fresh", self.rand_flips(n), None, self.job_time(n)
                T = self.fit_time(n, T)
                self.jobs += 1; jid = self.jobs; self.stats[kd] += 1; bet = self.bet
                run = MarkerRun(self.o, self.items(n, fl), T, jid * 7919 % 100003, 1, .5 if kd == "fresh" else .4, warm); self.running[jid] = (run, n)
            kill = threading.Timer(max(.5, min(T + 8, self.left())), run.stop); kill.start()
            try: res = run.run()
            finally: kill.cancel()
            ok = bool(res) and self.accept(n, fl, res[1])
            if not res and run.err and not run.stopped: self.diagnose(n)
            g = self.realised(n, fl, res, ok, bet[0]) if CFG["learn"] and kd != "fresh" and not self.stop_flag else None      # a job cut by stop() says nothing
            with self.lock:
                self.running.pop(jid, None); c = self.cols.setdefault(n, Column(n)); c.runs += 1; c.seconds += T
                if g is not None: self.learn_gain(kd, g, bet[1])
                if res and kd == "fresh": self.model.add(n, T / float(self.pc @ n), self.util(n, res[0]))
                elif kd == "fresh": self.last_err = run.err or "no layout"
            if ok: self.improved(kd, n)

    def fit_time(self, n, T):
        """Seconds for the next job. The last job takes all the time that is left, but not while another size has no marker at all."""
        left = self.left(); busy = [j[1] for j in self.running.values()]
        waiting = [e for e in self.singles if e != n and e in self.cand_set and e not in busy and not (e in self.cols and self.cols[e].placed)]
        T = min(T, max(1.0, left - .3))
        if waiting: return min(T, max(.5, (left - .3) / math.ceil((len(waiting) + 1) / self.procs)))
        return max(1.0, left - .3) if left - T < 4 else T

    # ---- pieces the engine cannot handle
    def refused(self, items):
        """The engine's error message for these items alone, or None when it accepts them."""
        run = MarkerRun(self.o, items, .05); kill = threading.Timer(5, run.stop); kill.start()
        try: res = run.run()
        finally: kill.cancel()
        return None if res or run.stopped else run.err.strip() or None

    def diagnose(self, n):
        """The engine gave an error for mix n. A piece it refuses even alone makes the order impossible, whatever the limits and the
        time: find it, end the search and name it. Each size is examined once, and only while it has no marker."""
        with self.lock:
            sizes = [i for i, v in enumerate(n) if v and i not in self.probed and not any(c.placed and m[i] for m, c in self.cols.items())]
            self.probed.update(sizes)
        if not sizes: return
        square = Item("", {"id": "", "vertices": [[0, 0], [1, 0], [1, 1], [0, 1]]}, [0.0], [1])
        side = self.o.W / 10; square.piece["vertices"] = [[x * side, y * side] for x, y in square.piece["vertices"]]
        err = self.refused([square])
        if err: self.fatal = self.fatal or RuntimeError("Bộ giác sơ đồ không chạy được: " + err.splitlines()[0][:160]); self.stop(); return
        alone = lambda i: [Item(t.size, t.piece, t.angles, t.slots[:1]) for t in self.items(self.singles[i], ())]
        bad = {}
        for i in sizes:
            for t in alone(i):
                if self.stop_flag: return
                err = self.refused([t])
                if err: bad.setdefault(t.piece["id"], (err, [t.size]))
        for pid, (_, where) in bad.items():                  # the same piece is usually wrong in every size: say so at once
            for i, s in enumerate(self.S):
                if s not in where and any(t.piece["id"] == pid and self.refused([t]) for t in alone(i)): where.append(s)
        if not bad: return
        def why(err):
            for key, text in (("intersecting edges", "đường viền tự cắt"), ("duplicate points", "đường viền chạm vào chính nó (có đỉnh lặp lại)"),
                              ("initial placement", f"không đặt vừa khổ vải {self.o.W:g} mm")):
                if key in err: return text
            return "bộ giác báo lỗi \"" + err.splitlines()[0][:160] + "\""
        parts = [f"chi tiết {pid} cỡ {', '.join(sorted(where, key=self.S.index))}: {why(err)}" for pid, (err, where) in list(bad.items())[:5]]
        self.fatal = self.fatal or Infeasible("Bộ giác sơ đồ không xử lý được hình dạng rập (" + "; ".join(parts) + "). Nới giới hạn hoặc tăng thời gian không giúp được; hãy kiểm tra lại rập này.")
        self.stop()

    def shorten_missing(self):
        """Last chance for sizes whose only marker is a little too long for the table: the exact shortening of polish.py."""
        from .polish import slp                              # numpy/scipy only; imported here because no other path of the planner needs it
        Lm = self.lim["max_length"]; near = [c for e, c in self.cols.items() if sum(e) == 1 and c.placed and Lm and Lm < c.L <= 1.04 * Lm]
        for c in near:
            try: self.accept(c.n, c.flips, slp(self.items(c.n, c.flips), c.placed, self.o.W, min(3.0, .05 * self.budget) / len(near))[0])
            except Exception as e: self.last_err = f"polish {e!r}"

    def improved(self, kd, n):
        with self.lock:
            us = self.usable(); v, _ = self.ip(list(us), [c.L for c in us.values()]) if us else (math.inf, {})
            u = self.total_area / (v * self.o.W)
            if u > self.best_u + 1e-6:
                self.best_u = u
                if self.on_update: self.on_update(self, kd, n, u)

    def run(self):
        self.precheck(); self.t0 = time.time(); th = [threading.Thread(target=self.worker, daemon=True) for _ in range(self.procs)]
        for t in th: t.start()
        for t in th: t.join()
        if self.fatal: raise self.fatal
        self.shorten_missing()
        us = self.usable(); miss = [s for i, s in enumerate(self.S) if not any(n[i] for n in us)]
        if miss or not math.isfinite(self.lp(list(us), [c.L for c in us.values()])[0]) or (self.single_plan(us) is None and self.ilp(us, limit=8.0) is None):   # single-set markers for every size always reach the order
            raise Infeasible(self.why_infeasible(miss))
        return self

    def why_infeasible(self, miss):
        """Vietnamese explanation: which size could not be placed under the limits, and how long the best layout found is."""
        Lm, ms = self.lim["max_length"], self.lim["max_sets"]; parts = []
        for s in miss or self.S:
            i = self.S.index(s); ls = [c.L for n, c in self.cols.items() if c.placed and n[i]]
            if Lm and ls: parts.append(f"cỡ {s}: sơ đồ ngắn nhất giác được dài {min(ls):.0f} mm, vượt chiều dài bàn cắt {Lm:.0f} mm")
            elif Lm: parts.append(f"cỡ {s}: không giác được sơ đồ nào ngắn hơn bàn cắt {Lm:.0f} mm (một bộ cần tối thiểu {self.A[i] / self.o.W:.0f} mm)")
            else: parts.append(f"cỡ {s}")
        tail = " Hãy tăng chiều dài bàn cắt" + (", số bộ tối đa" if ms else "") + " hoặc tăng thời gian tính." if Lm else " Hãy nới giới hạn đã nhập hoặc tăng thời gian tính."
        return "Không tìm được sơ đồ hợp lệ với giới hạn đã nhập (" + "; ".join(parts) + ")." + tail

    def precheck(self):
        Lm = self.lim["max_length"]
        for i, s in enumerate(self.S):
            for p in self.o.by_size[s]:
                h = max(y for _, y in p["vertices"]) - min(y for _, y in p["vertices"]); w = max(x for x, _ in p["vertices"]) - min(x for x, _ in p["vertices"])
                if h > self.o.W + .01: raise Infeasible(f"Chi tiết {p['id']} cỡ {s} cao {h:.0f} mm, lớn hơn khổ vải {self.o.W:.0f} mm (chỉ được xoay 0° hoặc 180°).")
                if Lm and w > Lm: raise Infeasible(f"Chi tiết {p['id']} cỡ {s} dài {w:.0f} mm, lớn hơn chiều dài bàn cắt {Lm:.0f} mm.")
            if Lm and self.A[i] / self.o.W > Lm: raise Infeasible(f"Bàn cắt {Lm:.0f} mm quá ngắn: một bộ cỡ {s} cần tối thiểu {self.A[i] / self.o.W:.0f} mm (diện tích bộ chia khổ vải), thực tế thường dài hơn.")

    def stop(self):
        self.stop_flag = True
        with self.lock:
            for run, _ in self.running.values(): run.stop()

    # ---- final integer programme
    def ilp(self, us, obj="fabric", forbid=(), limit=3.0):
        """obj: fabric | markers (fewest different markers) | spreads (fewest spreads). forbid: supports already used.
        The fabric plan never comes back empty while the order is reachable: a time-out without a solution is retried with more time,
        then replaced by one marker per size when single-set markers exist."""
        y = self._ilp(us, obj, forbid, limit)
        if y is None and obj == "fabric" and not forbid and us:
            y = self._ilp(us, obj, forbid, max(limit * 4, 12.0)) or self.single_plan(us)
        return y

    def single_plan(self, us):
        y = {}
        for i, q in enumerate(self.q):
            e = tuple(int(i == j) for j in range(len(self.S)))
            if e not in us: return None
            y[e] = int(round(q))
        return y

    def _ilp(self, us, obj, forbid, limit):
        ns = list(us); L = np.array([us[n].L for n in ns]); m = len(ns); N = np.array(ns, float).T
        cap = self.lim["max_layers"] or DEFAULT_LAYERS
        ub = np.array([min(q // v for v, q in zip(n, self.q) if v) for n in ns])
        if obj == "fabric" and not forbid:
            r = milp(L, constraints=LinearConstraint(N, self.q, self.q), integrality=np.ones(m), bounds=Bounds(0, ub), options={"time_limit": limit, "mip_rel_gap": 1e-6})
            self.ilp_status = r.status; return self.pick(r, ns, m)
        scale = float(L @ (self.q.sum() / m / np.maximum(1, np.array(ns).sum(1)))) or 1.0
        w = {"fabric": (0, 0), "markers": (1, 0), "spreads": (0, 1)}[obj]            # weights on binaries z, spreads t
        big = .02 * self.total_area / self.o.W                                        # one marker/spread is worth 2 % of the fabric
        c = np.concatenate([L, np.full(m, w[0] * big), np.full(m, w[1] * big)])
        cons = [LinearConstraint(np.hstack([N, np.zeros((len(self.S), 2 * m))]), self.q, self.q),
                LinearConstraint(np.hstack([np.eye(m), -np.diag(ub), np.zeros((m, m))]), -np.inf, 0),
                LinearConstraint(np.hstack([-np.eye(m), np.eye(m), np.zeros((m, m))]), -np.inf, 0),
                LinearConstraint(np.hstack([np.eye(m), np.zeros((m, m)), -cap * np.eye(m)]), -np.inf, 0)]
        for sup in forbid:
            row = np.zeros(3 * m); row[m:2 * m] = -1.0; k = 0
            for n in sup:
                if n in us: row[m + ns.index(n)] = 1.0; k += 1
            cons.append(LinearConstraint(row[None, :], -np.inf, k - 1))
        r = milp(c, constraints=cons, integrality=np.ones(3 * m), bounds=Bounds(0, np.concatenate([ub, np.ones(m), np.full(m, 1e4)])), options={"time_limit": limit, "mip_rel_gap": 1e-4})
        return self.pick(r, ns, m)

    @staticmethod
    def pick(r, ns, m):
        return None if r.x is None else {ns[i]: int(round(v)) for i, v in enumerate(r.x[:m]) if v > .5}
