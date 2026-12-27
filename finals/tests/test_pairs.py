"""Interlocking pairs (issue #110): table, clustering of engine items, splitting, and the job with the fake engine."""

import json, random
from pathlib import Path
import pytest
from server import core, pairs, planner as PL
from server.core import Order, build_items, max_overlap, to_placements

O = Order.parse(json.load(open("data/V3207-BLUE.json")), "v")
TAB = pairs.compute(O, 30)


def test_table_has_gainful_pairs():
    assert any(v[0] > 0.05 for v in TAB.values()) and all(len(v[2]) >= 3 for v in TAB.values())


def test_table_is_cached_by_content():
    a = pairs.table(O, 30)
    assert pairs.table(Order.parse(json.load(open("data/V3207-BLUE.json")), "other"), 0) is a


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_cluster_open_up_keeps_demand_and_angles(mode):
    items = build_items(O, {"S": 2, "M": 1}, mode, {"S": 1, "M": 0} if mode == "per_set" else None)
    its, back, used = pairs.cluster(O, items, TAB, random.Random(1), 0.6, 0.0)
    assert used > 0
    placed = [(k, it.angles[0], 100.0 * k, 0.0) for k, it in enumerate(its) for _ in it.slots]
    out = pairs.open_up(placed, back)
    cnt = {}
    for i, d, *_ in out:
        cnt[i] = cnt.get(i, 0) + 1
        assert float(d) in items[i].angles
    assert all(cnt.get(i, 0) == len(it.slots) for i, it in enumerate(items)) and len(to_placements(items, out)) == sum(
        len(it.slots) for it in items
    )


@pytest.mark.parametrize("mode", ["free", "one_way"])
def test_the_two_pieces_of_a_union_do_not_overlap(mode):
    items = build_items(O, {"M": 1}, mode)
    its, back, used = pairs.cluster(O, items, TAB, random.Random(0), 1.0, 0.0)
    assert used
    for k, it in enumerate(its):
        if back[k][0] != "c":
            continue
        for d in it.angles:
            i, j = back[k][1:3]
            out = pairs.open_up([(k, d, 0.0, 0.0)], back)
            pl = to_placements([items[i], items[j]] if False else items, out)
            assert max_overlap(pl, 1e9)[0] < 0.01 and len(out) == 2


def planner(monkeypatch, mode="free"):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py"))
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "pair_share", 1.0)
    return PL.Planner(O, mode, {}, budget=6, seed=0, procs=2)


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_planner_runs_pair_jobs_and_every_column_is_valid(mode, monkeypatch):
    p = planner(monkeypatch, mode)
    p.ptab = {k: v for k, v in TAB.items() if v[0] > 0.0}
    p.start_pairs = lambda: None
    p.run()
    assert p.stats.get("pair", 0) > 0 and p.usable()
    for n, c in p.usable().items():
        pl = to_placements(p.items(n, c.flips), c.placed)
        assert max(max_overlap(pl, O.W)) < 0.01


def test_a_failing_pair_step_gives_the_plain_job(monkeypatch):
    p = planner(monkeypatch)
    p.ptab = dict(TAB)
    p.start_pairs = lambda: None

    def boom(*a, **k):
        raise RuntimeError("x")

    monkeypatch.setattr(pairs, "cluster", boom)
    p.run()
    assert p.stats["pair"] > 0 and p.stats["pair_plain"] == p.stats["pair"] and p.usable()
