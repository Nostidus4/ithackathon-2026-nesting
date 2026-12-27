import copy
import json
import math
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from server.validate import main, validate  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
NOLIM = {"max_layers": None, "max_sets": None, "max_length": None}


def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


EX1_IN = {
    "W": 1500,
    "order": {"S": 60, "M": 30},
    "pieces": [
        {"id": "R1", "size": "S", "quantity": 1, "vertices": [[0, 0], [60, 0], [60, 80], [0, 80]]},
        {"id": "R1", "size": "M", "quantity": 1, "vertices": [[0, 0], [64, 0], [64, 84], [0, 84]]},
    ],
}
EX1_OUT = {
    "markers": [{"marker_id": 1, "spreads": [30]}],
    "placements": [
        {"marker_id": 1, "set_id": 1, "size": "S", "piece_id": "R1", "vertices": [[0, 0], [60, 0], [60, 80], [0, 80]]},
        {
            "marker_id": 1,
            "set_id": 2,
            "size": "S",
            "piece_id": "R1",
            "vertices": [[120, 80], [60, 80], [60, 0], [120, 0]],
        },
        {
            "marker_id": 1,
            "set_id": 3,
            "size": "M",
            "piece_id": "R1",
            "vertices": [[120, 0], [184, 0], [184, 84], [120, 84]],
        },
    ],
}

EX2_IN = {
    "W": 1500,
    "order": {"S": 200, "M": 275, "L": 250, "XL": 200},
    "pieces": [
        {"id": "R1", "size": "S", "quantity": 1, "vertices": [[0, 0], [60, 0], [60, 80], [0, 80]]},
        {"id": "R1", "size": "M", "quantity": 1, "vertices": [[0, 0], [64, 0], [64, 84], [0, 84]]},
        {"id": "R1", "size": "L", "quantity": 1, "vertices": [[0, 0], [68, 0], [68, 88], [0, 88]]},
        {"id": "R1", "size": "XL", "quantity": 1, "vertices": [[0, 0], [72, 0], [72, 92], [0, 92]]},
    ],
}
_H = {"S": (60, 80), "M": (64, 84), "L": (68, 88), "XL": (72, 92)}


def _stack(mid, sizes):
    pls, y = [], 0
    for k, s in enumerate(sizes, 1):
        w, h = _H[s]
        pls.append({"marker_id": mid, "set_id": k, "size": s, "piece_id": "R1", "vertices": rect(0, y, w, y + h)})
        y += h
    return pls


EX2_OUT = {
    "markers": [
        {"marker_id": 1, "spreads": [80]},
        {"marker_id": 2, "spreads": [40]},
        {"marker_id": 3, "spreads": [50]},
        {"marker_id": 4, "spreads": [25]},
    ],
    "placements": (
        _stack(1, ["S", "S", "M", "M", "L", "L", "XL", "XL"])
        + _stack(2, ["S", "M", "L", "XL"])
        + _stack(3, ["M", "L"])
        + _stack(4, ["M"])
    ),
}


def codes(v):
    return {e["code"] for e in v["errors"]}


def run(inp, res, mode="free", **kw):
    return validate(inp, res, mode, kw.pop("limits", NOLIM), **kw)


def D(x):
    return copy.deepcopy(x)


# ---------------------------------------------------------------- examples
def test_example1_valid_free_and_per_set():
    assert run(EX1_IN, EX1_OUT, "free")["ok"]
    v = run(EX1_IN, EX1_OUT, "per_set")
    assert v["ok"], v
    assert v["max_overlap_mm"] == 0.0 and v["max_outside_mm"] == 0.0


def test_example1_one_way_rejects_rotated_set():
    v = run(EX1_IN, EX1_OUT, "one_way")
    assert not v["ok"] and codes(v) == {"orientation"}
    assert v["errors"][0]["piece_index"] == 1


def test_example2_valid_all_modes():
    for m in ("one_way", "per_set", "free"):
        v = run(EX2_IN, EX2_OUT, m)
        assert v["ok"], v


