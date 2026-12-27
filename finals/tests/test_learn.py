"""CFG["learn_gain"]: gains of merge and cont jobs learned during the run (no solver is started).

The comparison with main needs its planner.py: from git, or from the file named by PLANNER_REF (a worktree made on Windows has no usable git in WSL)."""

import heapq
import importlib.util
import json
import os
import subprocess
import sys
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import server.planner as pl  # noqa: E402
from server.core import Order  # noqa: E402
from server.planner import Column, Gain, Planner  # noqa: E402

MAIN = "3b74b28"  # last commit before learn_gain = 2


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def order(qty):
    return Order.parse(
        {
            "W": 100,
            "order": qty,
            "pieces": [
                {"id": "R1", "size": s, "quantity": 1, "vertices": rect(40 + 2 * i, 30)}
                for i, s in enumerate(["S", "M", "L", "XL"])
            ],
        },
        "t",
    )


@pytest.fixture
def learn(monkeypatch):
    return lambda v: monkeypatch.setitem(pl.CFG, "learn_gain", v)


def simulate(mod, o, seed, limits=None, procs=4, budget=300.0, gain=(0.004, 0.003), mode="free"):
    """The real choose() with a stub engine and a virtual clock. Returns the planner and the list of decisions."""

    class Sim(mod.Planner):
        vt = 0.0

        def elapsed(self):
            return self.vt

        def items(self, n, flips):
            return None

        def shifted(self, c, dx=0.01):
            return []

        def concat(self, a, b):
            return self.rand_flips(tuple(x + y for x, y in zip(a.n, b.n))), {"base": a.L + b.L}

        def ip(self, ns, L, limit=30.0, gap=5e-4):
            return super().ip(ns, L, limit, gap)  # a busy machine must not change the answer

    p = Sim(o, mode, limits, budget=budget, procs=procs, seed=seed)
    g = np.random.default_rng(seed + 1)
    q, log = [], []

    def start():
        if p.left() < 1:
            return
        kd, n, fl, warm, T = p.choose()
        T = min(T, max(1.0, p.left() - 0.3))
        p.jobs += 1
        p.stats[kd] += 1
        p.running[p.jobs] = (None, n)
        log.append((kd, n, fl, round(T, 9)))
        base = warm["base"] if kd == "merge" else p.cols[n].L if kd == "cont" else None
        heapq.heappush(q, (p.vt + T, p.jobs, kd, n, T, base, getattr(p, "expect", None)))

    for _ in range(procs):
        start()
    while q:
        p.vt, jid, kd, n, T, base, bet = heapq.heappop(q)
        p.running.pop(jid)
        if kd == "fresh":
            L = float(p.A @ n) / o.W / (0.88 - 0.05 / sum(n) ** 2 + g.normal(0, 0.005))
            p.model.add(n, T / float(p.pc @ n), p.util(n, L))
        else:
            x = max(0.0, g.normal(*gain))
            L = base * (1 - x)
            if mod.CFG.get("learn_gain") == 2:
                assert bet[0] == pytest.approx(base) and 0 < bet[1] <= 1
                p.believe(kd, x, bet[1])
        c = p.cols.setdefault(n, mod.Column(n))
        c.runs += 1
        c.seconds += T
        if L < c.L - 1e-6:
            c.L, c.placed = L, [1]
        start()
    return p, log


# ---- learn = 0 is main
def main_planner():
    path = os.environ.get("PLANNER_REF")
    if path:
        src = open(path, encoding="utf8").read()
    else:
        r = subprocess.run(["git", "show", f"{MAIN}:finals/server/planner.py"], cwd=HERE, capture_output=True)
        if r.returncode:
            pytest.skip("planner.py of main not available (no git history); set PLANNER_REF")
        src = r.stdout.decode("utf8")
    spec = importlib.util.spec_from_loader("server.planner_main", loader=None)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    exec(compile(src, "planner_main", "exec"), m.__dict__)
    return m


@pytest.mark.parametrize(
    "name,limits,mode",
    [("228", None, "free"), ("44720", None, "per_set"), ("Z80252", {"max_length": 4000, "max_sets": 4}, "free")],
)
@pytest.mark.parametrize("seed", [0, 1])
def test_learn_0_takes_the_same_decisions_as_main(learn, name, limits, mode, seed):
    m = main_planner()
    assert not hasattr(m, "Gain")
    learn(0)
    o = Order.parse(json.load(open(os.path.join(HERE, "..", "data", f"{name}.json"), encoding="utf8")), name)
    p, a = simulate(pl, o, seed, limits, mode=mode)
    r, b = simulate(m, o, seed, limits, mode=mode)
    assert (
        a == b
        and len(a) > 20
        and p.stats == r.stats
        and p.rng.random() == r.rng.random()
        and p.r.random() == r.r.random()
    )
    if not limits:
        assert p.stats["merge"] > 3


# ---- posterior
def test_posterior_update_matches_the_formulas_and_order_does_not_matter():
    g = Gain(0.007, 0.006, 3.0)
    assert g.scatter() == pytest.approx(0.006)
    g.add(0.001)
    assert g.m == pytest.approx((3 * 0.007 + 0.001) / 4) and (g.k, g.a, g.count) == (4, 3.0, 1)
    assert g.b == pytest.approx(0.006**2 * 1.5 + 0.5 * 3 / 4 * 0.006**2)
    xs = [(0.001, 1.0), (0.02, 0.3), (0.0, 0.7)]
    a, b = Gain(0.003, 0.003, 3.0), Gain(0.003, 0.003, 3.0)
    for x in xs:
        a.add(*x)
    for x in xs[::-1]:
        b.add(*x)
    assert (a.m, a.k, a.a) == pytest.approx((b.m, b.k, b.a)) and a.b == pytest.approx(b.b)


