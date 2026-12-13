"""validate.py vs the ORIGINAL demo-checker worker (node oracle) on valid/invalid layouts."""
import copy
import math
import os
import random
import time

import numpy as np
import pytest

from nesting import Solution, load_instance
from nesting.geometry import bbox, rotate
from nesting.instance import instance_from_dict
from nesting.oracle import oracle_check_many
from nesting.solution import materialise, Placement
from nesting.validate import validate, exact_polygon_distance, fit_rigid

DATA = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
SQ = [[10, 20], [110, 20], [110, 120], [10, 120]]          # 100x100 square, not at origin
TRI = [[0, 0], [80, 0], [0, 60]]


def sq_inst(qty=2, extra=None):
    ps = [{"id": "S", "quantity": qty, "vertices": SQ}]
    if extra:
        ps += extra
    return instance_from_dict({"L": 6000, "W": 1500, "pieces": ps}, "sq")


def both(inst, out):
    v = validate(inst, out)
    o = oracle_check_many([(inst, out)])[0]
    return v, o


def agree(inst, out, expect=None):
    v, o = both(inst, out)
    assert v["valid"] == o["valid"], (v["errors"][:3], o)
    if expect is not None:
        assert v["valid"] == expect, (v["errors"][:3], o)
    if v["valid"]:
        assert v["n"] == o["n"]
        assert abs(v["WA"] - o["WA"]) < 1e-3 and abs(v["util"] - o["util"]) < 1e-9
    return v, o


def two_squares(gap, theta):
    inst = sq_inst()
    sol = Solution()
    sol.add(1, 0, theta, 1000.0, 700.0)
    d = 100.0 + gap
    sol.add(1, 0, theta, 1000.0 + d * math.cos(theta), 700.0 + d * math.sin(theta))
    return inst, sol.to_json_dict(inst)


@pytest.mark.parametrize("theta", [0.0, 0.3, 1.2345, math.pi / 2, 2.5, 4.0, -0.7])
@pytest.mark.parametrize("gap,ok", [(0.0, False), (0.5, False), (0.9999989, False), (0.9999991, True),
                                     (1.0, True), (1.3, True), (-5.0, False)])
def test_gap_threshold(theta, gap, ok):
    inst, out = two_squares(gap, theta)
    agree(inst, out, ok)


def test_gap_threshold_diagonal_corner():
    # rotate 45deg, corner-to-corner style: two squares offset diagonally
    inst = sq_inst()
    for gap, ok in [(0.9999989, False), (0.9999991, True)]:
        sol = Solution()
        sol.add(1, 0, 0.0, 1000.0, 700.0)
        # corner of piece 1 at (+50,+50) from centroid -> piece 2 corner placed gap away along diagonal
        s = gap / math.sqrt(2)
        sol.add(1, 0, 0.0, 1000.0 + 100 + s, 700.0 + 100 + s)
        agree(inst, sol.to_json_dict(inst), ok)


@pytest.mark.parametrize("theta", [0.0, 0.77, 2.2])
def test_bounds(theta):
    inst = sq_inst(qty=1)
    t = inst.pieces[0]

    def at(side, target):
        pl = Placement(1, 0, theta, 0.0, 0.0)
        b = bbox(materialise(inst, pl))
        if side == "minx":
            pl = pl._replace(tx=target - b[0], ty=500 - b[1])
        elif side == "miny":
            pl = pl._replace(tx=500 - b[0], ty=target - b[1])
        elif side == "maxx":
            pl = pl._replace(tx=target - b[2], ty=500 - b[1])
        else:
            pl = pl._replace(tx=500 - b[0], ty=target - b[3])
        return Solution([pl]).to_json_dict(inst)

    for side, base in [("minx", 0), ("miny", 0), ("maxx", 6000), ("maxy", 1500)]:
        sgn = -1 if side.startswith("min") else 1
        agree(inst, at(side, base), True)
        agree(inst, at(side, base + sgn * 5e-7), True)
        agree(inst, at(side, base + sgn * 2e-6), False)
        agree(inst, at(side, base + sgn * 50), False)
        agree(inst, at(side, base - sgn * 3), True)


