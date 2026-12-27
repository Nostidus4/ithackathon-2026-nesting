"""Logic of planner.py under user limits that needs no solver run (the engine is never started)."""

import itertools
import math
import os
import random
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import server.planner as pl  # noqa: E402
from server.core import Order  # noqa: E402
from server.planner import Column, Infeasible, Planner, edge_profile  # noqa: E402


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def order(qty, W=100, w=40, h=30, extra=None):
    """One rectangular piece per size (size i is 2 mm longer per step). `extra`: more pieces, e.g. a tall one."""
    pieces = [
        {"id": "R1", "size": s, "quantity": 1, "vertices": rect(w + 2 * i, h)}
        for i, s in enumerate(["S", "M", "L", "XL"])
    ] + (extra or [])
    return Order.parse({"W": W, "order": qty, "pieces": pieces}, "t")


def planner(qty, lim=None, mode="free", budget=100, **kw):
    return Planner(order(qty, **kw), mode, lim, budget=budget, procs=1)


def fake(p, n, L):
    """A column as if the engine had nested it: sets stacked along x (valid, if not good)."""
    it = p.items(n, tuple(0 for _ in n) if p.mode == "per_set" else ())
    placed, x = [], 0.0
    for i, t in enumerate(it):
        for _ in t.slots:
            placed.append((i, 0.0, x, 0.0))
            x += max(v[0] for v in t.piece["vertices"])
    p.cols[n] = Column(n, L, (0,) * len(n) if p.mode == "per_set" else (), placed)
    return p.cols[n]


# ---- precheck: clear Vietnamese messages
def test_precheck_table_shorter_than_one_set():
    wide = [{"id": "B", "size": "S", "quantity": 4, "vertices": rect(30, 100)}]  # set area / W = 12 + 120 = 132 mm
    with pytest.raises(Infeasible, match="Bàn cắt 100 mm quá ngắn.*cỡ S"):
        planner({"S": 3}, {"max_length": 100}, extra=wide).precheck()


def test_precheck_piece_longer_than_table_and_taller_than_cloth():
    with pytest.raises(Infeasible, match="lớn hơn chiều dài bàn cắt"):
        planner({"S": 3}, {"max_length": 39}).precheck()
    tall = [{"id": "T", "size": "S", "quantity": 1, "vertices": rect(10, 101)}]
    with pytest.raises(Infeasible, match="lớn hơn khổ vải"):
        planner({"S": 3}, extra=tall).precheck()


def test_precheck_passes_when_set_fits():
    planner({"S": 3, "M": 2}, {"max_length": 80}).precheck()  # S set = 40*30/100 = 12 mm lower bound
    planner({"S": 3}).precheck()


# ---- candidates under limits
def test_candidates_respect_max_sets_and_length():
    p = planner({"S": 9, "M": 9, "L": 9, "XL": 9}, {"max_sets": 2})
    assert p.cand and max(sum(n) for n in p.cand) == 2 and p.kf == 2 and p.km == 2
    p = planner({"S": 9, "M": 9, "L": 9, "XL": 9}, {"max_sets": 1})
    assert all(sum(n) == 1 for n in p.cand) and set(p.singles) <= set(p.cand)
    p = planner({"S": 9, "M": 9}, {"max_length": 30})  # a set needs >= 12 mm, three sets 36 mm / 0.97
    assert all(sum(n) <= 2 for n in p.cand) and (1, 0) in p.cand
    assert planner({"S": 9, "M": 9}, {"max_length": 11}).cand == []


def test_candidates_never_exceed_ordered_quantity():
    p = planner({"S": 1, "M": 2, "L": 3, "XL": 5})
    assert all(v <= q for n in p.cand for v, q in zip(n, p.q))


