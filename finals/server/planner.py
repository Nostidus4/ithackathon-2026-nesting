"""Cutting-plan optimiser.

Column view: a marker with n_s sets of size s and length L is a column; choosing layers y >= 0 (integers) with
sum(n_s * y) = order_s and minimum sum(L * y) is an integer programme. Good columns are not known in advance, so:
  1. an online Bayesian regression (trained only on markers nested during this run) predicts the utilisation of size
     mixes that have not been nested yet;
  2. Thompson sampling: draw plausible lengths for all candidate mixes, solve the LP on the draw, and nest the mixes the
     LP wants. Exploration vs. exploitation follows from the uncertainty of the model;
  3. good markers are concatenated (matching edge profiles) and compressed together, which gives larger, denser columns;
  4. an integer programme picks the layers so that every size is cut exactly.
Optional (CFG "chain", off by default): chains of 3-6 good blocks, ordered by annealing at the LP prices (server/chain.py), compete with 2 and 3.
"""
from __future__ import annotations
import itertools, json, math, os, random, threading, time
from dataclasses import dataclass
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from .core import MarkerRun, Order, build_items, edge_profile, max_overlap, rot, to_placements

PROCS = int(os.environ.get("SOLVER_PROCS", os.cpu_count() or 4))
SAFE_OVERLAP = 0.006      # exam tolerance is 0.01 mm
DEFAULT_LAYERS = 100      # proposed cap on layers per spread; it does not change fabric utilisation


# search schedule (fractions of the budget); values chosen with experiments/bench.py
CFG = {"kf": 3, "km": 12, "fresh_end": .5, "merge_from": .3, "cont_from": .5, "merge_end": .92, "noise": .006, "base": .08, "rep": .004, "small_kits": 16,
       "chain": 0, "elite": 1}      # chain: 1 = also propose chains of 3-6 blocks; elite: different layouts kept per mix, as blocks for chains
CFG.update(json.loads(os.environ.get("PLANNER_CFG", "{}")))
CHAIN_NOISE = .006         # scatter (sd) of one chain's realised relative gain around the mean of this order; the only constant of the gain learning
CHAIN_MIXES = 14           # mixes offered to the annealing, as many as the merges use
CHAIN_ITERS = (2000, 50000)  # annealing steps per call; the number is adapted to the measured speed so that a call takes about CHAIN_SECONDS
CHAIN_SECONDS = .3


class Infeasible(Exception): pass