def test_kit_completeness():
    inst = sq_inst(qty=2)
    sol = Solution()
    for s in (1, 2):
        for k in range(2):
            sol.add(s, 0, 0.4, 500.0 + 300 * k, 300.0 + 300 * s)
    out = sol.to_json_dict(inst)
    v, o = agree(inst, out, True)
    assert v["n"] == 2
    bad = copy.deepcopy(out)
    bad["placements"].pop()                       # incomplete second set
    v, o = agree(inst, bad, False)
    assert "INCOMPLETE_KIT" in v["error_codes"] and "INCOMPLETE_KIT" in o["codes"]
    bad = copy.deepcopy(out)
    bad["placements"][0]["set_id"] = 2            # set 2 has 3, set 1 has 1
    agree(inst, bad, False)
    bad = copy.deepcopy(out)
    bad["placements"][0]["piece_id"] = "nope"
    v, _ = both(inst, bad)
    assert not v["valid"] and "UNKNOWN_PIECE" in v["error_codes"]
    # incomplete set among several complete ones invalidates everything, n=0
    assert v["n"] == 0


def test_rigid_fit_rejects_mirror_and_noise():
    inst = sq_inst(qty=1, extra=[{"id": "T", "quantity": 1, "vertices": TRI}])
    sol = Solution([Placement(1, 0, 0.3, 500, 500), Placement(1, 1, 1.1, 900, 500)])
    out = sol.to_json_dict(inst)
    assert validate(inst, out)["valid"]
    # mirror the triangle (x -> -x about its own centre)
    m = copy.deepcopy(out)
    v = np.array(m["placements"][1]["vertices"])
    v[:, 0] = 2 * v[:, 0].mean() - v[:, 0]
    m["placements"][1]["vertices"] = v.tolist()
    r = validate(inst, m)
    assert not r["valid"] and "NOT_RIGID" in r["error_codes"]
    # 1e-5 noise on one vertex
    m = copy.deepcopy(out)
    m["placements"][1]["vertices"][0][0] += 1e-4
    assert not validate(inst, m)["valid"]
    # 1e-8 noise OK
    m = copy.deepcopy(out)
    m["placements"][1]["vertices"][0][0] += 1e-8
    assert validate(inst, m)["valid"]
    # cyclic shift of vertex order of an asymmetric piece is NOT a rigid copy "in order"
    m = copy.deepcopy(out)
    vv = m["placements"][1]["vertices"]
    m["placements"][1]["vertices"] = vv[1:] + vv[:1]
    r = validate(inst, m)
    assert not r["valid"] and "NOT_RIGID" in r["error_codes"]
    m = copy.deepcopy(out)
    m["placements"][1]["vertices"] = vv[:2]
    assert not validate(inst, m)["valid"]


def test_circles():
    inst = instance_from_dict({"L": 6000, "W": 1500, "pieces": [
        {"id": "C", "quantity": 2, "radius": 30}, {"id": "T", "quantity": 1, "vertices": TRI}]}, "circ")
    for gap, ok in [(0.9999989, False), (0.9999991, True), (1.0, True), (0.0, False), (-10, False)]:
        sol = Solution([Placement(1, 0, 0, 500, 500), Placement(1, 0, 0, 500 + 60 + gap, 500),
                        Placement(1, 1, 0.5, 2000, 600)])
        agree(inst, sol.to_json_dict(inst), ok)
    # circle vs polygon: triangle hypotenuse distance to the circle centre
    for theta in (0.0, 1.0, 3.0):
        base = Solution([Placement(1, 1, theta, 2000, 600)])
        poly = materialise(inst, base.placements[0])
        # outward unit normal of the hypotenuse (edge 1->2 of TRI) in the placed frame
        e = poly[2] - poly[1]
        nrm = np.array([e[1], e[0] * -1]) / np.linalg.norm(e)
        mid = (poly[1] + poly[2]) / 2
        if np.dot(nrm, mid - poly.mean(0)) < 0:
            nrm = -nrm
        for gap, ok in [(0.9999989, False), (0.9999991, True), (2.0, True), (0.0, False)]:
            c = mid + nrm * (30 + gap)
            sol = Solution([Placement(1, 0, 0, *c), Placement(1, 0, 0, 4000, 1000), base.placements[0]])
            agree(inst, sol.to_json_dict(inst), ok)
    # circle fully inside bounds / out of bounds
    sol = Solution([Placement(1, 0, 0, 30, 30), Placement(1, 0, 0, 100, 30), Placement(1, 1, 0, 2000, 600)])
    agree(inst, sol.to_json_dict(inst), True)
    sol = Solution([Placement(1, 0, 0, 29, 30), Placement(1, 0, 0, 100, 30), Placement(1, 1, 0, 2000, 600)])
    agree(inst, sol.to_json_dict(inst), False)