def test_example2_limits():
    ok = {"max_layers": 80, "max_sets": 8, "max_length": 72}
    assert run(EX2_IN, EX2_OUT, limits=ok)["ok"]
    assert "limit_layers" in codes(run(EX2_IN, EX2_OUT, limits={"max_layers": 79}))
    assert "limit_sets" in codes(run(EX2_IN, EX2_OUT, limits={"max_sets": 7}))
    assert "limit_length" in codes(run(EX2_IN, EX2_OUT, limits={"max_length": 71.9}))
    assert run(EX2_IN, EX2_OUT, limits={})["ok"]
    assert run(EX2_IN, EX2_OUT, limits=None)["ok"]


# ---------------------------------------------------------- schema / ids
def test_marker_ids_and_refs():
    r = D(EX2_OUT)
    r["markers"].append({"marker_id": 4, "spreads": [1]})
    assert "duplicate_marker" in codes(run(EX2_IN, r))
    r = D(EX2_OUT)
    r["placements"][0]["marker_id"] = 99
    assert "unknown_marker" in codes(run(EX2_IN, r))
    r = D(EX2_OUT)
    r["markers"].append({"marker_id": 9, "spreads": [1]})
    assert "empty_marker" in codes(run(EX2_IN, r))


@pytest.mark.parametrize("sp", [[0], [-3], [2.5], [True], [], "30", None, [30, 0]])
def test_bad_spreads(sp):
    r = D(EX1_OUT)
    r["markers"][0]["spreads"] = sp
    v = run(EX1_IN, r)
    assert not v["ok"] and "bad_spreads" in codes(v)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "1", None, True])
def test_non_finite_numbers(bad):
    r = D(EX1_OUT)
    r["placements"][0]["vertices"][2][1] = bad
    v = run(EX1_IN, r)
    assert not v["ok"] and "bad_schema" in codes(v)


def test_known_size_and_piece():
    r = D(EX2_OUT)
    r["placements"][0]["size"] = "XXL"
    assert "unknown_size" in codes(run(EX2_IN, r))
    r = D(EX2_OUT)
    r["placements"][0]["piece_id"] = "R9"
    assert "unknown_piece" in codes(run(EX2_IN, r))


@pytest.mark.parametrize(
    "garbage",
    [None, [], "x", 5, {}, {"markers": 1, "placements": 2}, {"markers": [None], "placements": [1, "a", None]}],
)
def test_never_throws(garbage):
    v = validate(EX1_IN, garbage, "free", None)
    assert v["ok"] is False and isinstance(v["errors"], list)
    v = validate(garbage, EX1_OUT, "free", None)
    assert v["ok"] is False
    v = validate(EX1_IN, EX1_OUT, "bogus", garbage if isinstance(garbage, dict) else None)
    assert v["ok"] is False
    v = validate(EX1_IN, EX1_OUT, "free", {"max_layers": "x"}, piece_rot=garbage if isinstance(garbage, list) else [1])
    assert v["ok"] is False


# ---------------------------------------------------------------- shape
def test_vertex_count():
    r = D(EX1_OUT)
    r["placements"][0]["vertices"].append([0, 40])
    assert "bad_vertex_count" in codes(run(EX1_IN, r))
    r = D(EX1_OUT)
    r["placements"][0]["vertices"].pop()
    assert "bad_vertex_count" in codes(run(EX1_IN, r))


def test_rotated_start_vertex_and_reversed_order():
    r = D(EX1_OUT)
    v0 = r["placements"][0]["vertices"]
    r["placements"][0]["vertices"] = v0[1:] + v0[:1]
    assert "bad_shape" in codes(run(EX1_IN, r))
    r = D(EX1_OUT)
    r["placements"][0]["vertices"] = list(reversed(v0))
    assert not run(EX1_IN, r)["ok"]


def test_scaled_or_wrong_size_piece():
    r = D(EX1_OUT)
    r["placements"][0]["vertices"] = rect(0, 0, 61, 80)
    assert "bad_shape" in codes(run(EX1_IN, r))


