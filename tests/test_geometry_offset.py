"""Opus review: outer_offset must keep its boundary >= r from the original polygon."""
import glob, json
import numpy as np
import shapely
from shapely.geometry import Polygon
from nesting.geometry import outer_offset

FILES = sorted(glob.glob("data/official_repo/train/*.json"))[::50]


def _dense_min_dist(P, O, k=20000):
    b = O.exterior
    pts = shapely.points(np.array([b.interpolate(t).coords[0] for t in np.linspace(0, b.length, k)]))
    return shapely.distance(P, pts).min()


def test_outer_offset_clearance_on_real_pieces():
    r = 0.5 + 1e-4
    worst = 1e9
    for f in FILES:
        for p in json.load(open(f))["pieces"]:
            P = Polygon(p["vertices"])
            O = Polygon(outer_offset(np.array(p["vertices"]), r))
            assert O.contains(P)
            worst = min(worst, O.exterior.distance(P.exterior), _dense_min_dist(P, O, 4000))
    assert worst >= r - 1e-9, worst
