"""Chains of blocks in planner.py (#83): off by default without any trace, and well behaved when switched on. No engine: every nesting run is a
shelf packing with a shuffled piece order, on a simulated clock, so whole planner runs are deterministic and take seconds."""
import importlib.util, json, math, random, subprocess, sys, threading, time, types
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pytest
from server import core, planner as PL
from server.core import Order, to_placements
from server.planner import Column

HERE = Path(__file__).resolve().parent
BASE = "53cbd50"                                             # last commit before chains entered the planner
LIMITS = [None, {"max_sets": 4, "max_length": 9000, "max_layers": 30}]
MODES = ["free", "per_set", "one_way"]


def order(name="228"): return Order.parse(json.load(open(HERE.parent / f"data/{name}.json")), name)


@pytest.fixture(scope="module")
def base():
    """planner.py of BASE as a module of the server package. git.exe: a worktree made by Windows git is unreadable for the git inside WSL."""
    for git in ("git", "git.exe"):
        try: r = subprocess.run([git, "show", f"{BASE}:finals/server/planner.py"], cwd=HERE, capture_output=True)
        except OSError: continue
        if r.returncode == 0: break
    else: pytest.skip("git history not available")
    m = types.ModuleType("server._planner_base"); m.__package__ = "server"; sys.modules[m.__name__] = m
    exec(compile(r.stdout.decode(), "planner_base.py", "exec"), m.__dict__); return m


def shelves(items, W, r):
    """Pieces in columns from the bottom up, in random order: valid, and of varying length."""
    todo = [(i, r.choice(t.angles)) for i, t in enumerate(items) for _ in t.slots]; r.shuffle(todo); x = y = w = 0.0; out = []
    for i, deg in todo:
        v = core.rot(items[i].piece["vertices"], int(deg)); x0, y0 = min(a for a, _ in v), min(b for _, b in v)
        dx, dy = max(a for a, _ in v) - x0, max(b for _, b in v) - y0
        if y + dy > W: x += w; y = w = 0.0
        out.append((i, deg, x - x0, y - y0)); y += dy; w = max(w, dx)
    return x + w, out


def simulate(mod, monkeypatch, mode, lim, seed=1, budget=60, step=.25, name="228"):
    """One worker, a clock that only the runs advance, one other mix always busy. Returns (planner, log of every engine job)."""
    clock = [1000.0]; log = []; monkeypatch.setattr(mod, "time", types.SimpleNamespace(time=lambda: clock[0]))
    class Run:
        err = ""
        def __init__(self, o, items, T, seed, workers, frac, warm):
            self.a = o, items; self.seed, self.T, self.warm = seed, T, warm
            log.append((clock[0], [(i.size, i.piece["id"], i.angles, i.slots) for i in items], T, seed, workers, frac, warm))
        def run(self):
            clock[0] += self.T * step + .5; w, pl = shelves(self.a[1], self.a[0].W, random.Random(self.seed))
            p.running[-1] = (self, p.cand[self.seed % len(p.cand)]); return (w, pl) if self.seed % 9 else None
        def stop(self): pass
    monkeypatch.setattr(mod, "MarkerRun", Run)
    p = mod.Planner(order(name), mode, lim, budget=budget, procs=1, seed=seed); ip = p.ip
    p.ip = lambda ns, L, *a, **k: ip(ns, L, limit=60)        # no time-outs: the result must not depend on the load of the machine
    p.worker(); return p, log


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("lim", LIMITS)
def test_default_is_identical_to_base(base, monkeypatch, mode, lim):
    assert not PL.CFG["chain"] and PL.CFG["elite"] == 1
    (a, la), (b, lb) = simulate(base, monkeypatch, mode, lim), simulate(PL, monkeypatch, mode, lim)
    assert len(la) > 25 and la == lb and a.stats == b.stats and a.stats["merge"] and a.stats["cont"] and a.last_err == b.last_err
    assert a.rng.bit_generator.state == b.rng.bit_generator.state and a.r.getstate() == b.r.getstate()
    assert a.best_u == b.best_u and list(a.cols) == list(b.cols) and all((x.L, x.flips, x.placed, x.runs) == (y.L, y.flips, y.placed, y.runs) for x, y in zip(a.cols.values(), b.cols.values()))


def test_default_never_touches_chain(monkeypatch):
    monkeypatch.setattr(PL.Planner, "propose_chains", lambda self: 1 / 0); monkeypatch.setitem(sys.modules, "server.chain", None)
    simulate(PL, monkeypatch, "free", None, budget=30)