LPIECE = [[0, 0], [100, 0], [100, 40], [40, 40], [40, 100], [0, 100]]
L_IN = {"W": 1500, "order": {"S": 2}, "pieces": [{"id": "A", "size": "S", "quantity": 1, "vertices": LPIECE}]}


def _place(pid, mid, sid, size, verts):
    return {"marker_id": mid, "set_id": sid, "size": size, "piece_id": pid, "vertices": verts}


def _shift(V, tx, ty):
    return [[x + tx, y + ty] for x, y in V]


def _rot180(V, tx, ty):
    return [[tx - x, ty - y] for x, y in V]


def _mirror(V):
    return [[-x + 500, y] for x, y in V]


def test_mirrored_piece_detected():
    for mv in (_mirror(LPIECE), [[x, 300 - y] for x, y in LPIECE]):
        r = {"markers": [{"marker_id": 1, "spreads": [2]}], "placements": [_place("A", 1, 1, "S", mv)]}
        v = run(L_IN, r)
        assert not v["ok"] and ("reflected" in codes(v))


def test_rotated_180_accepted_in_free_but_not_one_way():
    r = {
        "markers": [{"marker_id": 1, "spreads": [2]}],
        "placements": [_place("A", 1, 1, "S", _rot180(LPIECE, 150, 200))],
    }
    assert run(L_IN, r, "free")["ok"] and run(L_IN, r, "per_set")["ok"]
    assert "orientation" in codes(run(L_IN, r, "one_way"))


def test_vertex_tolerance_boundary():
    for off, ok in ((0.0099, True), (0.0101, False), (0.02, False)):
        r = {
            "markers": [{"marker_id": 1, "spreads": [2]}],
            "placements": [_place("A", 1, 1, "S", _shift(LPIECE, 10, 10))],
        }
        r["placements"][0]["vertices"][2][0] += off  # one vertex displaced
        assert run(L_IN, r)["ok"] is ok, off
    # uniform shift is just a different T, always fine
    r = {
        "markers": [{"marker_id": 1, "spreads": [2]}],
        "placements": [_place("A", 1, 1, "S", _shift(LPIECE, 10.123456, 10.654321))],
    }
    assert run(L_IN, r)["ok"]


def test_vertex_noise_within_tolerance():
    import random

    rnd = random.Random(1)
    V = [[x + 50 + rnd.uniform(-0.009, 0.009), y + 50 + rnd.uniform(-0.009, 0.009)] for x, y in LPIECE]
    r = {"markers": [{"marker_id": 1, "spreads": [2]}], "placements": [_place("A", 1, 1, "S", V)]}
    assert run(L_IN, r)["ok"]


# ------------------------------------------------------ symmetric pieces
TINY = [[0, 0], [0.004, 0], [0.004, 0.004]]
SYM_IN = {
    "W": 1500,
    "order": {"S": 2},
    "pieces": [
        {"id": "T", "size": "S", "quantity": 1, "vertices": TINY},
        {"id": "A", "size": "S", "quantity": 1, "vertices": LPIECE},
    ],
}


def _sym(tiny_rot_a, tiny_rot_b=None):
    def t(rot, tx, ty):
        return _rot180(TINY, tx, ty) if rot else _shift(TINY, tx, ty)

    return {
        "markers": [{"marker_id": 1, "spreads": [2]}],
        "placements": [
            _place("T", 1, 1, "S", t(tiny_rot_a, 500, 500)),
            _place("A", 1, 1, "S", _rot180(LPIECE, 100, 100)),
        ],
    }


def test_symmetric_piece_either_rotation_accepted():
    # the tiny piece matches both rotations, the L piece is rotated 180 -> per_set consistent either way
    for rot in (0, 1):
        r = _sym(rot)
        assert run(SYM_IN, r, "per_set")["ok"], rot
        assert run(SYM_IN, r, "free")["ok"]
    # user-fixed angle for the tiny piece: both angles satisfiable
    for ang in (0, 180):
        assert run(SYM_IN, _sym(0), "free", piece_rot=[{"size": "S", "id": "T", "angle": ang}])["ok"]
    # one_way: tiny ok (0 feasible) but L rotated is not
    assert codes(run(SYM_IN, _sym(1), "one_way")) == {"orientation"}


