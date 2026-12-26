"""F22 level 1 (experiments/f22_order.py): valid start layouts in all modes, never worse than the start order, on time."""
import json, sys, time
from collections import Counter
from pathlib import Path
import numpy as np
import pytest
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "experiments"))
from f22_order import Decoder, raster, search, warm      # noqa: E402
from server.core import Item, Order, build_items, length, max_overlap, to_placements      # noqa: E402


def load(name): return Order.parse(json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8")), name)


def check(o, items, L, placed):
    assert Counter(p[0] for p in placed) == {i: len(it.slots) for i, it in enumerate(items)}
    assert all(a in items[i].angles for i, a, *_ in placed)
    pl = to_placements(items, placed); ov, out = max_overlap(pl, o.W)
    assert ov <= .006 and out <= .006 and L == pytest.approx(length(pl), abs=1e-6)
    assert min(x for q in to_placements(items, placed, shift=False) for x, _ in q["vertices"]) == pytest.approx(0, abs=1e-6)


@pytest.mark.parametrize("name", ["228", "9968", "44720"])
@pytest.mark.parametrize("mode", ["free", "per_set", "one_way"])
def test_valid_on_real_data_and_never_worse_than_the_start(name, mode):
    o = load(name); n = {s: 1 for s in o.sizes[:2]}; n[o.sizes[0]] = 2; st = {}
    items = build_items(o, n, mode, {o.sizes[0]: 1}); L, placed = search(o, items, 4, 1, st); check(o, items, L, placed)
    assert L <= min(st["starts"]) + 1e-6 and st["decodes"] > len(st["starts"])
    w = warm(L, placed, items); assert w["strip_width"] == pytest.approx(L + .05) and len(w["items"]) == len(placed)


def test_fixed_angles_are_kept():
    o = load("228"); s = o.sizes[0]; rot = {(s, p["id"]): 180 * (k % 2) for k, p in enumerate(o.by_size[s])}
    items = build_items(o, {s: 2}, "free", None, rot); L, placed = search(o, items, 2); check(o, items, L, placed)


@pytest.mark.parametrize("seconds", [.05, 3])
def test_wall_clock(seconds):
    """A tiny budget still returns a layout: only the first decode may run over (generous slack: the machine is shared)."""
    o = load("228"); items = build_items(o, {o.sizes[0]: 2}, "free"); t = time.time(); L, placed = search(o, items, seconds); used = time.time() - t
    check(o, items, L, placed); assert used < seconds + (3 if seconds < 1 else .5)


def test_decode_is_deterministic_and_a_kept_prefix_changes_nothing():
    o = load("9968"); D = Decoder(o, build_items(o, {o.sizes[0]: 2}, "free")); od = next(D.starts()); a = D.decode(od); assert D.decode(od) == a
    r = np.random.default_rng(0)
    for _ in range(25):                                    # as in the annealing: accepted and refused changes, cached maps of the prefix
        i, j = sorted(int(v) for v in r.integers(len(od), size=2)); new = list(od); new[i], new[j] = new[j], new[i]
        b = D.decode(new, a[2][:i]); fresh = Decoder(o, D.items).decode(new) if r.random() < .3 else b; assert b == fresh
        if r.random() < .5: od, a = new, b; D.forget(i)


def test_holes_and_notches_are_filled():
    """A U-shaped piece (opening to the right), then a block that fits its notch: the length must not grow."""
    U = [[0, 0], [100, 0], [100, 30], [30, 30], [30, 70], [100, 70], [100, 100], [0, 100]]; B = [[0, 0], [60, 0], [60, 40], [0, 40]]
    o = Order(100.0, {"S": 1}, []); items = [Item("S", {"id": k, "vertices": v}, [0.0], [1]) for k, v in (("U", U), ("B", B))]
    L, placed = search(o, items, .5); check(o, items, L, placed); assert L == pytest.approx(100)


def test_raster_is_conservative():
    from shapely import box
    from shapely.geometry import Polygon
    v = np.array([[0, 0], [31.3, 4.2], [25, 20], [40.1, 33], [12, 18.7], [3, 39]]); R = raster(v, 2.5); P = Polygon(v)
    for i in range(R.shape[0]):
        for j in range(R.shape[1]):
            A = P.intersection(box(2.5 * i, 2.5 * j, 2.5 * i + 2.5, 2.5 * j + 2.5)).area
            assert R[i, j] == (A > 1e-9)
