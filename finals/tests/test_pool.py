"""Independent searches inside one budget (server/pool.py) with a stub in place of the engine: seconds are real, layouts are made up."""

import os
import random
import sys
import threading
import time

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from conftest import tiny_input  # noqa: E402
import server.planner as pl  # noqa: E402
import server.pool as pool  # noqa: E402
from server.core import Order  # noqa: E402
from server.planner import Column, Infeasible, Model, Planner  # noqa: E402

LOG, LOCK = [], threading.Lock()


class Stub:
    """Lays the pieces in one row with a random gap that shrinks with every call on a warm start; returns after its time or at stop()."""

    fail = staticmethod(lambda seed: False)
    speed = 1.0

    def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=0.5, warm=None, pinned=()):
        self.items, self.T, self.seed, self.warm, self.err = items, seconds, seed, warm, "stub"
        self.event = threading.Event()
        self.late = self.stopped = False

    def run(self):
        t = time.time()
        self.event.wait(self.T * self.speed)
        with LOCK:
            LOG.append(
                (
                    self.seed,
                    tuple((i.size, i.piece["id"], len(i.slots)) for i in self.items),
                    self.warm is None,
                    t,
                    time.time(),
                )
            )
        if self.fail(self.seed):
            self.err = ""
            return None  # no layout in time, as opposed to an engine error (Planner.diagnose)
        gap = 20 * random.Random(self.seed).random()
        x, out = 0.0, []
        for i, it in enumerate(self.items):
            w = max(v[0] for v in it.piece["vertices"])
            for _ in it.slots:
                turned = it.angles[0] == 180
                out.append(
                    (
                        i,
                        it.angles[0],
                        x + (w if turned else 0),
                        max(v[1] for v in it.piece["vertices"]) if turned else 0.0,
                    )
                )
                x += w + gap
        return x, out

    def stop(self):
        self.event.set()


@pytest.fixture(autouse=True)
def stub(monkeypatch):
    LOG.clear()
    monkeypatch.setattr(pl, "MarkerRun", Stub)
    monkeypatch.setattr(Stub, "fail", staticmethod(lambda seed: False))
    monkeypatch.setattr(
        Stub, "speed", 0.1
    )  # the planner stretches the last job of a lane to the end; answering early leaves room for more jobs
    monkeypatch.setattr(pool, "jobs_needed", lambda p: 0)  # the tests are far too short for real searches
    real = Planner.job_time
    monkeypatch.setattr(Planner, "job_time", lambda self, n: min(0.25, real(self, n)))


class FakeJob:
    def __init__(self):
        self.said = []

    def say(self, m):
        self.said.append(m)


def planner(budget=5.0, procs=4, lim=None, mode="free", on_update=None, qty=None):
    return Planner(
        Order.parse(tiny_input(qty or {"S": 20, "M": 30}), "t"),
        mode,
        lim,
        budget=budget,
        procs=procs,
        on_update=on_update,
    )


@pytest.fixture
def spy(monkeypatch):
    """The searches and common parts created during the test."""
    made = []
    init = pool.Search.__init__

    def wrapped(self, *a, **k):
        init(self, *a, **k)
        made.append(self)

    monkeypatch.setattr(pool.Search, "__init__", wrapped)
    return made


