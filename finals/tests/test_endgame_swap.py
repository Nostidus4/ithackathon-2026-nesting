"""Endgame as column generation (issue F48): switched off by default; with the fake engine every column stays valid and the targets are consistent."""
import json, random
from pathlib import Path
import numpy as np
from server import core, endgame, endgame_swap, planner as PL
from server.core import Order, max_overlap, to_placements

O = Order.parse(json.load(open("data/V3207-BLUE.json")), "v")


def planner(monkeypatch, **cfg):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "pair_share", 0.0)
    for k, v in cfg.items(): monkeypatch.setitem(PL.CFG, k, v)
    return PL.Planner(O, "free", {}, budget=12, seed=0, procs=2)


def test_off_by_default():
    assert PL.CFG["end_swap"] == 0


def test_switch_off_leaves_endgame_alone(monkeypatch):
    monkeypatch.setattr(endgame_swap, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    p = planner(monkeypatch, end_swap=0); monkeypatch.setattr(endgame, "WORKERS", 2); p.run(); assert p.end_info is None


def test_targets_keep_the_number_of_sets_and_the_order(monkeypatch):
    p = planner(monkeypatch, end_swap=1); monkeypatch.setattr(endgame, "WORKERS", 2); p.pair_share = 0
    p.budget = 12; p.run(); us = p.usable(); y = endgame_swap.duals(p, us); assert y is not None
    for clone in (0, 1):
        for s, m, g in endgame_swap.targets(p, us, y, 6, random.Random(1), clone):
            src = endgame_swap.source(p, us, s)
            assert sum(m) == sum(src[0]) and all(v <= q for v, q in zip(m, p.q))


def test_run_with_end_swap_keeps_columns_valid(monkeypatch):
    p = planner(monkeypatch, end_swap=1, end_share=.7); monkeypatch.setattr(endgame, "WORKERS", 2); monkeypatch.setattr(endgame, "MIN_SECONDS", 1.0); p.end_share = .7; p.run()
    assert p.end_info is not None and p.end_info["rounds"] >= 0 and p.usable()
    for n, c in p.usable().items():
        pl = to_placements(p.items(n, c.flips), c.placed); assert max(max_overlap(pl, O.W)) < .01
    y = p.ilp(p.usable()); assert y and all(sum(n[i] * v for n, v in y.items()) == O.order[s] for i, s in enumerate(p.S))