# ---- usable
def test_usable_filters_by_table_length_only():
    p = planner({"S": 4, "M": 4}, {"max_length": 100})
    fake(p, (1, 0), 99.9999999999)
    fake(p, (0, 1), 100.001)
    fake(p, (1, 1), 50.0)
    p.cols[(2, 0)] = Column((2, 0), 10.0)  # never nested: no layout
    assert set(p.usable()) == {(1, 0), (1, 1)}
    assert set(planner({"S": 4}).usable()) == set()


# ---- accept
def test_accept_keeps_only_shorter_valid_layouts_and_refuses_overlap():
    p = planner({"S": 4})
    n = (1,)
    assert p.accept(n, (), [(0, 0.0, 5.0, 0.0)]) and abs(p.cols[n].L - 40.0) < 1e-6  # shifted so that min x = 0
    assert not p.accept(n, (), [(0, 0.0, 0.0, 0.0)])  # same length: not better
    n2 = (2,)
    assert (
        not p.accept(n2, (), [(0, 0.0, 0.0, 0.0), (0, 0.0, 10.0, 0.0)])
        and "overlap" in p.last_err
        and not p.cols[n2].placed
    )
    assert (
        not p.accept(n2, (), [(0, 0.0, 0.0, 0.0), (0, 0.0, 40.0, 80.0)]) and "out" in p.last_err
    )  # sticks out of the cloth (80+30 > 100)
    assert (
        p.accept(n2, (), [(0, 0.0, 0.0, 0.0), (0, 0.0, 40.0, 0.0)]) and abs(p.cols[n2].L - 80.0) < 1e-6
    )  # touching is legal


# ---- integer programme
def total(p, us, y):
    return sum(us[n].L * v for n, v in y.items())


def check_exact(p, y):
    assert [sum(n[i] * v for n, v in y.items()) for i in range(len(p.S))] == [int(q) for q in p.q]


@pytest.mark.parametrize(
    "qty",
    [{"S": 1, "M": 2, "L": 3, "XL": 5}, {"S": 7, "M": 11, "L": 13, "XL": 17}, {"S": 105}, {"M": 1}, {"S": 2, "XL": 4}],
)
def test_ilp_exact_quantities_with_singles_only(qty):
    p = planner(qty)
    for n in p.singles:
        if any(v for v, q in zip(n, p.q) if v and q):
            pass
    us = {}
    for i, s in enumerate(p.S):
        n = p.singles[p.o.sizes.index(s)] if False else tuple(int(j == i) for j in range(len(p.S)))
        fake(p, n, 20.0)
        us[n] = p.cols[n]
    for obj in ("fabric", "markers", "spreads"):
        y = p.ilp(us, obj)
        assert y is not None
        check_exact(p, y)


def test_ilp_prefers_long_efficient_markers_and_handles_leftovers():
    p = planner({"S": 105})
    us = {}
    for k, L in ((1, 20.0), (2, 36.0), (5, 80.0), (12, 190.0)):
        n = (k,)
        fake(p, n, L)
        us[n] = p.cols[n]
    y = p.ilp(us)
    check_exact(p, y)
    assert total(p, us, y) == pytest.approx(
        min(
            sum(u * v for u, v in zip((20, 36, 80, 190), c))
            for c in itertools.product(range(106), range(53), range(22), range(9))
            if c[0] + 2 * c[1] + 5 * c[2] + 12 * c[3] == 105
        ),
        abs=1e-6,
    )


def test_ilp_none_when_order_unreachable_and_infeasible_message():
    p = planner({"S": 7})
    us = {}
    n = (2,)
    fake(p, n, 30.0)
    us[n] = p.cols[n]
    assert p.ilp(us) is None and p.single_plan(us) is None


