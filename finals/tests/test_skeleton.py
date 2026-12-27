"""Skeleton flow for short budgets (server/skeleton.py, issue #134), with the fake engine."""

import random, threading, time
from pathlib import Path
import numpy as np
import pytest
from server import core, endgame, planner as PL, skeleton as SK, swap
from server.core import Order

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]


def order(odd=False):
    """odd: size L has a piece the other sizes do not have."""
    return Order.parse(
        {
            "W": 1500,
            "order": {"S": 20, "M": 31, "L": 12},
            "pieces": [
                {"id": i + ("x" if odd and s == "L" else ""), "size": s, "quantity": q, "vertices": RECT(w + 40 * k, h)}
                for k, s in enumerate("SML")
                for i, w, h, q in (("body", 600, 400, 1), ("sleeve", 300, 200, 2))
            ],
        },
        "t",
    )


def planner(mp, mode="free", limits=None, budget=6, procs=8, seconds="0.05", o=None, on=1, **kw):
    mp.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py"))
    mp.setenv("FAKE_ENGINE_SECONDS", seconds)
    for k, v in {"skeleton": on, "sk_min": 1.0, "pair_share": 0}.items():
        mp.setitem(PL.CFG, k, v)
    return PL.Planner(o or order(), mode, limits or {}, budget=budget, seed=0, procs=procs, **kw)


def exact(p):
    y = p.ilp(p.usable())
    assert (sum(np.array(n) * v for n, v in y.items()) == p.q).all()
    return y


def test_edge_profile_gives_the_same_numbers():
    r = random.Random(1)
    polys = [[[r.uniform(0, 900), r.choice([r.uniform(0, 1500), 4.0 * r.randrange(370), 0.0])] for _ in range(40)] for _ in range(12)]
    polys[0][3][1] = polys[0][4][1]  # a level edge
    for side in (1, -1):
        for part in (polys, polys[:1], [RECT(100, 20)]):
            assert np.array_equal(PL.edge_profile(part, 1500, side), SK.edge_profile(part, 1500, side))


def test_off_by_default_and_then_never_called(monkeypatch):
    assert SK.DEFAULTS["skeleton"] == 0
    monkeypatch.setattr(SK, "run", lambda *a: 1 / 0)
    p = planner(monkeypatch, on=0, budget=3).run()
    assert p.stats["fresh"] > 0 and not any(k.startswith("sk") for k in p.stats)
    exact(p)


@pytest.mark.parametrize(
    "mode,limits",
    [
        ("free", {}),
        ("one_way", {}),
        ("per_set", {}),
        ("free", {"max_length": 3000, "max_sets": 4, "max_layers": 9}),
        ("one_way", {"max_sets": 2}),
        ("free", {"max_sets": 1}),
    ],
)
def test_exact_quantities_within_the_limits_and_the_budget(monkeypatch, mode, limits):
    p = planner(monkeypatch, mode, limits)
    t = time.time()
    p.run()
    assert time.time() - t < 7.5 and not p.running
    assert not p.last_err.startswith("skeleton"), p.last_err  # the fake engine does not repair overlaps: those are refused
    used = mode != "per_set" and limits.get("max_sets") != 1
    assert ("sk_race" in p.stats) == used and (p.stats["fresh"] == 0) == used
    exact(p)
    for n, c in p.usable().items():
        assert sum(n) <= limits.get("max_sets", 99) and c.L <= limits.get("max_length", 1e9) + 1e-6
        it = p.items(n, c.flips)
        pl = core.to_placements(it, c.placed)
        assert max(core.max_overlap(pl, p.o.W)) <= PL.SAFE_OVERLAP and len(pl) == sum(len(t.slots) for t in it)
        assert mode != "one_way" or all(int(round(r)) % 360 == 0 for _, r, *_ in c.placed)


@pytest.mark.parametrize("cfg", [{"sk_drop": 0.5}, {"sk_steps": [[0.6, 1, 1, 3]], "sk_focus": 1}, {"sk_steps": [[0.7, 3, 4, 2]]}, {"sk_sets": 1}])
def test_settings(monkeypatch, cfg):
    for k, v in cfg.items():
        monkeypatch.setitem(PL.CFG, k, v)
    p = planner(monkeypatch).run()
    assert not p.last_err.startswith("skeleton") and p.stats["sk_focus"] > 0 and p.stats["fresh"] == 0
    exact(p)


def test_only_some_orders_and_budgets(monkeypatch):
    p = planner(monkeypatch)
    C = {**PL.CFG, "sk_min": 25.0}
    assert SK.possible(p, C, 55) and not SK.possible(p, C, 10) and not SK.possible(p, C, 600)
    assert not SK.possible(planner(monkeypatch, o=order(odd=True)), C, 55)
    assert not SK.possible(planner(monkeypatch, piece_rot={("S", "body"): 0}), C, 55)


def test_different_pieces_per_size_use_the_usual_search(monkeypatch):
    p = planner(monkeypatch, o=order(odd=True), budget=3).run()
    assert p.stats["fresh"] > 0 and "sk_race" not in p.stats
    exact(p)


@pytest.mark.parametrize("step", ["race", "spread", "focus"])
def test_a_failed_step_hands_over_to_the_usual_search(monkeypatch, step):
    monkeypatch.setattr(SK.Skeleton, step, lambda self: 1 / 0)
    p = planner(monkeypatch)
    t = time.time()
    p.run()
    assert time.time() - t < 7.5 and p.stats["skeleton_failed"] == 1 and p.stats["fresh"] > 0
    exact(p)


def test_a_failed_exchange_still_gives_markers(monkeypatch):
    monkeypatch.setattr(swap, "exchange", lambda *a: None)
    exact(planner(monkeypatch).run())


def test_stop_ends_the_flow_with_a_plan(monkeypatch):
    p = planner(monkeypatch, budget=60, seconds="30")
    threading.Timer(5.5, p.stop).start()
    t = time.time()
    p.run()
    assert time.time() - t < 9 and not p.running
    exact(p)
