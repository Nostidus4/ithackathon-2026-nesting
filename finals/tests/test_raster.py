"""Pixel view of a marker (issue #94): areas, the wide-gap measure on shapes with a known answer, and the planner switch."""

import math
import numpy as np
import pytest
from server import planner as PL
from server.core import Order, area
from server.raster import cont_scale, gap_map, gap_stats, rasterise

R = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def frame(hole=(400, 200, 600, 300), W=600.0, L=1000.0):
    """Fabric L x W completely covered by four rectangles, except for one rectangular hole."""
    a, b, c, d = hole
    return [R(0, 0, a, W), R(c, 0, L, W), R(a, 0, c, b), R(a, d, c, W)]


@pytest.mark.parametrize("res", [2.0, 4.0])
def test_known_rectangular_hole(res):
    s = gap_stats(frame(), 600.0, res=res)
    assert (
        s["L"] == 1000
        and s["free_area"] == pytest.approx(20000, rel=0.01)
        and s["occupied_area"] == pytest.approx(580000, rel=0.001)
    )
    assert s["wide_area"] == pytest.approx(
        20000 - (4 - math.pi) * 100, rel=0.02
    )  # the disc of 20 mm does not reach the corners
    assert s["wide_share"] > 0.97 and s["wide_fabric"] == pytest.approx(s["wide_area"] / 600000) and s["n_holes"] == 1
    h = s["holes"][0]
    assert (
        h["centroid"] == pytest.approx((500, 250), abs=res)
        and h["bbox"] == pytest.approx((400, 200, 600, 300), abs=res)
        and h["radius"] == pytest.approx(50, abs=res)
    )


def test_narrow_slit_is_not_wide_and_border_counts_as_occupied():
    s = gap_stats(frame((400, 200, 600, 208)), 600.0)  # 8 mm slit inside
    assert s["free_area"] == pytest.approx(1600, rel=0.05) and s["wide_area"] == 0 and s["holes"] == []
    s = gap_stats(
        [R(0, 12, 1000, 600)], 600.0
    )  # 12 mm strip along the fabric edge: narrow, although nothing lies beyond it
    assert s["free_area"] == pytest.approx(12000, rel=0.01) and s["wide_area"] == 0
    s = gap_stats([R(0, 40, 1000, 600)], 600.0)  # 40 mm strip: wide
    assert s["wide_share"] > 0.95


def test_free_right_end_counts():
    P = [R(0, 0, 500, 600), R(500, 0, 800, 300)]  # the upper half of the last 300 mm is empty, the marker is 800 long
    s = gap_stats(P, 600.0)
    assert s["L"] == 800 and s["free_area"] == pytest.approx(90000, rel=0.01) and s["wide_share"] > 0.97
    assert s["holes"][0]["centroid"] == pytest.approx((650, 450), abs=4)
    assert gap_stats(P, 600.0, L=1000.0)["free_area"] == pytest.approx(
        90000 + 120000, rel=0.01
    )  # a longer table given explicitly