def _rot_shelf(inst, rng, spacing=1.001, scale_gap=1.0):
    """valid layout with arbitrary rotations: bbox shelf of rotated polygons, whole sets."""
    sol = Solution()
    x = y = rowh = 0.0
    sid = 0
    full = False
    while not full:
        placed, cx, cy, ch = [], x, y, rowh
        for t in inst.pieces:
            for _ in range(t.quantity):
                th = 0.0 if t.is_circle else rng.uniform(0, 2 * math.pi)
                pl = Placement(0, t.index, th, 0.0, 0.0)
                if t.is_circle:
                    b = (-t.radius, -t.radius, t.radius, t.radius)
                else:
                    b = bbox(materialise(inst, pl))
                w, h = b[2] - b[0], b[3] - b[1]
                if cx + w > inst.L:
                    cx, cy, ch = 0.0, cy + ch + spacing * scale_gap, 0.0
                if cy + h > inst.W:
                    full = True
                    break
                placed.append(pl._replace(tx=cx - b[0], ty=cy - b[1]))
                cx += w + spacing * scale_gap
                ch = max(ch, h)
            if full:
                break
        if full:
            break
        sid += 1
        sol.placements += [p._replace(set_id=sid) for p in placed]
        x, y, rowh = cx, cy, ch
    return sol


@pytest.mark.parametrize("name", ["set_000000", "set_000033", "set_000041", "set_000070", "set_000123", "set_000500"])
def test_random_real_layouts(name):
    inst = load_instance(os.path.join(DATA, name + ".json"))
    rng = random.Random(hash(name) & 0xFFFF)
    sol = _rot_shelf(inst, rng)
    assert sol.n_sets >= 1
    out = sol.to_json_dict(inst)
    v, o = agree(inst, out, True)
    assert abs(v["min_gap_found"] - 1.001) < 0.5 or v["min_gap_found"] > 1.0
    # mutations
    cases = []
    for k in range(12):
        m = copy.deepcopy(out)
        pls = m["placements"]
        i = rng.randrange(len(pls))
        kind = rng.choice(["shift_small", "shift_big", "dup", "oob", "drop", "swap_set"])
        if kind in ("shift_small", "shift_big", "oob") and "vertices" in pls[i]:
            vs = pls[i]["vertices"]
            if kind == "oob":
                mn = min(v[0] for v in vs)
                dx, dy = -mn - rng.choice([2e-6, 5e-7, 1e-3, 20.0]), 0.0
            else:
                r = 30 if kind == "shift_small" else 400
                dx, dy = rng.uniform(-r, r), rng.uniform(-r, r)
            for vtx in vs:
                vtx[0] += dx
                vtx[1] += dy
        elif kind == "dup":
            pls.append(copy.deepcopy(pls[i]))
        elif kind == "drop":
            pls.pop(i)
        elif kind == "swap_set":
            pls[i]["set_id"] += 1
        cases.append(m)
    res = oracle_check_many([(inst, m) for m in cases])
    nvalid = 0
    for m, o in zip(cases, res):
        v = validate(inst, m)
        assert v["valid"] == o["valid"], (v["errors"][:2], o)
        # same error classes
        assert {c for c in v["error_codes"] if c != "NOT_RIGID"} == set(o["codes"]), (v["error_codes"], o["codes"])
        vx = validate(inst, m, method="exact")
        assert vx["valid"] == v["valid"]
        nvalid += v["valid"]
    assert nvalid < len(cases)   # mutations did produce invalid layouts


