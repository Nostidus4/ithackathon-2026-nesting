"""Critical pieces and move proposals (issue #120) on layouts where the answer is known."""
import random
from collections import Counter
import numpy as np
import pytest
import server.critical as C
from server.core import Item
from server.polish import _polys

W = 100.0
R = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
def item(v, angles=(0.0,), n=1): return Item("S", {"id": "A", "size": "S", "quantity": 1, "vertices": v}, list(angles), list(range(1, n + 1)))


def check(items, placed, out, k):
    """Same copies in the same order, allowed angles, on the cloth, not longer, and really different."""
    assert len(out) <= k; L = max(p.bounds[2] for p in _polys(items, placed)); seen = set()
    for kind, z in out:
        assert kind in ("relocate", "swap", "turn", "slide") and [p[0] for p in z] == [p[0] for p in placed]
        for p in z: assert len(p) == 4 and round(p[1]) in {round(a) for a in items[p[0]].angles} and all(isinstance(c, float) for c in p[1:])
        for g, old, new in zip(_polys(items, z), placed, z):
            if old != new: b = g.bounds; assert b[0] >= -1e-6 and b[1] >= -1e-6 and b[2] <= L + 1e-6 and b[3] <= W + 1e-6
        assert 1 <= sum(a != b for a, b in zip(z, placed)) <= 2
        seen.add(tuple(z))
    assert len(seen) == len(out)


def overlap(items, z):
    P = _polys(items, z); return sum(P[i].intersection(P[j]).area for i in range(len(P)) for j in range(i))


def test_the_long_row_carries_the_force_and_the_loose_row_none():
    items = [item(R(50, 45), n=4)]; placed = [(0, 0.0, 0.0, 0.0), (0, 0.0, 50.0, 0.0), (0, 0.0, 0.0, 55.0), (0, 0.0, 40.0, 55.0)]          # lower row 100 long, upper row 90 (overlap: it may stay)
    assert C.weights(items, placed, W) == pytest.approx([1, 1, 0, 0], abs=1e-6)


def test_loose_layout_is_closed_first():
    items = [item(R(50, 45), n=4)]; placed = [(0, 0.0, 0.5, 0.0), (0, 0.0, 53.0, 0.0), (0, 0.0, 0.0, 55.0), (0, 0.0, 30.0, 55.0)]
    w = C.weights(items, placed, W); assert w[0] > .5 and w[1] == pytest.approx(1) and w[2:] == pytest.approx([0, 0], abs=1e-6)


def test_lp_failure_and_degenerate_layouts(monkeypatch):
    items = [item(R(50, 45), n=2)]; placed = [(0, 0.0, 0.0, 0.0), (0, 0.0, 50.0, 0.0)]
    assert C.weights(items, placed[:1], W) == pytest.approx([1]) and len(C.weights(items, [], W)) == 0
    assert C.weights([item(R(50, W))], [(0, 0.0, 0.0, 0.0)], W) == pytest.approx([1])                              # as high as the cloth
    assert C.weights(items, [(0, 0.0, 0.0, 0.0), (0, 0.0, 200.0, 0.0)], W)[1] == 1                                # everything free: the right edge counts
    monkeypatch.setattr(C, "linprog", lambda *a, **b: 1 / 0)
    assert C.weights(items, placed, W) == pytest.approx([0, 1])


def test_relocate_finds_the_hole():
    items = [item(R(100, 100), n=2), item(R(40, 60)), item(R(30, 30))]                                             # hole of 40 x 40 above the 40 x 60 piece; the small piece alone holds the last 30 mm
    placed = [(0, 0.0, 0.0, 0.0), (1, 0.0, 100.0, 0.0), (0, 0.0, 140.0, 0.0), (2, 0.0, 240.0, 0.0)]; w = C.weights(items, placed, W); assert w[3] == 1
    out = C.moves(items, placed, W, 6, 3, random.Random(1)); check(items, placed, out, 6)
    kind, z = out[0]; assert kind == "relocate" and overlap(items, z) < 30 and 95 < z[3][2] < 115 and 55 < z[3][3] <= 70


TRI = [[5, 5], [65, 5], [5, 95]]
def test_turn_only_where_allowed():
    placed = [(0, 0.0, 0.0, 0.0), (1, 0.0, 70.0, 0.0)]
    for angles, turn, want in (((0.0, 180.0), True, True), ((0.0, 180.0), False, False), ((0.0,), True, False)):
        items = [item(TRI, angles), item(R(60, 100))]; out = C.moves(items, placed, W, 8, 0, np.random.default_rng(0), turn); check(items, placed, out, 8)
        assert ("turn" in {k for k, _ in out}) == want and any(z[0][1] == 180 for _, z in out) == want
    z = next(z for k, z in C.moves([item(TRI, (0.0, 180.0)), item(R(60, 100))], placed, W, 8, 0, random.Random(0)) if k == "turn")
    b = _polys([item(TRI)], z[:1])[0].bounds; assert b[0] == pytest.approx(5, abs=16) and b[3] - b[1] == pytest.approx(90)          # about the same place, although the origin is not the centre


def test_swap_exchanges_centres():
    items = [item(R(50, 100)), item(R(40, 95)), item(R(50, 100))]; placed = [(0, 0.0, 0.0, 0.0), (2, 0.0, 50.0, 0.0), (1, 0.0, 100.0, 2.0)]
    out = C.moves(items, placed, W, 8, 0, random.Random(3)); check(items, placed, out, 8); z = next(z for k, z in out if k == "swap")
    a, b = _polys(items, z)[0], _polys(items, z)[2]; assert a.centroid.x == pytest.approx(115, abs=12) and b.centroid.x == pytest.approx(25, abs=12)


def test_order_and_copies_survive_and_bad_arguments():
    items = [item(R(20, 20), (0.0, 180.0), 12)]; placed = [(0, 180.0, 20.0 + 25 * (i // 4), 20.0 + 25 * (i % 4)) for i in range(12)]
    for c in range(12):
        out = C.moves(items, placed, W, 5, c, random.Random(c)); check(items, placed, out, 5); assert out and Counter(p[0] for p in out[0][1]) == {0: 12}
    assert C.moves(items, placed, W, 0, 0, random.Random(0)) == [] and C.moves(items, placed, W, 3, 99, random.Random(0)) == []
    high = [item(R(50, W + .001), n=2)]; assert isinstance(C.moves(high, [(0, 0.0, 0.0, 0.0), (0, 0.0, 50.0, 0.0)], W, 3, 0, random.Random(0)), list)          # nothing raised for a piece as high as the cloth
    assert isinstance(C.moves([item(R(50, 40))], [(0, 0.0, 0.0, 0.0)], W, 3, 0, random.Random(0)), list)