@pytest.mark.parametrize("mean,sd", [(0.0015, 0.001), (0.0045, 0.004), (0.015, 0.005)])
def test_belief_converges_to_the_true_gain(mean, sd):
    r = np.random.default_rng(0)
    g = Gain(0.007, 0.006, 3.0)
    for x in r.normal(mean, sd, 4000):
        g.add(x)
    assert g.m == pytest.approx(mean, abs=4 * sd / 63 + 1e-5) and g.scatter() == pytest.approx(sd, rel=0.15)
    d = np.array([g.draw(r)[0] for _ in range(500)])
    assert d.mean() == pytest.approx(g.m, abs=1e-4) and d.std() < sd / 10


def test_cont_gains_are_corrected_for_the_decay():
    p = Planner(order({"S": 5}), budget=10)
    r = np.random.default_rng(0)
    for w in r.uniform(0.1, 1, 500):
        p.believe("cont", 0.004 * w, w)
    assert (
        p.belief["cont"].m == pytest.approx(0.004, abs=1e-4)
        and p.stats["gain_cont_n"] == 500
        and p.belief["merge"].count == 0
    )
    assert Planner(order({"S": 5}), budget=10).belief["cont"].count == 0  # nothing is carried over to another planner


def test_a_result_longer_than_its_base_counts_as_zero():
    a, b = (Planner(order({"S": 5}), budget=10) for _ in range(2))
    a.believe("merge", -0.2, 1.0)
    b.believe("merge", 0.0, 1.0)
    assert a.belief["merge"].m == b.belief["merge"].m > 0


def test_spread_that_enters_the_draws(learn):
    p = Planner(order({"S": 5}), budget=10)
    learn(2)
    p.draw_law()
    (m, s) = p.expected("merge")
    assert p.expected("merge") == (m, s) and 0 < s < 0.003  # the same for every pair of one decision
    p.draw_law()
    assert p.expected("merge")[0] != m


# ---- realised gain from exact geometry
def test_realised_gain():
    p = Planner(order({"S": 5}), budget=10)
    n = (2,)
    side = [(0, 0.0, 0.0, 0.0), (0, 0.0, 40.0, 0.0)]
    stack = [(0, 0.0, 3.0, 0.0), (0, 0.0, 3.0, 30.0)]
    assert p.realised(n, (), (99.0, stack), True, 50.0) == pytest.approx(
        0.2
    )  # 40 mm by geometry; the engine's own width is not used
    assert p.realised(n, (), (1.0, stack), False, 50.0) == pytest.approx(
        0.2
    )  # valid, but another job found a shorter one meanwhile
    assert p.realised(n, (), (80.0, side), True, 80.0) == 0 and p.realised(n, (), (80.0, side), False, 70.0) == 0
    assert p.realised(n, (), (40.0, [(0, 0.0, 0.0, 0.0), (0, 0.0, 10.0, 0.0)]), False, 80.0) == 0  # overlap
    assert p.realised(n, (), None, False, 80.0) == 0


# ---- whole loop
@pytest.mark.parametrize("v", [2])
@pytest.mark.parametrize(
    "qty,limits",
    [
        ({"S": 105}, None),
        ({"S": 1}, None),
        ({"S": 2, "XL": 1}, None),
        ({"S": 40, "M": 60, "L": 30, "XL": 20}, {"max_length": 40, "max_sets": 3, "max_layers": 10}),
        ({"S": 40, "M": 60, "L": 30, "XL": 20}, {"max_sets": 1}),
    ],
)
def test_no_crash_on_small_orders_and_limits(learn, v, qty, limits):
    learn(v)
    p, log = simulate(pl, order(qty), 0, limits, budget=60.0)
    assert (
        log and p.stats.get("gain_merge_n", 0) == p.stats["merge"] and p.stats.get("gain_cont_n", 0) == p.stats["cont"]
    )


@pytest.mark.parametrize("true", [0.001, 0.012])
def test_belief_follows_the_run(learn, true):
    learn(2)
    p, _ = simulate(pl, order({"S": 300, "M": 500, "L": 400, "XL": 200}), 0, gain=(true, 0.0005), procs=8)
    assert p.stats["merge"] >= 8 and abs(p.belief["merge"].m - true) < abs(0.007 - true) / 2


@pytest.mark.parametrize("v", [0, 2])
def test_worker_feeds_every_finished_job_back(learn, monkeypatch, v):
    """Real threads and geometry; the stub engine puts pieces in three rows, a warm start comes back unchanged."""

    class Run:
        err = ""

        def __init__(self, o, items, T, seed, workers, frac, warm):
            self.items, self.warm = items, warm

        def stop(self):
            pass

        def run(self):
            time.sleep(0.02)
            if self.warm:
                return self.warm["strip_width"], self.warm["items"]
            ids = [i for i, it in enumerate(self.items) for _ in it.slots]
            return 46.0 * ((len(ids) + 2) // 3), [(i, 0.0, 46.0 * (k // 3), 30.0 * (k % 3)) for k, i in enumerate(ids)]

    monkeypatch.setattr(pl, "MarkerRun", Run)
    learn(v)
    p = Planner(order({"S": 30, "M": 50, "L": 40, "XL": 20}), budget=4.0, procs=3)
    p.run()
    s = p.stats
    assert s["merge"] and "choose_errors" not in s
    if v:
        assert s["gain_merge_n"] == s["merge"] and s.get("gain_cont_n", 0) == s["cont"] and 0 < s["gain_merge"] < 0.004
    else:
        assert set(s) == {"fresh", "merge", "cont"}