# ------------------------------------------------------------ mode rules
def _two_piece_set(rot_a, rot_b):
    inp = {
        "W": 1500,
        "order": {"S": 2},
        "pieces": [
            {"id": "A", "size": "S", "quantity": 1, "vertices": rect(0, 0, 50, 30)},
            {"id": "B", "size": "S", "quantity": 1, "vertices": [[0, 0], [40, 0], [40, 20], [0, 20]]},
        ],
    }
    A = rect(0, 0, 50, 30)
    B = [[0, 0], [40, 0], [40, 20], [0, 20]]
    pa = _rot180(A, 50, 30) if rot_a else A
    pb = _rot180(B, 40, 120) if rot_b else _shift(B, 0, 100)
    res = {
        "markers": [{"marker_id": 1, "spreads": [2]}],
        "placements": [_place("A", 1, 1, "S", pa), _place("B", 1, 1, "S", pb)],
    }
    return inp, res


def test_per_set_requires_same_orientation_within_set():
    inp, res = _two_piece_set(0, 0)
    assert all(run(inp, res, m)["ok"] for m in ("one_way", "per_set", "free"))
    inp, res = _two_piece_set(1, 1)
    assert run(inp, res, "per_set")["ok"] and run(inp, res, "free")["ok"]
    assert not run(inp, res, "one_way")["ok"]
    inp, res = _two_piece_set(0, 1)
    assert run(inp, res, "free")["ok"]
    v = run(inp, res, "per_set")
    assert not v["ok"] and "orientation" in codes(v)
    assert not run(inp, res, "one_way")["ok"]


def test_free_mode_piece_rot_user_fixed():
    inp, res = _two_piece_set(0, 1)
    assert run(
        inp, res, "free", piece_rot=[{"size": "S", "id": "A", "angle": 0}, {"size": "S", "id": "B", "angle": 180}]
    )["ok"]
    v = run(inp, res, "free", piece_rot=[{"size": "S", "id": "B", "angle": 0}])
    assert not v["ok"] and "piece_rot" in codes(v)
    # ignored outside free mode
    inp, res = _two_piece_set(1, 1)
    assert run(inp, res, "per_set", piece_rot=[{"size": "S", "id": "A", "angle": 0}])["ok"]
    assert "bad_piece_rot" in codes(run(inp, res, "free", piece_rot=[{"size": "S", "id": "A", "angle": 90}]))