@pytest.mark.parametrize("mode", ["one_way", "per_set", "free"])
def test_union_has_the_best_layout_of_every_search_and_ends_in_time(spy, mode):
    seen = []
    p = planner(mode=mode, on_update=lambda q, kd, n, u: seen.append((q, u, q.elapsed() / q.budget)))
    t = time.time()
    assert pool.pooled_run(p, 2) is p
    took = time.time() - t
    a, b, common = spy
    assert took < 5.5 and isinstance(common, pool.Common) and common.cols is p.cols
    for s in (a, b):
        assert s.jobs > s.first and s.cols
        for n, c in s.cols.items():
            assert p.cols[n].L <= c.L + 1e-6
    for n, c in p.usable().items():  # length, layout and turned sets belong together
        x = pl.to_placements(p.items(n, c.flips), c.placed)
        assert max(v[0] for q in x for v in q["vertices"]) == pytest.approx(c.L)
    y = p.ilp(p.usable())
    assert [sum(n[i] * v for n, v in y.items()) for i in range(2)] == list(p.q)
    assert p.jobs == len(LOG) == sum(p.stats[k] for k in ("fresh", "merge", "cont")) and p.stats["merge"] > 0
    assert (
        all(q is p for q, *_ in seen)
        and [u for _, u, _ in seen] == sorted(u for _, u, _ in seen)
        and [f for *_, f in seen] == sorted(f for *_, f in seen)
    )
    assert (
        not p.running and p.worker.__func__ is Planner.worker
    )  # nothing of the pool is left on the planner for the endgame


def test_no_fresh_marker_in_the_common_part_and_no_engine_seed_twice(spy):
    p = planner()
    pool.pooled_run(p, 3)
    assert spy[-1].stats["fresh"] == 0 and spy[-1].stats["merge"] + spy[-1].stats["cont"] > 0
    fresh = [(seed, items) for seed, items, is_fresh, *_ in LOG if is_fresh]
    assert len(set(fresh)) == len(fresh) and len({s for s, *_ in LOG}) == len(LOG)
    assert all((0, 1) in s.cols for s in spy[:3])  # the same mix was nested by all three


def test_engine_that_uses_all_its_time_stays_inside_the_budget(monkeypatch):
    monkeypatch.setattr(Stub, "speed", 1.0)
    p = planner(budget=4.0)
    t = time.time()
    pool.pooled_run(p, 2)
    assert time.time() - t < 4.3 and max(e for *_, e in LOG) - p.t0 < 4.0


def test_job_number_ranges_do_not_meet():
    p = planner()
    for k in (2, 4, 32):
        r = pool.SEEDS // (k + 1)
        jid = np.arange(k + 1)[:, None] * r + np.arange(1, 2000)
        assert r >= 2000 and len(np.unique(jid * 7919 % pool.SEEDS)) == jid.size


def test_stop_reaches_every_search_at_once(spy, monkeypatch):
    monkeypatch.setattr(Planner, "job_time", lambda self, n: 30.0)
    p = planner(budget=60.0)
    threading.Timer(1.0, p.stop).start()
    t = time.time()
    pool.pooled_run(p, 2)
    assert time.time() - t < 3 and spy[-1].jobs == spy[-1].first and len(p.usable()) >= 2


def test_stop_between_choice_and_registration():
    p = planner()
    p.origin = {}
    s = pool.Search(p, 3, 2, 1, 100)
    p.stop()
    run = Stub(p.o, [], 1)
    s.running[101] = (run, (1, 0))
    assert run.event.is_set() and s.stop_flag
    s.running.pop(101)
    assert not p.running


def test_one_search_without_layouts_is_fine_when_the_union_reaches_the_order(spy, monkeypatch):
    r = pool.SEEDS // 3
    bad = {j * 7919 % pool.SEEDS for j in range(r, 2 * r)}
    monkeypatch.setattr(Stub, "fail", staticmethod(lambda seed: seed in bad))
    p = planner()
    pool.pooled_run(p, 2)
    assert not spy[1].usable() and spy[0].usable() and p.usable() and p.ilp(p.usable())


def test_all_searches_fail_gives_the_usual_message(monkeypatch):
    monkeypatch.setattr(Stub, "fail", staticmethod(lambda seed: True))
    p = planner(budget=3.0)
    with pytest.raises(Infeasible, match="Không tìm được sơ đồ hợp lệ"):
        pool.pooled_run(p, 2)
    assert p.worker.__func__ is Planner.worker


def test_precheck_runs_once_and_before_the_engine(monkeypatch):
    calls = []
    real = Planner.precheck
    monkeypatch.setattr(Planner, "precheck", lambda self: (calls.append(self), real(self)))
    p = planner(lim={"max_length": 50})
    with pytest.raises(Infeasible):
        pool.pooled_run(p, 2)
    assert calls == [p] and not LOG