def test_ilp_falls_back_to_singles_when_solver_times_out(monkeypatch):
    p = planner({"S": 7, "M": 5})
    us = {}
    for n in ((1, 0), (0, 1), (2, 2)):
        fake(p, n, 25.0 * sum(n))
        us[n] = p.cols[n]
    real = pl.milp

    class R:
        x = None
        status = 1
        fun = None

    monkeypatch.setattr(pl, "milp", lambda *a, **k: R())
    y = p.ilp(us)
    check_exact(p, y) and None
    assert y == {(1, 0): 7, (0, 1): 5}
    monkeypatch.setattr(pl, "milp", real)
    y = p.ilp(us)
    check_exact(p, y)


def test_ilp_spreads_objective_uses_layer_cap():
    p = planner({"S": 100}, {"max_layers": 10})
    us = {}
    for n, L in (((1,), 20.0), ((10,), 200.0 + 1e-6)):
        fake(p, n, L)
        us[n] = p.cols[n]
    y = p.ilp(us, "spreads")
    check_exact(p, y)
    assert y == {(10,): 10}


def test_why_infeasible_names_size_and_length():
    p = planner({"S": 3, "M": 3}, {"max_length": 100})
    fake(p, (1, 0), 140.0)
    msg = p.why_infeasible(["S", "M"])
    assert "cỡ S" in msg and "140" in msg and "cỡ M" in msg and "bàn cắt 100" in msg


# ---- run() without any engine: nothing nested -> clear message, no crash
def test_run_without_layouts_raises_infeasible_with_message(monkeypatch):
    p = planner({"S": 3}, {"max_length": 100}, budget=1)
    monkeypatch.setattr(Planner, "worker", lambda self: None)
    with pytest.raises(Infeasible, match="Không tìm được sơ đồ hợp lệ"):
        p.run()


# ---- choose(): forced single-set markers and near-miss compression
def test_choose_forces_missing_single_after_early_phase():
    p = planner({"S": 7, "M": 5}, budget=100)
    fake(p, (2, 0), 30.0)
    fake(p, (0, 1), 20.0)
    p.t0 -= 30  # S single missing, 30 % in
    for n in list(p.cand):
        if sum(n) <= 2 and n not in p.cols:
            p.cols[n] = Column(n, math.inf, runs=1)  # all early mixes tried (no layout)
    kd, n, fl, warm, T = p.choose()
    assert kd == "fresh" and n == (1, 0) and T > 0


def test_choose_continues_compressing_a_near_miss_single():
    p = planner({"S": 7}, {"max_length": 100}, budget=100)
    c = fake(p, (1,), 101.0)
    p.t0 -= 30
    p.cols[(1,)].L = 101.0
    kd, n, fl, warm, T = p.choose()
    assert (kd, n) == ("cont", (1,)) and warm["strip_width"] > 101 and p.forced[(1,)] == 1


# ---- edge profile / concat geometry
def test_edge_profile_rectangles():
    r = edge_profile([[[0, 0], [10, 0], [10, 20], [0, 20]], [[5, 40], [30, 40], [30, 60], [5, 60]]], 100, 1)
    assert r[0] == 10 and r[2] == 10 and r[11] == 30 and r[20] == -np.inf
    l = edge_profile([[[7, 0], [10, 0], [10, 20], [7, 20]]], 100, -1)
    assert l[0] == -7


@pytest.mark.parametrize("mode", ["one_way", "per_set", "free"])
def test_concat_strip_covers_both_columns_and_has_distinct_sets(mode):
    p = planner({"S": 8, "M": 8}, mode=mode)
    a = fake(p, (2, 0), 80.0)
    b = fake(p, (0, 2), 84.0)
    flips, warm = p.concat(a, b)
    n = (2, 2)
    items = p.items(n, flips)
    assert warm["strip_width"] >= 80.0 and sum(len(i.slots) for i in items) == 4 and len(warm["items"]) == 4
    assert {i for i, *_ in warm["items"]} <= set(range(len(items)))
    if mode == "per_set":
        assert len(flips) == 2 and all(0 <= f <= v for f, v in zip(flips, n))
    if mode == "one_way":
        assert all(r == 0 for _, r, *_ in warm["items"])