def test_exact_narrow_phase_matches_shapely():
    import shapely
    rng = np.random.default_rng(1)
    for _ in range(300):
        def blob():
            ang = np.sort(rng.uniform(0, 2 * np.pi, 7))
            r = rng.uniform(20, 60, 7)
            return np.stack([r * np.cos(ang), r * np.sin(ang)], 1) + rng.uniform(-60, 60, 2)
        A, B = blob(), blob()
        pa, pb = shapely.Polygon(A), shapely.Polygon(B)
        if not (pa.is_valid and pb.is_valid):
            continue
        assert abs(exact_polygon_distance(A, B) - pa.distance(pb)) < 1e-9


def test_json_roundtrip_and_format(tmp_path):
    inst = load_instance(os.path.join(DATA, "set_000033.json"))
    sol = _rot_shelf(inst, random.Random(3))
    p = tmp_path / "o.json"
    sol.write_json(inst, str(p))
    txt = p.read_text()
    assert "e-" not in txt and "e+" not in txt
    assert '"piece_id":"piece0"' in txt and '"set_id":1' in txt
    back = Solution.read_json(inst, str(p))
    assert len(back.placements) == len(sol.placements)
    for a, b in zip(sol.placements, back.placements):
        assert math.isclose(math.cos(a.theta), math.cos(b.theta), abs_tol=1e-8)
        assert abs(a.tx - b.tx) < 1e-7 and abs(a.ty - b.ty) < 1e-7
    assert validate(inst, str(p))["valid"]


def test_speed_1500_pieces():
    """1500 densely packed pieces (neighbours 1.2 mm apart), 60-gons rotated randomly."""
    R = 14.0
    ngon = [[R * math.cos(2 * math.pi * k / 60), R * math.sin(2 * math.pi * k / 60)] for k in range(60)]
    inst = instance_from_dict({"L": 6000, "W": 1500, "pieces": [
        {"id": "a", "quantity": 3, "vertices": ngon},
        {"id": "b", "quantity": 2, "vertices": [[0, 0], [20, 0], [20, 14], [0, 14]]},
        {"id": "c", "quantity": 1, "radius": 14}]}, "many")
    rng = random.Random(5)
    sol = Solution()
    pitch = 2 * R + 1.2
    cells = [(i, j) for j in range(50) for i in range(200)]
    types = [0, 0, 0, 2, 0, 0]       # b (square 20x14) would not fit the pitch: use only a/c here
    sol_sets = 0
    k = 0
    while k + 6 <= 1500:
        sol_sets += 1
        for ti in types:
            i, j = cells[k]
            k += 1
            sol.add(sol_sets, ti, rng.uniform(0, 6.28), R + 0.5 + pitch * i, R + 0.5 + pitch * j)
    inst.pieces[0].quantity = 5   # types used: 5 x a + 1 x c per set; drop b from the kit
    inst = instance_from_dict({"L": 6000, "W": 1500, "pieces": [
        {"id": "a", "quantity": 5, "vertices": ngon}, {"id": "c", "quantity": 1, "radius": 14}]}, "many")
    sol = Solution([p._replace(type_index=(0 if p.type_index == 0 else 1)) for p in sol.placements])
    out = sol.to_json_dict(inst)
    t0 = time.time()
    v = validate(inst, out)
    dt = time.time() - t0
    t0 = time.time()
    vx = validate(inst, out, method="exact")
    dtx = time.time() - t0
    print(f"validate {len(out['placements'])} pieces in {dt:.2f}s (exact narrow phase everywhere: {dtx:.2f}s), "
          f"pairs={v['n_pairs_checked']}, min_gap={v['min_gap_found']:.6f}")
    assert v["valid"], v["errors"][:3]
    assert v["n_pairs_checked"] > 2000
    assert vx["valid"]
    assert dt < 5.0
    o = oracle_check_many([(inst, out)])[0]
    assert o["valid"] and o["n"] == v["n"]
    # now squeeze one pair below the threshold: both must flag it
    bad = copy.deepcopy(out)
    for vtx in bad["placements"][7]["vertices"] if "vertices" in bad["placements"][7] else []:
        vtx[0] -= 0.5
    if "vertices" not in bad["placements"][7]:
        bad["placements"][7]["center"][0] -= 0.5
    assert not validate(inst, bad)["valid"]
    assert not oracle_check_many([(inst, bad)])[0]["valid"]