@dataclass
class Column:
    n: tuple                 # sets per size
    L: float = math.inf      # exact length (mm)
    flips: tuple = ()
    placed: list = None      # engine frame: [(item, deg, tx, ty)] for build_items(n, flips)
    runs: int = 0
    seconds: float = 0.0
    elite: tuple = ()        # only with CFG["elite"] > 1: [(L, flips, placed, edges)] of different layouts, shortest first (until merge_end the first one is the best above)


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
        # chains: proposals are computed outside the lock by one worker at a time and read by choose()
        self.chains = []; self.chained: dict[tuple, int] = {}; self.chain_key = None; self.chain_pi = None; self.chain_busy = False
        self.seams = None; self.blocks = {}; self.chain_r = random.Random(seed + 1); self.chain_iters = CHAIN_ITERS[0]   # own generator: self.rng / self.r stay as they were
        self.gain_m, self.gain_s = .007, .006                # belief about the mean gain of a chain; the prior is the one of the merges
        if CFG["chain"]: self.stats.update(chain=0, chain_calls=0, chain_s=0.0, chain_max_s=0.0)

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
        """Exact length from f64 geometry; layouts that overlap more than the safety margin are refused. True = the best layout of n got shorter."""
        it = self.items(n, flips); pl = to_placements(it, placed); L = max(x for q in pl for x, _ in q["vertices"])
        on = (CFG["chain"] or CFG["elite"] > 1) and self.left() > (1 - CFG["merge_end"]) * self.budget; k = CFG["elite"] if on else 1     # no blocks once no chain can start
        with self.lock:
            c = self.cols.setdefault(n, Column(n))
            if L >= c.L - 1e-6 and (k <= 1 or len(c.elite) >= k and L >= c.elite[-1][0]): return False
        ov, out = max_overlap(pl, self.o.W)
        if ov > SAFE_OVERLAP or out > SAFE_OVERLAP: self.last_err = f"overlap {ov:.4f} out {out:.4f}"; return False
        edges = self.edges(n, flips, placed, pl, L) if on else None
        with self.lock:
            better = L < c.L - 1e-6
            if better: c.L, c.flips, c.placed = L, flips, placed
            if k > 1: self.keep_elite(c, (L, flips, placed, edges), k)
        return better or k <= 1

    def edges(self, n, flips, placed, pl, L):
        """Both ends of a layout: depth of the notch per band, as a share of W. Deeper than W / 10 counts as W / 10 (no seam gets that far).
        With chains on this also fills the profile cache of the new block (0.1-0.3 s), here in the worker that found it and without the lock."""
        W = self.o.W; p = None
        if CFG["chain"]:
            try: b = self.block(n, flips, placed); p = [self.seams.profiles(b, t) for t in ((False, True) if self.seams.can_turn else (False,))][0]
            except Exception as e: self.last_err = f"chain {e!r}"
        if p is None: polys = [q["vertices"] for q in pl]; p = edge_profile(polys, W, 1), edge_profile(polys, W, -1)
        return np.clip(np.concatenate([L - p[0], -p[1]]) / W, 0, .1)

    def block(self, n, flips, placed):
        """The layout as a block of server/chain.py. Its uid is a hash of the content, so a changed layout always gets a new one."""
        from .chain import Seams, make_block
        with self.lock:
            if self.seams is None: self.seams = Seams(self.o, self.mode, self.prot)
        u = n, hash((flips, *map(tuple, placed))); b = self.blocks.get(u)
        if b is None: b = self.blocks[u] = make_block(self.o, self.mode, self.prot, n, flips, placed, u)
        return b

    @staticmethod
    def keep_elite(c, new, k, tol=.005):
        """The k shortest different layouts. Two layouts are the same block when their ends differ by less than tol * W on average: a chain
        only sees length and ends, so of two such layouts the longer one is useless, however much longer it is."""
        keep = []
        for e in sorted((*c.elite, new), key=lambda e: e[0]):
            if len(keep) < k and all(np.abs(e[3] - x[3]).mean() >= tol for x in keep): keep.append(e)
        c.elite = tuple(keep)

    # ---- chains of blocks
    @staticmethod
    def chain_id(seq): return tuple(sorted(b.n for b, _ in seq))      # repeats are counted per set of mixes, as for the merges

    def propose_chains(self):
        """Refresh self.chains when the blocks, the prices or the chains already tried have changed. Everything slow runs without the lock, in one
        worker at a time; the others go on with the previous proposals. A failure costs the chains, never the worker."""
        with self.lock:
            f = self.elapsed() / self.budget
            if self.chain_busy or self.stop_flag or self.km < 3 or not CFG["merge_from"] < f < CFG["merge_end"]: return
            us = self.usable()
            if not us: return
            snap = {n: (c.L, [e[:3] for e in c.elite] or [(c.L, c.flips, c.placed)]) for n, c in us.items()}
            tried = dict(self.chained); avoid = {j[1] for j in self.running.values()}; gm = self.gain_m; self.chain_busy = True
        t = time.time(); called = False
        try:
            from .chain import anneal, build, duals
            ns = list(snap); pi = duals(ns, [snap[n][0] for n in ns], self.q)
            if pi is None: return
            # blocks: lowest reduced cost relative to the length; at least two more blocks must still fit
            ns = sorted((n for n in ns if sum(n) + 2 <= self.km), key=lambda n: 1 - float(pi @ n) / snap[n][0])[:CHAIN_MIXES]
            pool = [self.block(n, *e[1:]) for n in ns for e in snap[n][1]]
            key = (frozenset(b.uid for b in pool), sum(tried.values()))
            if key == self.chain_key and np.allclose(pi, self.chain_pi, rtol=5e-4, atol=1e-6): return
            self.chain_key, self.chain_pi = key, pi; called = True                # set first: a failing input is not tried again
            gain = lambda seq: max(0.0, gm - .004 * tried.get(self.chain_id(seq), 0))
            t1 = time.time()
            top = anneal(self.seams, pool, pi, self.q, self.km, self.lim["max_length"] or math.inf, gain, self.chain_r, self.chain_iters, avoid=avoid) if pool else []
            speed = self.chain_iters / max(time.time() - t1, 1e-3)
            self.chain_iters = int(min(CHAIN_ITERS[1], max(CHAIN_ITERS[0], speed * CHAIN_SECONDS)))
            new = [(self.chain_id(seq), *build(self.seams, seq)) for _, seq in top]
            with self.lock: self.chains = new
        except Exception as e:
            self.last_err = f"chain {e!r}"
            with self.lock: self.chains = []; self.stats["chain_errors"] = self.stats.get("chain_errors", 0) + 1
        finally:
            with self.lock:
                self.chain_busy = False; dt = time.time() - t
                if called: self.stats["chain_calls"] += 1; self.stats["chain_s"] = round(self.stats["chain_s"] + dt, 3); self.stats["chain_max_s"] = round(max(self.stats["chain_max_s"], dt), 3)

    def chain_gain(self, n, flips, warm, res):
        """Realised relative gain of a compressed chain over its seam length, both exact; 0 when there is no valid or no shorter layout."""
        if not res: return 0.0
        it = self.items(n, flips); pl = to_placements(it, res[1]); size = lambda pl: max(x for q in pl for x, _ in q["vertices"])
        g = 1 - size(pl) / size(to_placements(it, warm["items"]))
        return g if g > 0 and max(max_overlap(pl, self.o.W)) <= SAFE_OVERLAP else 0.0

    def learn_gain(self, g):
        """Normal prior, normal observation with known scatter CHAIN_NOISE."""
        a, b = self.gain_s ** -2, CHAIN_NOISE ** -2
        self.gain_m, self.gain_s = (a * self.gain_m + b * g) / (a + b), (a + b) ** -.5

    # ---- choosing the next job
    def rand_flips(self, n):
        if self.mode != "per_set": return ()
        f = [v // 2 for v in n]; odd = [i for i, v in enumerate(n) if v % 2]; self.r.shuffle(odd)
        for i in odd[: len(odd) // 2 + (len(odd) % 2) * self.r.randint(0, 1)]: f[i] += 1
        return tuple(f)

    def job_time(self, n):
        base = min(60.0, max(2.0, self.budget * CFG["base"])) * (1 + 1.5 * self.elapsed() / self.budget)
        return base * max(.35, (float(self.pc @ n) / 60) ** .8)

    def choose(self):
        """Returns (kind, n, flips, warm, seconds) under the lock."""
        f = self.elapsed() / self.budget; busy = [j[1] for j in self.running.values()]
        todo = [n for n in self.cand if sum(n) <= 2 and n not in self.cols and n not in busy]
        if todo and (len(self.cols) + len(busy) < len(self.S) or f < .15):
            n = todo[0]; return "fresh", n, self.rand_flips(n), None, self.job_time(n) * (.6 if sum(n) > 1 else .5)
        us = self.usable(); ns, L, kind = [], [], []
        need = [e for e in self.singles if e in self.cand_set and e not in us and e not in busy and self.forced.get(e, 0) < 8]
        if need and f > .1 and f < .92:                    # a size without any usable single-set marker may be impossible to cut exactly: make sure it exists
            e = min(need, key=lambda e: self.forced.get(e, 0)); self.forced[e] = self.forced.get(e, 0) + 1; c = self.cols.get(e)
            if c and c.placed: return "cont", e, c.flips, {"strip_width": c.L + .05, "items": self.shifted(c)}, self.job_time(e) * 1.5
            return "fresh", e, self.rand_flips(e), None, self.job_time(e)
        for n, c in us.items(): ns.append(n); L.append(c.L); kind.append(("have", None))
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
                    gain = max(0.0, self.rng.normal(.007, .006)) - .004 * m - .02 * busy.count(n)
                    if n in us and us[n].L < base: gain -= .001
                    if base * (1 - gain) <= Lm: ns.append(n); L.append(base * (1 - gain)); kind.append(("merge", (a, b)))
                if CFG["chain"]:
                    for j, (cid, n, _, _, base) in enumerate(self.chains):
                        if sum(n) > self.km or any(v > q for v, q in zip(n, self.q)): continue
                        gain = max(0.0, self.rng.normal(self.gain_m, self.gain_s)) - .004 * self.chained.get(cid, 0) - .02 * busy.count(n)
                        if n in us and us[n].L < base: gain -= .001
                        if base * (1 - gain) <= Lm: ns.append(n); L.append(base * (1 - gain)); kind.append(("chain", j))
        for n, c in us.items():                            # continue compressing a known marker
            if f > CFG["cont_from"]:
                g = max(0.0, self.rng.normal(.003, .003) * 60 / (60 + c.seconds)) - .01 * busy.count(n)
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
            self.merged[ab] = self.merged.get(ab, 0) + 1
            fl, warm = self.concat(us[ab[0]], us[ab[1]]); return kd, n, fl, warm, T
        if kd == "chain":
            cid, n, fl, warm, _ = self.chains[ab]; self.chained[cid] = self.chained.get(cid, 0) + 1; return kd, n, fl, warm, T
        c = us.get(n) or self.cols[n]; return kd, n, c.flips, {"strip_width": c.L + .05, "items": self.shifted(c)}, T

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
        key = {(it.size, it.piece["id"], it.angles[0] if fixed else 0): i for i, it in enumerate(new)}
        out = [(key[(it[i].size, it[i].piece["id"], float(round(r) % 360) if fixed else 0)], r, x + dx + .01, y)
               for (it, P, *_), dx in ((p[2], 0.0), (q[2], off)) for i, r, x, y in P]
        return flips, {"strip_width": tot + .06, "items": out}

    # ---- main loop
    def worker(self):
        while True:
            if CFG["chain"]: self.propose_chains()
            with self.lock:
                if self.stop_flag or self.left() < 1: return
                try: kd, n, fl, warm, T = self.choose()
                except Exception as e:                       # a failed choice must not kill the worker: repeat the least tried mix instead
                    self.last_err = repr(e); self.stats["choose_errors"] = self.stats.get("choose_errors", 0) + 1
                    n = min(self.cand, key=lambda n: self.cols[n].runs if n in self.cols else 0); kd, fl, warm, T = "fresh", self.rand_flips(n), None, self.job_time(n)
                T = min(T, max(1.0, self.left() - .3))
                if self.left() - T < 4: T = max(1.0, self.left() - .3)
                self.jobs += 1; jid = self.jobs; self.stats[kd] += 1
                run = MarkerRun(self.o, self.items(n, fl), T, jid * 7919 % 100003, 1, .5 if kd == "fresh" else .4, warm); self.running[jid] = (run, n)
            kill = threading.Timer(max(.5, min(T + 8, self.left())), run.stop); kill.start()
            try: res = run.run()
            finally: kill.cancel()
            ok = bool(res) and self.accept(n, fl, res[1])
            g = self.chain_gain(n, fl, warm, res) if kd == "chain" else None
            with self.lock:
                if g is not None: self.learn_gain(g)
                self.running.pop(jid, None); c = self.cols.setdefault(n, Column(n)); c.runs += 1; c.seconds += T
                if res and kd == "fresh": self.model.add(n, T / float(self.pc @ n), self.util(n, res[0]))
                elif kd == "fresh": self.last_err = run.err or "no layout"
            if ok: self.improved(kd, n)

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
    def gap(self):
        """Diagnostic: fabric length (mm) with fractional and with whole layers on the same usable columns, and what the rounding costs (%).
        None where there is no solution. Changes nothing in the search."""
        with self.lock: us = {n: c.L for n, c in self.usable().items()}
        lp, _ = self.lp(list(us), list(us.values())); out = {"lp": None, "ip": None, "rounding_pct": None}
        if not math.isfinite(lp): return out
        ip, y = self.ip(list(us), list(us.values()), limit=3.0, gap=1e-6); out["lp"] = lp
        if y and all(abs(v - round(v)) < 1e-6 for v in y.values()): out.update(ip=ip, rounding_pct=100 * (ip / lp - 1))     # ip() falls back to the LP on a time-out
        return out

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
