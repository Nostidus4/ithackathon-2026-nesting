"""Pieces the engine cannot take as they are: as high as the cloth, touching or crossing themselves, far from the origin.
The engine gets an outline of its own; everything outside MarkerRun keeps the original vertices. The last tests need the real engine."""

import glob, json, math, os
from pathlib import Path
import numpy as np
import pytest
import shapely
from shapely.geometry import Polygon
from server import core
from server.core import (
    MarkerRun,
    Order,
    build_items,
    engine_instance,
    engine_shape,
    max_overlap,
    outline,
    solid,
    to_placements,
)
from server.planner import Planner
from server.polish import slp
from server.runner import run_job
from server.validate import _marker_overlaps, _to_polygon

DATA = sorted(glob.glob(str(Path(__file__).resolve().parents[1] / "data/*.json")))
REAL = os.environ.get("ENGINE_BIN", str(core.ROOT / "engine/target/release/marker"))
real_engine = pytest.mark.skipif(not os.access(REAL, os.X_OK), reason="needs the Rust engine (ENGINE_BIN)")
W = 1500


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def moved(v, dx, dy):
    return [[x + dx, y + dy] for x, y in v]


KEYHOLE = [
    [0, 0],
    [300, 0],
    [300, 300],
    [0, 300],
    [0, 150],
    [100, 150],
    [100, 200],
    [200, 200],
    [200, 100],
    [100, 100],
    [100, 150],
    [0, 150],
]
SELFTOUCH = [[0, 0], [200, 0], [200, 200], [0, 200], [0, 100], [50, 150], [150, 100], [50, 50], [0, 100]]
BOWTIE = [[0, 0], [200, 100], [200, 0], [0, 110]]
STAR = [
    [round(200 * math.cos(math.pi * (0.5 + 0.8 * i)), 3), round(200 * math.sin(math.pi * (0.5 + 0.8 * i)), 3)]
    for i in range(5)
]  # its middle is wound twice
SPIKE = [[0, 0], [100, 0], [100, 50], [180, 50], [100, 50], [100, 100], [0, 100]]  # goes out and back on one line
NEARGAP = [
    [0, 0],
    [300, 0],
    [300, 300],
    [0, 300],
    [0, 150.00001],
    [100, 150.00001],
    [100, 200],
    [200, 200],
    [200, 100],
    [100, 100],
    [100, 150],
    [0, 150],
]
REDRAWN = {
    "keyhole": KEYHOLE,
    "selftouch": SELFTOUCH,
    "bowtie": BOWTIE,
    "star": STAR,
    "spike": SPIKE,
    "neargap": NEARGAP,
}
CASES = {
    **REDRAWN,
    "fullwidth": rect(80, W),
    "fullwidth+": rect(80, W + 0.008),
    "far": moved([[0, 0], [300, 20], [260, 200], [10, 170]], 1e6, -1e6),
    "far-keyhole": moved(KEYHOLE, 1e6, 1e6),
}


def order(v, W=W):
    return Order.parse(
        {
            "W": W,
            "order": {"S": 2},
            "pieces": [
                {"id": "Z", "size": "S", "quantity": 1, "vertices": v},
                {"id": "R", "size": "S", "quantity": 1, "vertices": rect(200, 90)},
            ],
        }
    )


@pytest.mark.parametrize("path", DATA, ids=lambda p: Path(p).stem)
def test_ordinary_pieces_reach_the_engine_unchanged(path):
    o = Order.parse(json.load(open(path, encoding="utf-8-sig")))
    for mode in core.MODES:
        items = build_items(o, {s: 2 for s in o.sizes}, mode, {s: 1 for s in o.sizes})
        warm = {"strip_width": 9.0, "items": [(0, 180.0, 1.1, 2.2)]}
        before = {
            "name": "m",
            "strip_height": o.W,
            "items": [
                {
                    "id": i,
                    "demand": len(it.slots),
                    "orientation": {"rotation": {"mode": "discrete", "angles": it.angles}},
                    "shape": {"type": "simple_polygon", "data": it.piece["vertices"]},
                    "min_quality": None,
                }
                for i, it in enumerate(items)
            ],
        }
        assert json.dumps(engine_instance(o, items)) == json.dumps(before)
        assert MarkerRun(o, items, 1, warm=warm).job["warm"] is warm
    assert all(outline(p["vertices"]) is p["vertices"] for p in o.pieces)