# ---- chains on, with a small stand-in for server/chain.py (interface of experiments/F22.md)
@dataclass(frozen=True, eq=False)
class Block:
    uid: tuple; n: tuple; L: float; flips: tuple; placed: list


def stub_chain(squeeze=0.0, fail=False):
    """squeeze: relative length saved by every seam sum, to make chains (un)attractive. Random chains instead of annealing."""
    m = types.ModuleType("server.chain"); m.calls = []; m.fail = fail
    def make_block(o, mode, prot, n, flips, placed, uid):
        it = PL.build_items(o, dict(zip(o.sizes, n)), mode, dict(zip(o.sizes, flips)) if flips else None, prot); pl = to_placements(it, placed)
        x0 = min(x for q in to_placements(it, placed, shift=False) for x, _ in q["vertices"])
        return Block(uid, n, core.length(pl), flips, [(i, r, x - x0, y) for i, r, x, y in placed])
    class Seams:
        def __init__(self, o, mode, prot, step=4.0): self.o, self.mode, self.prot = o, mode, prot
        can_turn = False
        def profiles(self, b, turn):
            P = [q["vertices"] for q in to_placements(PL.build_items(self.o, dict(zip(self.o.sizes, b.n)), self.mode, dict(zip(self.o.sizes, b.flips)) if b.flips else None, self.prot), b.placed)]
            return core.edge_profile(P, self.o.W, 1), core.edge_profile(P, self.o.W, -1)
        def length(self, seq): return sum(b.L for b, _ in seq) * (1 - squeeze)
    def build(seams, seq, overlap=0.0):
        o, S = seams.o, seams.o.sizes; n = tuple(map(sum, zip(*(b.n for b, _ in seq)))); per = seams.mode == "per_set"
        flips = tuple(map(sum, zip(*(b.flips for b, _ in seq)))) if per else ()
        items = lambda n, f: PL.build_items(o, dict(zip(S, n)), seams.mode, dict(zip(S, f)) if per else None, seams.prot)
        key = {(t.size, t.piece["id"], t.angles[0] if per else 0): i for i, t in enumerate(items(n, flips))}; out, x = [], 0.0
        for b, _ in seq:
            it = items(b.n, b.flips); out += [(key[(it[i].size, it[i].piece["id"], float(r) if per else 0)], r, dx + x, y) for i, r, dx, y in b.placed]; x += b.L
        return n, flips, {"strip_width": x + .05, "items": out}, seams.length(seq)
    def duals(ns, L, q):
        r = PL.linprog(L, A_eq=np.array(ns, float).T, b_eq=q, method="highs"); return r.eqlin.marginals if r.status == 0 else None
    def anneal(seams, pool, pi, q, km, Lmax, gain, rng, iters, kmin=3, kmax=6, avoid=(), top=5):
        m.calls.append((iters, len(pool)))
        if m.fail: raise RuntimeError("anneal broke")
        best = {}
        for _ in range(iters):
            seq = [(rng.choice(pool), False) for _ in range(rng.randint(kmin, kmax))]; n = tuple(map(sum, zip(*(b.n for b, _ in seq)))); L = (1 - gain(seq)) * seams.length(seq)
            if sum(n) <= km and all(v <= w for v, w in zip(n, q)) and L <= Lmax and n not in avoid and (n not in best or pi @ n - L > best[n][0]): best[n] = (float(pi @ n) - L, seq)
        return sorted(best.values(), key=lambda t: -t[0])[:top]
    m.make_block, m.Seams, m.build, m.duals, m.anneal = make_block, Seams, build, duals, anneal; return m


@pytest.fixture
def chain_on(monkeypatch):
    def on(elite=3, **kw):
        m = stub_chain(**kw); monkeypatch.setitem(sys.modules, "server.chain", m); monkeypatch.setitem(PL.CFG, "chain", 1); monkeypatch.setitem(PL.CFG, "elite", elite); return m
    return on


def counts(p, job): return tuple(sum(len(i[3]) for i in job[1] if (i[0], i[1]) == (s, p.o.by_size[s][0]["id"])) // int(p.o.by_size[s][0]["quantity"]) for s in p.S)


def check_result(p, o, mode, lim):
    from server.validate import validate
    us = p.usable(); y = p.ilp(us); assert y; cap = (lim or {}).get("max_layers") or 100; res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items()):
        res["markers"].append({"marker_id": i + 1, "spreads": [min(cap, v - j) for j in range(0, v, cap)]}); res["placements"] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
    v = validate(json.load(open(HERE.parent / "data/228.json")), res, mode, lim or {}); assert v["ok"], v["errors"][:3]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("lim", LIMITS)