# -------------------------------------------------------- cloth boundaries
def _one_rect_res(rc):
    inp = {
        "W": 1500,
        "order": {"S": 1},
        "pieces": [{"id": "R", "size": "S", "quantity": 1, "vertices": rect(0, 0, 60, 80)}],
    }
    res = {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": [_place("R", 1, 1, "S", rc)]}
    return inp, res


@pytest.mark.parametrize(
    "ty,ok",
    [
        (0, True),
        (-0.0099, True),
        (-0.0101, False),
        (-5, False),
        (1420, True),
        (1420.0099, True),
        (1420.0101, False),
        (1500, False),
    ],
)
def test_y_boundaries(ty, ok):
    inp, res = _one_rect_res(rect(0, ty, 60, ty + 80))
    v = run(inp, res)
    assert v["ok"] is ok, v
    if not ok:
        assert "outside" in codes(v)
    assert v["max_outside_mm"] == pytest.approx(max(0, -ty, ty + 80 - 1500))


@pytest.mark.parametrize("tx,ok", [(0, True), (-0.0099, True), (-0.0101, False), (-3, False)])
def test_x_boundaries(tx, ok):
    inp, res = _one_rect_res(rect(tx, 0, tx + 60, 80))
    assert run(inp, res)["ok"] is ok


def test_marker_length_measured_from_x0():
    inp, res = _one_rect_res(rect(100, 0, 160, 80))
    v = run(inp, res, limits={"max_length": 160})
    assert v["ok"]
    assert "limit_length" in codes(run(inp, res, limits={"max_length": 159.99}))
    assert v["marker_length_mm"]["1"] == pytest.approx(160)


# ---------------------------------------------------------------- overlap
def _two_rects(second):
    inp = {
        "W": 1500,
        "order": {"S": 2},
        "pieces": [{"id": "R", "size": "S", "quantity": 1, "vertices": rect(0, 0, 1000, 100)}],
    }
    res = {
        "markers": [{"marker_id": 1, "spreads": [1]}],
        "placements": [_place("R", 1, 1, "S", rect(0, 0, 1000, 100)), _place("R", 1, 2, "S", second)],
    }
    return inp, res


@pytest.mark.parametrize(
    "pen,ok", [(0.0, True), (0.005, True), (0.0099, True), (0.0101, False), (0.02, False), (3.0, False)]
)
def test_long_flat_edge_overlap(pen, ok):
    # long shared edge overlapping by `pen` mm: large area (up to 1000*pen) but only pen deep
    inp, res = _two_rects(rect(0, 100 - pen, 1000, 200 - pen))
    v = run(inp, res)
    assert v["ok"] is ok, v
    assert v["max_overlap_mm"] == pytest.approx(pen, abs=1e-6)
    # side-by-side along x as well
    inp, res = _two_rects(rect(1000 - pen, 0, 2000 - pen, 100))
    assert run(inp, res)["ok"] is ok


def test_flat_overlap_sloped_depth():
    # second rectangle tilted slightly: deepest penetration 0.2 mm at one end
    inp, res = _two_rects([[0, 100], [1000, 99.8], [1000, 199.8], [0, 200]])
    v = run(inp, res)
    assert not v["ok"] and v["max_overlap_mm"] == pytest.approx(0.2, abs=1e-3)


def test_sharp_tip_penetration_detected():
    tri = [[0, 0], [40, 0], [20, 120]]  # apex pointing +y
    inp = {
        "W": 1500,
        "order": {"S": 2},
        "pieces": [
            {"id": "R", "size": "S", "quantity": 1, "vertices": rect(0, 0, 1000, 100)},
            {"id": "T", "size": "S", "quantity": 1, "vertices": tri},
        ],
    }
    for pen, ok in ((0.005, True), (0.5, False)):
        res = {
            "markers": [{"marker_id": 1, "spreads": [1]}],
            "placements": [
                _place("R", 1, 1, "S", rect(0, 0, 1000, 100)),
                _place("T", 1, 1, "S", _rot180(tri, 500, 220 - pen)),
            ],
        }  # apex points down, enters R by pen
        # one set has to hold both piece types for completeness; one set with R and T
        v = run(inp, res)
        assert (not any(e["code"] == "overlap" for e in v["errors"])) is ok, (pen, v)
        assert v["max_overlap_mm"] == pytest.approx(pen, abs=1e-3)


def test_concave_interlocking_touching_is_legal():
    # L piece with a square exactly filling its notch: only touching
    L = LPIECE  # notch is the region x>40,y>40 inside [0,100]^2
    sq = rect(0, 0, 60, 60)
    inp = {
        "W": 1500,
        "order": {"S": 1},
        "pieces": [
            {"id": "A", "size": "S", "quantity": 1, "vertices": L},
            {"id": "Q", "size": "S", "quantity": 1, "vertices": sq},
        ],
    }
    res = {
        "markers": [{"marker_id": 1, "spreads": [1]}],
        "placements": [_place("A", 1, 1, "S", L), _place("Q", 1, 1, "S", _shift(sq, 40, 40))],
    }
    v = run(inp, res)
    assert v["ok"] and v["max_overlap_mm"] == 0.0, v
    # pushing the square 0.5 mm into the notch wall violates
    res["placements"][1]["vertices"] = _shift(sq, 39.5, 40)
    v = run(inp, res)
    assert not v["ok"] and "overlap" in codes(v) and v["max_overlap_mm"] == pytest.approx(0.5, abs=1e-6)
    # 0.005 into both walls is legal
    res["placements"][1]["vertices"] = _shift(sq, 39.995, 39.995)
    assert run(inp, res)["ok"]


def test_touching_slot_two_sided():
    # U shape with a rod sitting in the slot touching both walls; second variant 0.005 interference each side
    U = [[0, 0], [100, 0], [100, 60], [70, 60], [70, 20], [30, 20], [30, 60], [0, 60]]
    for w, ok in ((40, True), (40.01, True), (40.04, False)):
        rod = rect(0, 0, w, 40)
        inp = {
            "W": 1500,
            "order": {"S": 1},
            "pieces": [
                {"id": "U", "size": "S", "quantity": 1, "vertices": U},
                {"id": "r", "size": "S", "quantity": 1, "vertices": rod},
            ],
        }
        res = {
            "markers": [{"marker_id": 1, "spreads": [1]}],
            "placements": [_place("U", 1, 1, "S", U), _place("r", 1, 1, "S", _shift(rod, 50 - w / 2, 20))],
        }
        assert run(inp, res)["ok"] is ok, w


def test_identical_and_contained_pieces():
    inp, res = _two_rects(rect(0, 0, 1000, 100))
    assert "overlap" in codes(run(inp, res))
    inp, res = _two_rects(rect(100, 20, 200, 60))
    v = run(inp, res)
    assert "overlap" in codes(v)  # also bad_shape, but overlap must still be reported
    assert v["max_overlap_mm"] > 1


def test_self_touching_input_polygon_does_not_crash():
    bow = [[0, 0], [100, 100], [100, 0], [0, 100]]  # self-intersecting
    touch = [[0, 0], [100, 0], [100, 100], [50, 0], [0, 100]]  # touches its own edge
    for poly in (bow, touch):
        inp = {"W": 1500, "order": {"S": 2}, "pieces": [{"id": "A", "size": "S", "quantity": 1, "vertices": poly}]}
        res = {
            "markers": [{"marker_id": 1, "spreads": [1]}],
            "placements": [_place("A", 1, 1, "S", poly), _place("A", 1, 2, "S", _shift(poly, 100.0, 0))],
        }
        v = run(inp, res)
        assert isinstance(v["ok"], bool)
        assert v["max_overlap_mm"] < 1e-6 or not v["ok"]
        res["placements"][1]["vertices"] = _shift(poly, 10, 0)
        assert not run(inp, res)["ok"]


def test_overlap_only_within_same_marker():
    r = D(EX2_OUT)
    assert run(EX2_IN, r)["ok"]  # markers 1..4 all reuse y from 0


# -------------------------------------------------- sets / quantities
QTY_IN = {
    "W": 1500,
    "order": {"S": 3},
    "pieces": [
        {"id": "A", "size": "S", "quantity": 2, "vertices": rect(0, 0, 50, 30)},
        {"id": "B", "size": "S", "quantity": 1, "vertices": rect(0, 0, 20, 20)},
    ],
}


def _qty_res(spreads=(3,)):
    pls = [
        _place("A", 1, 1, "S", rect(0, 0, 50, 30)),
        _place("A", 1, 1, "S", rect(0, 30, 50, 60)),
        _place("B", 1, 1, "S", rect(0, 60, 20, 80)),
    ]
    return {"markers": [{"marker_id": 1, "spreads": list(spreads)}], "placements": pls}


def test_quantity_sets_ok_and_mutations():
    assert run(QTY_IN, _qty_res())["ok"]
    r = _qty_res()
    r["placements"].pop(1)  # missing second A
    assert "incomplete_set" in codes(run(QTY_IN, r))
    r = _qty_res()
    r["placements"].pop()  # missing B
    assert "incomplete_set" in codes(run(QTY_IN, r))
    r = _qty_res()
    r["placements"].append(_place("B", 1, 1, "S", rect(0, 80, 20, 100)))  # extra B in set
    assert "incomplete_set" in codes(run(QTY_IN, r))


def test_order_must_match_exactly():
    assert "order_mismatch" in codes(run(QTY_IN, _qty_res((4,))))
    assert "order_mismatch" in codes(run(QTY_IN, _qty_res((2,))))
    assert run(QTY_IN, _qty_res((2, 1)))["ok"]
    assert run(QTY_IN, _qty_res((1, 1, 1)))["ok"]


def test_size_absent_from_order_must_be_zero():
    inp = D(EX1_IN)
    del inp["order"]["M"]
    assert "order_mismatch" in codes(run(inp, EX1_OUT))
    inp["order"]["M"] = 0
    assert "order_mismatch" in codes(run(inp, EX1_OUT))
    # order lists size with positive qty but nothing produced
    inp = D(EX1_IN)
    assert "order_mismatch" in codes(
        run(inp, {"markers": [{"marker_id": 1, "spreads": [30]}], "placements": EX1_OUT["placements"][:2]})
    )


def test_mixed_size_set():
    r = D(EX1_OUT)
    r["placements"][2]["set_id"] = 2  # M piece into the same set as S
    v = run(EX1_IN, r)
    assert "mixed_size_set" in codes(v) and not v["ok"]


def test_same_set_id_in_different_markers_is_independent():
    assert run(EX2_IN, EX2_OUT)["ok"]


# --------------------------------------------------------------------- CLI
def test_cli(tmp_path, capsys):
    a, b = tmp_path / "i.json", tmp_path / "r.json"
    a.write_text(json.dumps(EX1_IN))
    b.write_text(json.dumps(EX1_OUT))
    assert main([str(a), str(b), "--mode", "per_set"]) == 0
    assert main([str(a), str(b), "--mode", "one_way"]) == 1
    assert main([str(a), str(b), "--mode", "free", "--max-length", "100"]) == 1
    assert main([str(a), str(tmp_path / "missing.json")]) == 1
    out = capsys.readouterr().out
    assert '"ok": false' in out


# ------------------------------------------------------------- performance
def _synthetic_marker(fname, size="S", target=300):
    with open(os.path.join(DATA, fname)) as f:
        inp = json.load(f)
    pcs = [p for p in inp["pieces"] if p["size"] == size]
    # shelf-pack bounding boxes (guaranteed disjoint), 6 piece layers worth of sets
    placements, set_id, x, y, rowh, n = [], 0, 0.0, 0.0, 0.0, 0
    W = inp["W"]
    while n < target:
        set_id += 1
        for p in pcs:
            for _ in range(p["quantity"]):
                V = p["vertices"]
                x0 = min(v[0] for v in V)
                x1 = max(v[0] for v in V)
                y0 = min(v[1] for v in V)
                y1 = max(v[1] for v in V)
                if y + (y1 - y0) > W:
                    y, x, rowh = 0.0, x + rowh, 0.0
                tx, ty = x - x0, y - y0
                y += y1 - y0
                rowh = max(rowh, x1 - x0)
                placements.append(
                    {
                        "marker_id": 1,
                        "set_id": set_id,
                        "size": size,
                        "piece_id": p["id"],
                        "vertices": [[a + tx, b + ty] for a, b in V],
                    }
                )
                n += 1
    sets = set_id
    inp2 = D(inp)
    inp2["order"] = {size: sets}
    inp2["pieces"] = pcs
    return inp2, {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": placements}


def test_performance_real_pieces():
    inp, res = _synthetic_marker("IN51.json", target=300)  # up to 119 vertices
    t = time.time()
    v = run(inp, res)
    dt = time.time() - t
    assert v["ok"], v["errors"][:3]
    assert len(res["placements"]) >= 300
    assert dt < 2.5, dt


def test_performance_many_overlapping_pairs():
    # every piece duplicated 0.3 mm away: 300 real intersections + depth estimation
    inp, res = _synthetic_marker("9968.json", target=300)
    for p in list(res["placements"]):
        q = D(p)
        q["set_id"] += 1000
        q["vertices"] = [[x + 0.3, y + 0.3] for x, y in q["vertices"]]
        res["placements"].append(q)
    t = time.time()
    v = run(inp, res)
    assert time.time() - t < 3.0
    assert not v["ok"] and "overlap" in codes(v)