@pytest.mark.parametrize("name", REDRAWN)
def test_redrawn_outline_is_simple_and_covers_the_piece(name):
    v = REDRAWN[name]
    g = Polygon(outline(v))
    s = solid(v)
    assert g.is_valid and not g.interiors and core._engine_takes(outline(v))
    assert s.difference(g).area < 0.5 and s.difference(g.buffer(0.004)).area < 1e-6  # at most a slit is missing
    assert abs(g.area - s.area) < 3
    assert np.allclose(g.bounds, shapely.multipoints(v).bounds, atol=0.006)


def test_holes_stay_usable_and_crossing_outlines_count_in_full():
    assert Polygon(outline(KEYHOLE)).area == pytest.approx(80000, abs=1)
    assert (
        solid(BOWTIE).area == pytest.approx(shapely.make_valid(Polygon(BOWTIE)).area)
        and core.area(BOWTIE) < solid(BOWTIE).area
    )
    assert solid(STAR).area > shapely.make_valid(Polygon(STAR)).area + 1000  # even-odd rule leaves the middle out
    assert solid(rect(3, 2)).equals(Polygon(rect(3, 2)))


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("deg", (0, 180, 180.00001, -180))
def test_engine_frame_round_trip(name, deg):
    """The engine's outline lies where the original lies, and a layout survives the way in and out."""
    v = CASES[name]
    s = engine_shape(v, W)
    r = -1 if round(deg) % 360 else 1
    ys = [r * y for _, y in v]
    ty = W / 2 - (min(ys) + max(ys)) / 2
    placed = [(0, deg, 123.25, ty)]
    ((_, _, ex, ey),) = core._move([s], placed, W)
    a = np.array(s.data) * r + (ex, ey)
    b = np.array(v) * r + (123.25, ty)
    assert (
        np.allclose([a.min(0), a.max(0)], [b.min(0), b.max(0)], atol=0.006)
        and a[:, 1].min() >= -0.003
        and a[:, 1].max() <= W + 0.003
    )
    assert np.abs(np.array(s.data)).max() < 2 * W
    (back,) = core._move([s], [(0, deg, ex, ey)], W, back=True)
    assert np.allclose(back, placed[0], atol=1e-6)


@pytest.mark.parametrize("h", (1499.9995, 1500, 1500.009))
def test_piece_as_high_as_the_cloth_gets_room_and_stands_in_the_middle(h):
    v = moved(rect(80, h), 5, -70)
    s = engine_shape(v, W)
    ys = [y for _, y in s.data]
    assert 0.0009 < W - (max(ys) - min(ys)) < 0.005
    for deg, r in ((0.0, 1), (180.0, -1)):
        ((_, _, _, ty),) = core._move([s], [(0, deg, 0.0, 33.0)], W, back=True)
        got = [r * y + ty for _, y in v]
        assert min(got) == pytest.approx((W - h) / 2, abs=1e-6) and max(got) == pytest.approx((W + h) / 2, abs=1e-6)


def test_max_overlap_sees_what_the_validator_sees():
    """buffer(0) used to drop one half of a crossing outline."""
    for v in REDRAWN.values():
        for w in (rect(60, 40), v):
            for dx in range(-190, 300, 35):
                pl = [{"vertices": v}, {"vertices": moved(w, dx + 0.3, 21.7)}]
                theirs = max(
                    [d for *_, d, _ in _marker_overlaps([_to_polygon(np.array(q["vertices"], float)) for q in pl])],
                    default=0.0,
                )
                if theirs > 0.01:
                    assert max_overlap(pl, 1e4)[0] > 0.006


