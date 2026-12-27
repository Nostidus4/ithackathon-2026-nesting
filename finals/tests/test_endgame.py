"""Endgame (issues #79, #99) and learned gains (#69), with the fake engine."""

import threading, time
from pathlib import Path
import pytest
from server import core, endgame, planner as PL
from server.core import Order

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
O = Order.parse(
    {
        "W": 1500,
        "order": {"S": 20, "M": 30},
        "pieces": [
            {"id": i, "size": s, "quantity": q, "vertices": RECT(w + 40 * (s == "M"), h)}
            for s in "SM"
            for i, w, h, q in (("body", 600, 400, 1), ("sleeve", 300, 200, 2))
        ],
    },
    "t",
)


def planner(monkeypatch, budget=6, procs=8, seconds="0.05", **kw):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py"))
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", seconds)
    monkeypatch.setattr(endgame, "MIN_SECONDS", 1.0)
    return PL.Planner(O, "free", {}, budget=budget, seed=0, procs=procs, **kw)


def spy(monkeypatch):
    seen = []
    Run = core.MarkerRun

    class Spy(Run):
        def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=0.5, warm=None, pinned=()):
            seen.append((workers, seconds, bool(warm), time.time()))
            super().__init__(o, items, seconds, seed, workers, explore_frac, warm, pinned)

    monkeypatch.setattr(endgame, "MarkerRun", Spy)
    return seen


def test_share_needs_time_and_cores(monkeypatch):
    p = planner(monkeypatch)
    monkeypatch.setattr(endgame, "MIN_SECONDS", 15.0)
    for budget, procs, want in ((128, 8, 0.38), (30, 8, 0.0), (300, 2, 0.0), (300, 4, 0.38)):
        p.budget, p.procs = budget, procs
        assert endgame.share(p, 0.38) == want


def test_chosen_markers_are_compressed_with_several_threads_inside_the_budget(monkeypatch):
    seen = spy(monkeypatch)
    p = planner(monkeypatch)
    t = time.time()
    p.run()
    assert p.ending and p.budget == 6 and time.time() - t < 7.5
    chosen = p.ilp(p.usable())
    assert len(seen) == p.stats["end"] >= len(chosen) and all(w == endgame.WORKERS and warm for w, _, warm, _ in seen)
    # the search has .62 of the 6 s and its workers stop when less than 1 s is left
    assert (
        min(s[3] for s in seen) - p.t0 > 0.62 * 6 - 1
        and sum(n * v for (n, *_), v in chosen.items()) == 20
        and not p.running
    )


@pytest.mark.parametrize("kw", [dict(end_share=0), dict(procs=2)])
def test_no_endgame(monkeypatch, kw):
    seen = spy(monkeypatch)
    p = planner(monkeypatch, budget=3, **kw)
    p.run()
    assert not seen and "end" not in p.stats and not p.ending


def test_errors_and_worse_layouts_keep_the_plan(monkeypatch):
    p = planner(monkeypatch, budget=3, end_share=0).run()
    before = {n: c.L for n, c in p.usable().items()}

    class Broken:
        def __init__(self, *a, **k):
            raise OSError("no engine")

    monkeypatch.setattr(endgame, "MarkerRun", Broken)
    assert endgame.run(p, 2) == 0 and "no engine" in p.last_err and {n: c.L for n, c in p.usable().items()} == before


def test_stop_ends_the_endgame(monkeypatch):
    p = planner(monkeypatch, budget=3, end_share=0).run()
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "30")
    t = threading.Thread(target=endgame.run, args=(p, 30), daemon=True)
    t.start()
    time.sleep(1)
    assert p.running
    p.stop()
    t.join(6)
    assert not t.is_alive()


def test_gains_are_learned_only_when_asked(monkeypatch):
    p = planner(monkeypatch)
    p.learn("merge", (1000.0, 1.0), 998.0)
    p.learn("merge", (1000.0, 1.0), None)
    p.learn("merge", (1000.0, 1.0), 2000.0)
    assert p.expected("merge") == (0.007, 0.006)
    monkeypatch.setitem(PL.CFG, "learn_gain", 1)
    assert p.expected("merge")[0] == pytest.approx((0.007 + 0.002 + 0 - 0.02) / 4)
    p.learn("cont", (1000.0, 0.5), 999.0)
    p.learn("cont", (1000.0, 0.5), 1005.0)
    assert p.expected("cont")[0] == pytest.approx((0.003 + 0.002 + 0) / 3)


def test_end_fill_uses_idle_lanes_and_keeps_the_deadline(monkeypatch):
    monkeypatch.setitem(PL.CFG, "end_fill", 1)
    monkeypatch.setattr(endgame, "MIN_ROUND", 1.0)
    seen = spy(monkeypatch)
    p = planner(monkeypatch, budget=6, end_share=0).run()
    n_layers = len(p.ilp(p.usable()))
    seen.clear()
    stats0 = p.stats.get("end", 0)
    t = time.time()
    endgame.run(p, 4)
    assert time.time() - t < 4.5 and not p.running
    assert len(seen) > n_layers and p.stats["end"] - stats0 == len(
        seen
    )  # second and third rounds ran: lanes that finished early were used
    assert all(s[1] <= 4 for s in seen)
    monkeypatch.setitem(PL.CFG, "end_fill", 0)
    seen.clear()
    endgame.run(p, 4)
    assert len(seen) == n_layers  # off: one round, as before
