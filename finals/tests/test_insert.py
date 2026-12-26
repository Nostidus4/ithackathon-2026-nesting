"""Valid insertion (server/insert.py, #74): exact no-fit polygons, real shortening of a loose layout, locked pieces, validity."""
import json, math, random
from pathlib import Path
import pytest
pytest.importorskip("shapely")
import numpy as np, shapely
from shapely.affinity import translate
from shapely.geometry import Polygon
from server import insert
from server.core import Order, build_items, length, max_overlap, to_placements

DATA = Path(__file__).resolve().parents[1] / "data"


def loose(name="228", counts=None, mode="free"):
    """A valid but wasteful layout: bounding boxes side by side in columns."""
    o = Order.parse(json.loads((DATA / f"{name}.json").read_text()), name); it = build_items(o, counts or {"S": 1}, mode); sh = insert.Shapes(it)
    placed = []; x = y = w = 0.0
    for i, t in enumerate(it):
        for _ in t.slots:
            d = int(t.angles[0]); b = sh.bounds(i, d)
            if y + b[3] - b[1] > o.W: x += w + 1; y = w = 0.0
            placed.append((i, d, x - b[0], y - b[1])); y += b[3] - b[1] + 1; w = max(w, b[2] - b[0])
    return o, it, placed


def valid(o, it, placed):
    pl = to_placements(it, placed); ov, out = max_overlap(pl, o.W)
    assert max(ov, out) <= .006 and len(pl) == sum(len(t.slots) for t in it)
    return length(pl)


def test_nfp_matches_direct_overlap():
    o, it, _ = loose(counts={"S": 1, "XL": 1}); sh = insert.Shapes(it); rnd = random.Random(1)
    for _ in range(150):
        i, j, di, dj = rnd.randrange(len(it)), rnd.randrange(len(it)), rnd.choice([0, 180]), rnd.choice([0, 180])
        g = sh.nfp(i, di, j, dj); b = g.bounds; p = shapely.Point(rnd.uniform(b[0] - 20, b[2] + 20), rnd.uniform(b[1] - 20, b[3] + 20))
        if g.boundary.distance(p) < .01: continue
        A = Polygon(sh.v[sh.key[i]] * (-1 if di else 1)).buffer(0); B = Polygon(sh.v[sh.key[j]] * (-1 if dj else 1)).buffer(0)
        assert g.contains(p) == (A.intersection(translate(B, p.x, p.y)).area > 1e-6)


def test_insertion_alone_shortens_a_loose_layout(monkeypatch):
    monkeypatch.setattr(insert.polish, "slp", lambda items, P, W, **k: (P, math.inf, []))      # insertion without the LP
    o, it, placed = loose(); L0 = valid(o, it, placed)
    P, L, st = insert.insert(it, placed, o.W, seconds=8, seed=1, slp_seconds=.1)
    assert abs(valid(o, it, P) - L) < 1e-3 and L < .9 * L0 and st["shorten"][1] > 0


def test_locked_pieces_and_fixed_angles():
    o, it, placed = loose(mode="one_way"); L0 = valid(o, it, placed); locked = (0, 3)
    P, L, _ = insert.insert(it, placed, o.W, seconds=4, seed=2, pinned=locked, slp_seconds=.1)
    x0 = placed[0][2] - P[0][2]                                  # the layout is only shifted to start at x = 0
    for k in locked: assert P[k][2] == pytest.approx(placed[k][2] - x0) and P[k][3] == pytest.approx(placed[k][3])
    assert valid(o, it, P) <= L0 + 1e-6 and all(p[1] == 0 for p in P)


def test_overlapping_input_is_refused():
    o, it, placed = loose(); a = list(placed); a[1] = (a[1][0], a[1][1], a[0][2] + 5, a[0][3] + 5)
    with pytest.raises(ValueError): insert.insert(it, a, o.W, seconds=1)
