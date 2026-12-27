"""record.py turn (issue F33): exam result -> engine frame round trip, and the turned result is valid in per_set mode (fake engine)."""

import json, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))
import record
from server import core
from server.core import Order, build_items, to_placements
from server.validate import validate

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
RAW = {
    "W": 1500,
    "order": {"S": 2, "M": 2},
    "pieces": [
        {"id": i, "size": s, "quantity": q, "vertices": RECT(w + 40 * (s == "M"), h)}
        for s in "SM"
        for i, w, h, q in (("body", 600, 400, 1), ("sleeve", 300, 200, 2))
    ],
}
O = Order.parse(RAW, "t")


def free_result(turned=True):
    """One marker with all 4 sets, in a row (valid), with some pieces at 180 degrees."""
    n = (2, 2)
    items = build_items(O, dict(zip(O.sizes, n)), "free")
    x = 0.0
    placed = []
    for i, it in enumerate(items):
        w = max(a for a, _ in it.piece["vertices"])
        for c in range(len(it.slots)):
            d = 180.0 if turned and (i + c) % 2 else 0.0
            placed.append((i, d, x + (w if d else 0), 400.0 if d else 0.0))
            x += w + 5
    return {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": to_placements(items, placed, 1)}


def test_frame_round_trip():
    res = free_result()
    fr = record.frame(O, res)
    ((n, c),) = fr.items()
    assert n == (2, 2) and c["v"] == 1
    items = build_items(O, dict(zip(O.sizes, n)), "free")
    back = to_placements(items, c["placed"], 1)
    assert sorted((q["size"], q["piece_id"], q["rotation"]) for q in back) == sorted(
        (q["size"], q["piece_id"], q["rotation"]) for q in res["placements"]
    )
    key = lambda q: (
        q["size"],
        q["piece_id"],
        q["rotation"],
        round(q["vertices"][0][0], 3),
        round(q["vertices"][0][1], 3),
    )
    assert (
        sorted(map(key, back)) == sorted(map(key, res["placements"]))
        and abs(c["L"] - max(x for q in res["placements"] for x, _ in q["vertices"])) < 1e-6
    )


def test_frame_refuses_a_foreign_outline():
    res = free_result()
    res["placements"][0]["vertices"][1][1] += 50
    with pytest.raises(ValueError):
        record.frame(O, res)


def test_splits_best_first_and_in_range():
    fr = record.frame(O, free_result())
    ((n, c),) = fr.items()
    sp = record.splits(O, n, c["placed"], 4)
    assert len(sp) == 4 and len(set(sp)) == 4 and all(0 <= f[i] <= n[i] for f in sp for i in range(2))


def test_turned_result_is_per_set_valid(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py"))
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    res = record.turn_order(RAW, O, free_result(), 2.0, 6.0, 1)
    assert res is not None and validate(RAW, res, "per_set", {})["ok"]
    for m in res["markers"]:  # one direction per set
        dirs = {}
        for q in res["placements"]:
            if q["marker_id"] == m["marker_id"]:
                dirs.setdefault(q["set_id"], set()).add(q["rotation"])
        assert all(len(d) == 1 for d in dirs.values())
