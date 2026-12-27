"""server/endgame_replan.py: scheduling, deadline, stop and the no-worse guarantee without a solver; one short run with the real engine when ENGINE_BIN is set."""

import json, os, sys, threading, time
from pathlib import Path
import pytest
from conftest import FAKE_ENGINE, job_body, tiny_input
import server.endgame_replan as eg
from server import core
from server.core import Order, max_overlap, to_placements
from server.kinds import plan as plan_kind
from server.planner import CFG, Column, Planner
from server.runner import run_job
from server.validate import validate

REAL = os.environ.get("ENGINE_BIN")
DATA = Path(__file__).resolve().parents[1] / "data"


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def planner(qty, procs=8, lim=None, mode="free", prot=None, gap=20.0, mixes=()):
    """Rectangles 40 x 60 on a cloth of 100, so one per position along x: every marker is a row with `gap` mm of waste after each piece."""
    pieces = [{"id": "R1", "size": s, "quantity": 1, "vertices": rect(40, 60)} for s in qty]
    p = Planner(Order.parse({"W": 100, "order": qty, "pieces": pieces}, "t"), mode, lim, prot, budget=100, procs=procs)
    for n in mixes or p.singles:
        assert p.accept(n, tuple(v // 2 for v in n) if mode == "per_set" else (), row(p, n, gap))
    return p


def row(p, n, gap):
    out, x = [], 0.0
    for i, it in enumerate(p.items(n, tuple(v // 2 for v in n) if p.mode == "per_set" else ())):
        for _ in it.slots:
            turned = it.angles[0] == 180.0
            out.append((i, it.angles[0], x + 40.0 * turned, 60.0 * turned))
            x += 40.0 + gap
    return out


class FakeRun:
    """MarkerRun without a process: takes its time (or until stop()) and returns the warm layout with every gap halved."""

    log = []
    result = staticmethod(lambda warm: halve(warm))
    early = None

    def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=0.5, warm=None):
        self.T, self.workers, self.seed, self.warm = seconds, workers, seed, warm
        self.key = len(warm["items"])
        self.halt = threading.Event()
        self.stopped = False
        self.err = ""
        FakeRun.log.append(self)

    def run(self):
        self.start = time.time()
        self.halt.wait(self.T if FakeRun.early is None else FakeRun.early)
        self.stop_t = time.time()
        return FakeRun.result(self.warm)

    def stop(self):
        self.stopped = True
        self.halt.set()


def halve(warm):
    its = sorted(warm["items"], key=lambda t: t[2] - 40.0 * (t[1] == 180))
    out, x = [], 0.0
    prev = None
    for i, r, tx, ty in its:
        left = tx - 40.0 * (r == 180)
        x = 0.0 if prev is None else x + 40.0 + max(0.0, left - prev - 40.0) / 2
        prev = left
        out.append((i, r, x + 40.0 * (r == 180), ty))
    return max(t[2] for t in out) + 40.0, out


@pytest.fixture
def fake_run(monkeypatch):
    FakeRun.log = []
    FakeRun.early = None
    FakeRun.result = staticmethod(halve)
    monkeypatch.setattr(eg, "MarkerRun", FakeRun)
    monkeypatch.setattr(eg, "MIN_RUN", 0.2)
    monkeypatch.setattr(eg, "MARGIN", 0.1)
    return FakeRun


def check(p, log, t0, seconds):
    """Never past the deadline, never more threads than procs, layouts still valid."""
    assert max(r.stop_t for r in log) <= t0 + seconds + 0.1 and not p.running
    for r in log:
        assert sum(q.workers for q in log if q.start <= r.start < q.stop_t) <= p.procs
    for n, c in p.usable().items():
        assert max(max_overlap(to_placements(p.items(n, c.flips), c.placed), p.o.W)) <= 0.006


@pytest.mark.parametrize("procs,threads", [(1, [1]), (3, [3]), (4, [4]), (6, [6]), (8, [4, 4]), (11, [5, 6])])
def test_all_threads_are_used_and_never_more(fake_run, procs, threads):
    p = planner({"S": 3, "M": 3}, procs, mixes=[(3, 0), (0, 3)])
    t = time.time()
    eg.endgame(p, 1.0, 4)
    assert sorted(r.workers for r in fake_run.log[: len(threads)]) == threads
    check(p, fake_run.log, t, 1.0)


def test_a_single_marker_gets_every_thread(fake_run):
    p = planner({"S": 3}, 8, mixes=[(3,)])
    eg.endgame(p, 0.8, 4)
    assert [r.workers for r in fake_run.log] == [8]


def test_heavy_markers_first_with_time_by_fabric_and_no_idle_lane(fake_run):
    qty = {"S": 16, "M": 8, "L": 4, "XL": 2}
    mix = [(2, 0, 0, 0), (0, 2, 0, 0), (0, 0, 2, 0), (0, 0, 0, 2)]
    p = planner(qty, 8, mixes=mix)
    t = time.time()
    saved = eg.endgame(p, 5.0, 4)
    log = fake_run.log
    check(p, log, t, 5.0)
    order = [n for n, r in sorted(((r.start, r.T) for r in log))]
    assert len(log) >= 4 and order == sorted(order)
    w = [x**0.7 for x in (8, 4, 2, 1)]
    first = [r.T for r in log[:2]]  # layers 8 : 4 : 2 : 1, lengths equal
    assert first[0] == pytest.approx(min(4.9, 9.8 * w[0] / sum(w)), abs=0.1) and first[1] == pytest.approx(
        (9.8 - first[0]) * w[1] / sum(w[1:]), abs=0.1
    )
    used = sum(r.stop_t - r.start for r in log)
    assert used > 0.9 * 2 * 5.0  # both lanes busy to the end
    assert (
        saved > 0
        and p.stats["endgame_runs"] == len(log)
        and p.stats["endgame_saved_pct"] == pytest.approx(saved, abs=1e-3)
        and p.stats["endgame_s"] <= 5.1
    )


def test_light_markers_are_skipped_and_the_heaviest_continues(fake_run):
    p = planner({"S": 400, "M": 1}, 4, mixes=[(4, 0), (0, 1)])
    t = time.time()
    eg.endgame(p, 1.0, 4)
    check(p, fake_run.log, t, 1.0)
    assert {r.key for r in fake_run.log} == {4}


def test_a_better_plan_is_used_at_once(fake_run):
    """(3, 0) and (0, 3) are the plan; when they shrink past the others nothing else may be cut, and the reported saving matches a fresh solution."""
    p = planner({"S": 6, "M": 6}, 4, mixes=[(1, 0), (0, 1), (3, 0), (0, 3)], gap=0.0)
    p.cols[(1, 1)] = Column((1, 1))
    p.accept((1, 1), (), row(p, (1, 1), 10.0))
    before = p.ilp(p.usable())
    f0 = sum(p.cols[n].L * v for n, v in before.items())
    fake_run.result = staticmethod(lambda warm: (0, [(0, 0.0, 0.0, 0.0), (0, 0.0, 40.0, 0.0), (0, 0.0, 80.0, 0.0)]))
    saved = eg.endgame(p, 1.0, 4)
    f1 = sum(p.cols[n].L * v for n, v in p.ilp(p.usable()).items())
    assert f1 <= f0 + 1e-6 and saved == pytest.approx(100 * (1 - f1 / f0), abs=1e-6)


def test_plan_switches_to_a_marker_that_became_shorter(fake_run):
    p = planner({"S": 4}, 4, mixes=[(1,), (2,)], gap=30.0)
    p.accept((4,), (), row(p, (4,), 30.0))
    e = eg._Endgame(p, 5, 4, None)
    e.plan = {(1,): 4}
    e.fabric = e.cloth(e.plan)
    p.accept((4,), (), row(p, (4,), 0.0))
    e.improved((4,))
    assert e.fabric <= 160.0 + 1e-6
    p.cols[(4,)].L = 150.0
    e.improved((4,))
    assert e.plan == {(4,): 1} and e.fabric == 150.0


@pytest.mark.parametrize(
    "bad",
    [
        None,
        (1.0, [(0, 0.0, 0.0, 0.0), (0, 0.0, 1.0, 0.0), (0, 0.0, 2.0, 0.0)]),
        (1.0, [(9, 0.0, 0.0, 0.0)]),
        (500.0, [(0, 0.0, 90.0 * k, 0.0) for k in range(3)]),
    ],
)
def test_crash_invalid_or_longer_layout_leaves_the_plan(fake_run, bad):
    """No layout, overlapping, unreadable (raises in accept), longer: the columns stay, and a crashing engine is not started again and again."""
    fake_run.early = 0.0
    fake_run.result = staticmethod(lambda warm: bad)
    p = planner({"S": 3, "M": 3}, 8, mixes=[(3, 0), (0, 3)])
    old = {n: (c.L, list(c.placed)) for n, c in p.cols.items()}
    t = time.time()
    assert (
        eg.endgame(p, 3.0, 4) == 0
        and time.time() - t < 1.0
        and len(fake_run.log) <= 4
        and {n: (c.L, list(c.placed)) for n, c in p.cols.items()} == old
        and not p.running
    )


def test_stop_works_at_once_and_keeps_what_was_found(fake_run):
    p = planner({"S": 3, "M": 3}, 8, mixes=[(3, 0), (0, 3)])
    threading.Timer(0.4, p.stop).start()
    t = time.time()
    saved = eg.endgame(p, 30.0, 4)
    assert (
        time.time() - t < 1.0
        and saved > 0
        and len(fake_run.log) == 2
        and all(r.stopped for r in fake_run.log)
        and not p.running
    )
    n = len(fake_run.log)
    assert eg.endgame(p, 5.0, 4) == 0 and len(fake_run.log) == n  # a stopped planner starts nothing


def test_too_short_or_empty_does_nothing(fake_run):
    p = planner({"S": 3}, 4)
    eg.endgame(p, 0.1, 4)
    eg.endgame(p, -2.0, 4)
    p.cols.clear()
    eg.endgame(p, 5.0, 4)
    assert not fake_run.log and p.stats["endgame_runs"] == 0 and not eg.worthwhile(0.0)


@pytest.mark.parametrize("mode,prot", [("one_way", None), ("per_set", None), ("free", {("S", "R1"): 180})])
def test_modes_fixed_turns_and_limits_stay_valid(fake_run, mode, prot):
    p = planner({"S": 4, "M": 4}, 8, {"max_length": 230.0, "max_sets": 4}, mode, prot, mixes=[(4, 0), (0, 4)])
    p.accept((2, 2), (1, 1) if mode == "per_set" else (), row(p, (2, 2), 90.0))
    assert set(p.usable()) == {(4, 0), (0, 4)}  # (2, 2) is too long for the table
    flips = {n: c.flips for n, c in p.cols.items()}
    assert eg.endgame(p, 1.0, 4) > 0
    y = p.ilp(p.usable())
    assert (
        p.cols[(2, 2)].runs == 0
        and all(p.cols[n].L <= 230.0 and sum(n) <= 4 for n in y)
        and {n: c.flips for n, c in p.cols.items()} == flips
    )
    for n in y:
        assert all(int(r) in p.items(n, p.cols[n].flips)[i].angles for i, r, *_ in p.cols[n].placed)


# ---- with engine processes
def script(tmp_path, body):
    f = tmp_path / "engine.py"
    f.write_text("#!/usr/bin/env python3\n" + body)
    f.chmod(0o755)
    return str(f)


def test_an_engine_that_ignores_its_time_is_killed_at_the_deadline(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "ENGINE", script(tmp_path, "import time\ntime.sleep(60)\n"))
    p = planner({"S": 3, "M": 3}, 8, mixes=[(3, 0), (0, 3)])
    t = time.time()
    assert eg.endgame(p, 3.0, 4) == 0 and 2.0 < time.time() - t < 3.5 and not p.running


def test_a_crashing_engine_process_is_reported_once(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "ENGINE", script(tmp_path, "import sys\nsys.exit('boom')\n"))
    p = planner({"S": 3}, 4, mixes=[(3,)])
    t = time.time()
    assert eg.endgame(p, 5.0, 4) == 0 and time.time() - t < 3 and p.stats["endgame_runs"] == 1 and "boom" in p.last_err


def test_planner_uses_it_when_asked(monkeypatch):
    from server import endgame, planner as PL

    monkeypatch.setitem(CFG, "end_replan", 1)
    monkeypatch.setattr(core, "ENGINE", FAKE_ENGINE)
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setattr(endgame, "MIN_SECONDS", 1.0)
    monkeypatch.setattr(eg, "MIN_RUN", 0.3)
    p = PL.Planner(Order.parse(tiny_input({"S": 20, "M": 12}), "t"), budget=8, procs=8)
    t = time.time()
    p.run()
    assert p.stats["endgame_runs"] > 0 and "end" not in p.stats and p.budget == 8 and time.time() - t < 8.5


@pytest.mark.skipif(not REAL or REAL == FAKE_ENGINE, reason="set ENGINE_BIN to the real engine")
def test_real_engine_shortens_a_plan(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", REAL)
    raw = json.loads((DATA / "44720.json").read_text(encoding="utf8"))
    o = Order.parse(raw, "44720")
    p = Planner(o, budget=12, procs=2, end_share=0).run()
    y = p.ilp(p.usable())
    f0 = sum(p.cols[n].L * v for n, v in y.items())
    t = time.time()
    saved = eg.endgame(p, 8.0, 2)
    assert time.time() - t < 8.5 and saved > 0
    y = p.ilp(p.usable())
    assert sum(p.cols[n].L * v for n, v in y.items()) == pytest.approx(f0 * (1 - saved / 100), rel=1e-6)
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]})
        res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    assert validate(raw, res, "free", {})["ok"]