def test_area_of_rectangles_and_triangles():
    rng = np.random.default_rng(0)
    P = []
    for i in range(40):
        x, y = 100 + 240 * (i % 8), 60 + 220 * (i // 8)
        a, b = rng.uniform(40, 200, 2)
        P.append(
            [[x, y], [x + a, y + rng.uniform(-30, 30)], [x + rng.uniform(0, a), y + b]]
            if i % 2
            else R(x, y, x + a, y + b)
        )
    P += [p[::-1] for p in P[:4]]
    P[-4:] = [[[x + 2000, y] for x, y in p] for p in P[-4:]]  # clockwise outlines count too
    occ, (rx, ry) = rasterise(P, 1200.0, 3200.0, 4.0)
    assert occ.sum() * rx * ry == pytest.approx(sum(area(p) for p in P), rel=0.01)
    occ, dist, _ = gap_map(P, 1200.0, 3200.0)
    assert dist[occ].max() == 0 and dist[~occ].min() >= 0 and dist.max() < 600


def test_cont_scale():
    assert (
        cont_scale(0.2, [0.1, 0.2], 0) == 1.0
        and cont_scale(0.2, [], 1.0) == 1.0
        and cont_scale(math.nan, [0.1], 1.0) == 1.0
    )
    assert cont_scale(0.15, [0.1, 0.2], 1.0) == pytest.approx(1.0)
    assert cont_scale(0.2, [0.1, 0.2], 1.0) == pytest.approx(1 + 0.05 / 0.15) and cont_scale(
        0.1, [0.1, 0.2], 1.0
    ) == pytest.approx(1 - 0.05 / 0.15)
    assert (
        cont_scale(0.5, [0.01, 0.01, 0.01, 0.5], 5.0) == 3.0
        and cont_scale(0.0, [0.0, 0.3], 5.0) == 0.3
        and cont_scale(0, [0, 0], 1.0) == 1.0
    )


RAW = {
    "W": 600,
    "order": {"M": 40, "L": 40},
    "pieces": [
        {"id": "A", "size": s, "quantity": 2, "vertices": R(0, 0, 300 + 40 * i, 250)} for i, s in enumerate("ML")
    ],
}


def planner(monkeypatch, k, seed=0):
    """Mid-run planner with three real layouts: (1,0) tight, (0,1) with a wide hole, (1,1) in between."""
    monkeypatch.setitem(PL.CFG, "gap_cont", k)
    p = PL.Planner(Order.parse(RAW, "t"), "one_way", {}, budget=100, seed=seed)
    for n, placed in (
        ((1, 0), [(0, 0, 0, 0), (0, 0, 0, 250)]),
        ((0, 1), [(0, 0, 0, 0), (0, 0, 420, 300)]),
        ((1, 1), [(0, 0, 0, 0), (0, 0, 0, 250), (1, 0, 300, 0), (1, 0, 310, 300)]),
    ):
        assert p.accept(n, (), placed)
    monkeypatch.setattr(p, "elapsed", lambda: 0.95 * p.budget)  # after merge_end: only "cont" candidates are drawn
    return p


def test_gap_cont_zero_is_main_and_positive_prefers_the_marker_with_wide_gaps(monkeypatch):
    seen = []

    def draws(p, calls=30):
        seen.clear()
        lp, ip = p.lp, p.ip
        p.ip = lambda ns, L, *a, **k: (seen.append(list(L)), ip(ns, L, *a, **k))[1]
        return [p.choose()[:2] for _ in range(calls)], [list(x) for x in seen]

    p0 = planner(monkeypatch, 0.0)
    assert p0.gapw == {}
    ref = np.random.default_rng(0)
    L0 = [c.L for c in p0.usable().values()]
    first = draws(p0, 1)[1][0]
    want = [
        L * (1 - max(0.0, ref.normal(0.003, 0.003) * 60 / 60)) for L in L0
    ]  # the formula of main, same random stream
    assert first[:3] == L0 and first[3:] == want and p0.gapw == {}
    p1 = planner(monkeypatch, 1.0)
    w = {n: v[1] for n, v in p1.gapw.items()}
    assert set(w) == {(1, 0), (0, 1), (1, 1)} and w[(0, 1)] > w[(1, 1)] > w[(1, 0)]  # accept() already filled the cache
    calls = []
    monkeypatch.setattr(PL, "gap_stats", lambda *a, **k: calls.append(1) or {"wide_fabric": 0.0})
    _, a = draws(planner(monkeypatch, 0.0, seed=3), 60)
    monkeypatch.setitem(PL.CFG, "gap_cont", 1.0)
    p1.rng = np.random.default_rng(3)
    _, b = draws(p1, 60)
    ns = list(p1.usable())
    assert not calls and len(a) == len(b) == 60  # cached: choose() never rasterises an unchanged layout
    gain = lambda rows, n: sum(
        1 - r[3 + ns.index(n)] / r[ns.index(n)] for r in rows
    )  # expected gain offered to the LP for "cont" on n
    assert gain(b, (0, 1)) > 1.3 * gain(a, (0, 1)) and gain(b, (1, 0)) < 0.8 * gain(a, (1, 0))