@pytest.mark.parametrize(
    "name", [n for n in CASES if n != "fullwidth+"]
)  # 0.004 mm outside on both sides is all polish.SAFE allows: that one stays as nested
def test_polish_and_concat_take_these_pieces(name):
    o = order(CASES[name])
    p = Planner(o, "free", {}, {}, 5)
    cols = []
    for n in ((1,), (2,)):
        items = p.items(n, ())
        x = 0.0
        placed = []
        for i, it in enumerate(items):
            v = np.array(it.piece["vertices"], float)
            lo, hi = v.min(0), v.max(0)
            for _ in it.slots:
                placed.append((i, 0.0, x - lo[0], (W - hi[1] - lo[1]) / 2))
                x += hi[0] - lo[0] + 2.0
        assert p.accept(n, (), placed), p.last_err
        better, length, _ = slp(items, placed, W, 2.0)
        assert length < x - 2.5  # the 2 mm gaps close
        assert p.accept(n, (), better), p.last_err
        cols.append(p.cols[n])
    p.accept((3,), (), p.concat(*cols)[1]["items"])
    assert (3,) in p.usable(), p.last_err


@real_engine
@pytest.mark.parametrize("mode", core.MODES)
@pytest.mark.parametrize(
    "name",
    ("fullwidth", "fullwidth+", "keyhole", "selftouch", "bowtie", "star", "spike", "neargap", "far", "far-keyhole"),
)
def test_real_engine_places_them(name, mode, monkeypatch):
    monkeypatch.setattr(core, "ENGINE", REAL)
    o = order(CASES[name])
    items = build_items(o, {"S": 2}, mode, {"S": 1})
    warm = None
    for _ in range(2):  # fresh, then again from its own layout
        run = MarkerRun(o, items, 0.6, 1, warm=warm)
        assert run.run(), run.err
        pl = to_placements(items, run.best[1])
        overlap, outside = max_overlap(pl, W)
        assert overlap <= 0.006 and outside <= 0.006
        warm = {"strip_width": run.best[0] + 0.05, "items": run.best[1]}


@real_engine
@pytest.mark.parametrize("mode", core.MODES)
def test_whole_job_with_every_defect(mode, monkeypatch):
    monkeypatch.setattr(core, "ENGINE", REAL)
    pieces = [
        {"id": n, "size": s, "quantity": 1, "vertices": v}
        for s in ("S", "M")
        for n, v in CASES.items()
        if n != "fullwidth+"
    ]
    job = run_job(
        {
            "kind": "plan",
            "mode": mode,
            "time_budget_s": 8,
            "input": {"W": W, "order": {"S": 6, "M": 4}, "pieces": pieces},
        }
    )
    assert job.status == "done", job.error
    assert all(p["validation"]["ok"] for p in job.plans), job.plans[0]["validation"]


@real_engine
def test_marker_and_renest_keep_locked_pieces(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", REAL)
    inp = {
        "W": W,
        "order": {"S": 2},
        "pieces": [
            {"id": n, "size": "S", "quantity": 1, "vertices": CASES[n]}
            for n in ("fullwidth", "far-keyhole", "bowtie", "far")
        ],
    }
    m = run_job({"kind": "marker", "mode": "free", "time_budget_s": 6, "input": inp, "counts": {"S": 2}})
    assert m.status == "done", m.error
    pl = m.plans[0]["markers"][0]["placements"]
    locked = [0, 1, 2, 3, 4]
    r = run_job(
        {"kind": "renest", "mode": "free", "time_budget_s": 5, "input": inp, "placements": pl[:-1], "locked": locked}
    )
    assert r.status == "done", r.error
    assert r.plans[0]["validation"]["ok"]
    got = {json.dumps(q["vertices"]) for q in r.plans[0]["markers"][0]["placements"]}
    assert all(json.dumps(pl[i]["vertices"]) in got for i in locked)