def test_chain_runs_within_limits_and_result_is_valid(chain_on, monkeypatch, mode, lim):
    m = chain_on(squeeze=.03); p, log = simulate(PL, monkeypatch, mode, lim)
    assert p.stats["chain"] > 0 and m.calls and "chain_errors" not in p.stats and "choose_errors" not in p.stats, (p.stats, p.last_err)
    ms = (lim or {}).get("max_sets") or p.km; tried = [counts(p, j) for j in log]
    assert all(1 <= sum(n) <= ms and all(v <= q for v, q in zip(n, p.q)) for n in tried)
    for c in p.cols.values(): assert len(c.elite) <= 3 and (not c.elite or c.elite[0][0] >= c.L)
    assert any(len(c.elite) > 1 for c in p.cols.values()); check_result(p, p.o, mode, lim)


def loaded(**kw):
    """A planner at 55 % of its time (no new mixes any more) in which every mix has been nested once."""
    p = PL.Planner(order(), "free", kw.pop("lim", None), budget=100, seed=0, **kw); r = random.Random(0)
    for n in p.cand:
        L, pl = shelves(p.items(n, ()), p.o.W, r); p.cols[n] = Column(n, core.length(to_placements(p.items(n, ()), pl)), (), pl, 1)
    p.t0 = time.time() - 55; return p


def picks(p, k=30):
    out = []
    for _ in range(k): kd, n, fl, warm, T = p.choose(); out.append(kd); assert T == pytest.approx(p.job_time(n), rel=1e-2) if kd == "chain" else True
    return out


def test_attractive_chain_is_chosen_and_repeats_are_penalised(chain_on):
    chain_on(squeeze=.05); p = loaded(); p.propose_chains(); assert p.chains, p.last_err
    first = picks(p, 10).count("chain"); assert first >= 5 and sum(p.chained.values()) == first
    for c in {c for c, *_ in p.chains}: p.chained[c] = 30     # tried again and again: the penalty outweighs the 5 %
    assert "chain" not in picks(p, 10)


def test_proposals_are_cached_until_something_changes(chain_on):
    m = chain_on(); p = loaded(); p.propose_chains(); p.propose_chains(); assert len(m.calls) == p.stats["chain_calls"] == 1
    p.chained[p.chains[0][0]] = 1; p.propose_chains(); assert len(m.calls) == 2                      # a chain was tried
    us = list(p.usable().values()); us[max(p.lp([c.n for c in us], [c.L for c in us])[1])].L *= .98; p.propose_chains(); assert len(m.calls) == 3      # the prices moved
    p.t0 -= 40; p.chained.clear(); p.propose_chains(); assert len(m.calls) == 3                       # too late for new chains


def test_chain_is_dropped_once_it_does_not_pay(chain_on, monkeypatch):
    chain_on(squeeze=0.0); monkeypatch.setattr(PL.Planner, "concat", lambda self, a, b: ((), {}))
    def share(g):
        p = loaded(); p.propose_chains(); assert p.chains
        for _ in range(10): p.learn_gain(g)
        out = 0
        for _ in range(40): out += picks(p, 1).count("chain"); p.chained.clear()        # without the penalty for repeats
        return out
    lo, hi = share(0.0), share(.02); assert hi >= 20 and lo <= 4, (lo, hi)


def test_proposals_that_no_longer_fit_are_skipped(chain_on):
    chain_on(squeeze=.05); p = loaded(lim={"max_length": 20000}); p.propose_chains(); assert p.chains
    p.chains = [(c, n, f, w, 20800.0) for c, n, f, w, _ in p.chains]; p.gain_m = p.gain_s = .001; assert "chain" not in picks(p, 10)
    p = loaded(); p.propose_chains(); p.km = 2; assert "chain" not in picks(p, 10)


def test_learning_lowers_and_raises_the_gain(chain_on):
    chain_on(); p = loaded(); assert (p.gain_m, p.gain_s) == (.007, .006); m = []
    for _ in range(8): p.learn_gain(0.0); m.append(p.gain_m)
    assert m == sorted(m, reverse=True) and m[-1] < .001 and p.gain_s < .0025
    for _ in range(30): p.learn_gain(.01)
    assert p.gain_m > .006


