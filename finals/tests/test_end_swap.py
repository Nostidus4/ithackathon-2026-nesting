"""Endgame with size swaps (server/end_swap.py, issue #123), with the fake engine."""
import threading, time
from pathlib import Path
import numpy as np
import pytest
from server import core, end_swap as ES, endgame, planner as PL
from server.core import Order

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
def order(odd=False): return Order.parse({"W": 1500, "order": {"S": 20, "M": 30, "L": 12}, "pieces": [{"id": i + ("x" if odd and s == "L" else ""), "size": s, "quantity": q, "vertices": RECT(w + 40 * k, h)}
                 for k, s in enumerate("SML") for i, w, h, q in (("body", 600, 400, 1), ("sleeve", 300, 200, 2))]}, "t")


def planner(mp, mode="free", limits=None, budget=4, procs=8, seconds="0.05", o=None, **kw):
    mp.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); mp.setenv("FAKE_ENGINE_SECONDS", seconds); mp.setattr(endgame, "MIN_SECONDS", 1.0); mp.setattr(ES, "MIN_SECONDS", .5)
    return PL.Planner(o or order(), mode, limits or {}, budget=budget, seed=0, procs=procs, **kw)


def fabric(p): y = p.ilp(p.usable()); assert (sum(np.array(n) * v for n, v in y.items()) == p.q).all(); return sum(v * p.cols[n].L for n, v in y.items())


def test_steps(): s = ES.steps(3, 1); assert len(s) == 7 and all(sum(d) == 0 and h == abs(d).sum() // 2 <= 1 for d, h in s)


@pytest.mark.parametrize("mode,limits", [("free", {}), ("one_way", {}), ("free", {"max_length": 3000, "max_sets": 4, "max_layers": 9})])
def test_new_markers_are_valid_and_the_plan_never_longer(monkeypatch, mode, limits):
    p = planner(monkeypatch, mode, limits, budget=3, end_share=0).run(); before = fabric(p); old = {n: c.L for n, c in p.cols.items()}; p.budget += 60; t = time.time(); ES.run(p, 12, .4)
    assert time.time() - t < 13.5 and fabric(p) <= before + 1e-6 and all(p.cols[n].L <= L + 1e-6 for n, L in old.items()) and not p.running
    assert p.stats.get("end_swap", 0) + p.stats.get("end_clone", 0) > 0 and p.stats["end"] > 0, (p.stats, p.last_err)
    assert not p.last_err.startswith("end swap"), p.last_err
    for n, c in p.usable().items():
        assert all(v <= q for v, q in zip(n, p.q)) and (not limits or c.L <= 3000)
        if n not in old:
            assert not limits or sum(n) <= 4
            it = p.items(n, c.flips); pl = core.to_placements(it, c.placed); assert max(core.max_overlap(pl, p.o.W)) <= PL.SAFE_OVERLAP and len(pl) == sum(len(t.slots) for t in it)
            assert mode == "free" or all(int(round(r)) % 360 == 0 for _, r, *_ in c.placed)


@pytest.mark.parametrize("kw", [dict(mode="per_set"), dict(o=order(odd=True))])
def test_other_orders_get_the_plain_endgame(monkeypatch, kw):
    p = planner(monkeypatch, budget=3, end_share=0, **kw); seen = []; monkeypatch.setattr(endgame, "run", lambda p, s: seen.append(s) or 0); assert not ES.possible(p); ES.run(p, 5, .4); assert seen == [5]


def test_planner_uses_it_inside_the_budget(monkeypatch):
    monkeypatch.setitem(PL.CFG, "end_swap", .5); p = planner(monkeypatch, budget=16); t = time.time(); p.run(); assert time.time() - t < 17.5 and p.stats.get("end_swap", 0) + p.stats.get("end_clone", 0) > 0 and p.end_new is not None


def test_off_by_default(monkeypatch):
    monkeypatch.setattr(ES, "run", lambda *a: 1 / 0); p = planner(monkeypatch, budget=10).run(); assert PL.CFG["end_swap"] == 0 and p.stats["end"] > 0


def test_stop(monkeypatch):
    p = planner(monkeypatch, budget=3, end_share=0).run(); p.budget += 100; monkeypatch.setenv("FAKE_ENGINE_SECONDS", "30"); gen = ES.Generator(p, 30); ts = gen.start(4, time.time() + 60); time.sleep(1.5); assert p.running; p.stop(); [t.join(6) for t in ts]
    assert not any(t.is_alive() for t in ts) and not p.running


def test_a_broken_engine_changes_nothing(monkeypatch):
    p = planner(monkeypatch, budget=3, end_share=0).run(); before = {n: c.L for n, c in p.usable().items()}; p.budget += 60
    class Broken:
        def __init__(self, *a, **k): raise OSError("no engine")
    for m in (ES, endgame, ES.swap): monkeypatch.setattr(m, "MarkerRun", Broken)
    t = time.time(); ES.run(p, 4, .5); assert time.time() - t < 6 and {n: c.L for n, c in p.usable().items()} == before
    while p.running and time.time() - t < 9: time.sleep(.1)
    assert not p.running
