"""Final shortening (server/polish.py): never longer, never overlapping, never turned."""

from types import SimpleNamespace
import pytest
from server.core import Item, max_overlap
from server.polish import _check, polish_columns, slp
from server.validate import _depth
from shapely.geometry import Polygon

W = 100.0


def item(v):
    return Item("S", {"id": "A", "size": "S", "quantity": 1, "vertices": v}, [0.0], [1])


RECT = [[0, 0], [40, 0], [40, 45], [0, 45]]
TRI = [[0, 0], [40, 0], [0, 45]]


def layout(items, placed):
    return [{"vertices": [[x + tx, y + ty] for x, y in items[i].piece["vertices"]]} for i, _, tx, ty in placed]


def test_loose_layout_gets_tight_and_stays_valid():
    items = [item(RECT)] * 4
    placed = [(0, 0.0, 0.0, 0.0), (1, 0.0, 0.0, 50.0), (2, 0.0, 43.0, 2.0), (3, 0.0, 44.5, 50.0)]
    out, length, _ = slp(items, placed, W, 5)
    assert 80.0 - 0.01 <= length <= 80.05 and [p[:2] for p in out] == [p[:2] for p in placed]
    x0 = min(p[2] for p in out)
    overlap, outside = max_overlap(layout(items, [(i, r, x - x0, y) for i, r, x, y in out]), W)
    assert overlap <= 0.004 and outside <= 0.004


def test_tight_layout_is_never_longer():
    items = [item(RECT)] * 2
    assert slp(items, [(0, 0.0, 0.0, 0.0), (1, 0.0, 40.0, 0.0)], W, 2)[1] <= 80.0


@pytest.mark.parametrize(
    "piece,edge,depth", [([[0, 0], [10, 0.01], [0, 0.02]], 9.5, 0.5), ([[0, 0], [10, 2], [0, 4]], 9.98, 0.02)]
)
def test_sharp_tip_overlap_is_measured_by_depth(piece, edge, depth):
    """The area proxy alone called a 0.5 mm deep tip 0.0005 mm; both solver checks must agree with the independent validator."""
    block = [[edge, -5], [20, -5], [20, 9], [edge, 9]]
    A, B = Polygon(piece), Polygon(block)
    pl = [{"vertices": [[x, y + 50] for x, y in v]} for v in (piece, block)]
    for got in (max_overlap(pl, W)[0], _check([A, B], W)[0], _depth(A, B, A.intersection(B))):
        assert got == pytest.approx(depth, abs=1e-6)


def test_failure_keeps_the_engine_layout(monkeypatch):
    import server.polish as M

    monkeypatch.setattr(M, "slp", lambda *a: 1 / 0)
    c = SimpleNamespace(flips=(), placed=[(0, 0.0, 0.0, 0.0)])
    P = SimpleNamespace(
        usable=lambda: {(1,): c},
        items=lambda *a: [],
        o=SimpleNamespace(W=W),
        procs=2,
        last_err="",
        accept=lambda *a: True,
    )
    assert polish_columns(P, [(1,), (2,)], 1.0) == 0 and "ZeroDivision" in P.last_err