def test_limits_hold_for_all_searches(spy):
    p = planner(lim={"max_sets": 2, "max_length": 900})
    pool.pooled_run(p, 2)
    assert all(sum(n) <= 2 for n in p.cols) and all(s.lim == p.lim and s.km == p.km and s.cand is p.cand for s in spy)


def test_a_dead_lane_does_not_block_the_others(monkeypatch):
    real = pool.Search.improved
    dead = []

    def once(self, kd, n):
        if not dead and not isinstance(self, pool.Common):
            dead.append(1)
            raise RuntimeError("lost lane")
        real(self, kd, n)

    monkeypatch.setattr(pool.Search, "improved", once)
    p = planner()
    t = time.time()
    pool.pooled_run(p, 2)
    assert time.time() - t < 6 and dead and p.usable()


def test_one_search_is_the_plain_run(monkeypatch):
    called = []
    monkeypatch.setattr(Planner, "run", lambda self: called.append((self, "worker" in self.__dict__)) or self)
    for k in (0, 1):
        p = planner()
        state = p.r.getstate()
        assert pool.pooled_run(p, k) is p and called.pop() == (p, False) and p.r.getstate() == state


def test_too_few_jobs_fall_back_to_fewer_searches(monkeypatch):
    monkeypatch.undo()
    got = []
    monkeypatch.setattr(Planner, "run", lambda self: got.append("worker" in self.__dict__) or self)
    qty = {"S": 20, "M": 20, "L": 20, "XL": 20}
    job = FakeJob()
    p = planner(budget=10, procs=4, qty=qty)
    assert pool.pooled_run(p, 4, job) is p and got == [False] and "một lượt tìm chung" in job.said[0]
    p = planner(budget=280, procs=1, qty=qty)
    pool.pooled_run(p, 4)
    assert got == [False, False]
    for budget in (150, 280):
        assert pool.jobs_per_search(planner(budget=budget, procs=8, qty=qty), 2) == pytest.approx(
            pool.jobs_per_search(planner(budget=280, procs=8, qty=qty), 2)
        )


def test_gather_adds_observations_and_keeps_the_history_of_the_winner():
    p = planner()
    p.origin = {}
    one = Model(2)
    ss = [pool.Search(p, 3, 2, i, i * 100) for i in range(2)]
    A, B, C = (1, 0), (0, 1), (1, 1)
    for i, s in enumerate(ss):
        for n, u in ((A, 0.8 + 0.01 * i), (B, 0.82)):
            s.model.add(n, 0.5, u)
            one.add(n, 0.5, u)
        for g in (0.004 * (i + 1), 0.001):
            s.belief["merge"].add(g)
        for n, L in ((A, 100 - i), (B, 90 + i), (C, 180 + i)):
            s.cols[n] = Column(n, L, (), [(0, 0, 0, 0)], runs=i + 1, seconds=10.0 * (i + 1))
            s.improved("fresh", n)
        s.merged = {(B, C): 2 + i, (A, B): 5}
    whole = Planner(p.o, budget=5).belief["merge"]
    for g in (0.004, 0.001, 0.008, 0.001):
        whole.add(g)
    pool.gather(p, ss)
    assert np.allclose(p.model.P, one.P) and np.allclose(p.model.b, one.b)
    assert (p.cols[A].L, p.cols[A].runs, p.cols[A].seconds) == (99, 3, 20.0) and (
        p.cols[B].L,
        p.cols[B].runs,
        p.cols[B].seconds,
    ) == (90, 3, 10.0)
    assert p.merged == {(B, C): 2}  # A is from the other search: A + B was never tried with these layouts
    g = p.belief["merge"]
    assert (g.k, g.count) == (whole.k, 4) and np.allclose((g.m, g.a, g.b), (whole.m, whole.a, whole.b))