def test_failures_and_invalid_layouts_count_as_zero_gain(chain_on):
    chain_on(); p = loaded(); n = (1,) + (0,) * (len(p.S) - 1); W = p.o.W; it = p.items(n, ())
    a, b = sorted((shelves(it, W, random.Random(i)) for i in range(20)), key=lambda t: t[0])[::19]; warm = {"items": b[1]}; size = lambda pl: core.length(to_placements(it, pl))
    assert p.chain_gain(n, (), warm, None) == 0 and p.chain_gain(n, (), {"items": a[1]}, b) == 0
    assert p.chain_gain(n, (), warm, a) == pytest.approx(1 - size(a[1]) / size(b[1])) and size(a[1]) < size(b[1])
    assert p.chain_gain(n, (), warm, (1.0, [(i, r, 0.0, 0.0) for i, r, _, _ in a[1]])) == 0        # everything on one heap


def test_elites_differ_in_their_ends(chain_on):
    chain_on(); p = loaded(); n = p.cand[-1]; p.cols.clear()
    for i in range(12): p.accept(n, (), shelves(p.items(n, ()), p.o.W, random.Random(i))[1]); c = p.cols[n]; assert c.elite[0][:3] == (c.L, c.flips, c.placed)
    assert len(c.elite) == 3
    c = Column((1,)); e = lambda L, v: (L, (), [], np.full(10, v)); K = PL.Planner.keep_elite
    K(c, e(100, 0.0), 2); K(c, e(101, .05), 2); K(c, e(100.5, .001), 2); assert [x[0] for x in c.elite] == [100, 101]      # same ends, longer: useless
    K(c, e(99, .001), 2); assert [x[0] for x in c.elite] == [99, 101]
    K(c, e(98, .1), 2); assert [x[0] for x in c.elite] == [98, 99]


@pytest.mark.parametrize("kw", [{"squeeze": .03}, {"fail": True}])
def test_threads_finish_and_a_failing_anneal_kills_nobody(chain_on, monkeypatch, kw):
    m = chain_on(**kw); free = []
    class Run:
        err = ""
        def __init__(self, o, items, T, seed, *a): self.a = items, o.W, random.Random(seed)
        def run(self): time.sleep(.05); return shelves(*self.a)
        def stop(self): pass
    monkeypatch.setattr(PL, "MarkerRun", Run); p = PL.Planner(order(), "free", None, budget=6, seed=0, procs=4); a = m.anneal
    def anneal(*args, **k):                                  # the lock must be free while the annealing runs
        t = threading.Thread(target=lambda: free.append(p.lock.acquire(timeout=1) and (p.lock.release() or True))); t.start(); t.join(); return a(*args, **k)
    m.anneal = anneal; t = threading.Thread(target=p.run, daemon=True); t.start(); t.join(15)
    assert not t.is_alive() and free and all(free) and p.jobs > 20 and "choose_errors" not in p.stats and not p.chain_busy, (p.stats, p.last_err)
    if kw.get("fail"): assert p.stats["chain_errors"] == len(m.calls) and p.stats["chain"] == 0
    else: assert "chain_errors" not in p.stats, p.last_err
    check_result(p, p.o, "free", None)


# ---- diagnostics
def test_gap_brackets_the_rounding():
    p = loaded(); s = p.rng.bit_generator.state; g = p.gap(); assert p.rng.bit_generator.state == s
    assert g["lp"] <= g["ip"] * (1 + 1e-9) and g["rounding_pct"] == pytest.approx(100 * (g["ip"] / g["lp"] - 1))
    assert PL.Planner(order(), "free").gap() == {"lp": None, "ip": None, "rounding_pct": None}


# ---- the real server/chain.py
@pytest.mark.parametrize("mode", MODES)
def test_real_chain_module(monkeypatch, mode):
    if importlib.util.find_spec("server.chain") is None: pytest.skip("server/chain.py not there yet")
    monkeypatch.setitem(PL.CFG, "chain", 1); monkeypatch.setitem(PL.CFG, "elite", 3); lim = LIMITS[1] if mode == "per_set" else None
    p, log = simulate(PL, monkeypatch, mode, lim); assert p.stats["chain_calls"] and "chain_errors" not in p.stats and "choose_errors" not in p.stats, (p.stats, p.last_err)
    for cid, n, fl, warm, L in p.chains:                     # proposals are valid layouts of the length they claim
        pl = to_placements(p.items(n, fl), warm["items"]); assert max(core.max_overlap(pl, p.o.W)) <= PL.SAFE_OVERLAP and abs(core.length(pl) - L) < .5 and sum(n) <= p.km
    check_result(p, p.o, mode, lim)
