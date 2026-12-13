"""oracle_repair: break exact-parallel edges so the demo checker's false positive disappears."""
import copy
import json
import math
import os

import numpy as np
import pytest
import shapely

from nesting import Solution, load_instance
from nesting.instance import instance_from_dict
from nesting.oracle import oracle_check_many
from nesting.solution import Placement, materialise
from nesting.validate import validate
from nesting.oracle_repair import repair, preventive_jitter, parse_flagged_pairs

ROOT = "/Users/mac/Documents/ITHackathon"
TRAIN = ROOT + "/data/official_repo/train"
H3 = ROOT + "/results/bench/h3/p3/set_000270/solution_ours.json"
P_SLANT = [[44.136, 0.0], [44.136, 19.387], [0.0, 19.387], [23.283, 0.0]]


def both(inst, out):
    return validate(inst, out, method="exact")["valid"], oracle_check_many([(inst, out)])[0]["valid"]


_SYN = []


def synthetic():
    """Two copies of a slanted quadrilateral, rot 0 and 180 deg, true gap ~5 mm, overlapping bboxes.
    The checker's parallel test is |cross|<=1e-12 on float coordinates, so whether a placement
    triggers it depends on rounding: scan a deterministic grid of offsets (one node call) and
    keep the candidate with gap closest to 5 mm that the oracle rejects but the exact validator accepts."""
    if _SYN:
        return _SYN[0]
    inst = instance_from_dict({"L": 300, "W": 300, "pieces": [{"id": "Q", "quantity": 2, "vertices": P_SLANT}]}, "syn")
    A = Placement(1, 0, 0.0, 60.0, 60.0)
    ga = shapely.Polygon(materialise(inst, A))
    cands = []
    for dx in np.arange(-40, 40.01, 0.5):
        for dy in np.arange(-40, 40.01, 0.5):
            B = Placement(1, 0, math.pi, 60.0 + dx, 60.0 + dy)
            gb = shapely.Polygon(materialise(inst, B))
            d = ga.distance(gb)
            if 4.5 <= d <= 5.5 and ga.bounds[2] >= gb.bounds[0] and gb.bounds[2] >= ga.bounds[0] \
                    and ga.bounds[3] >= gb.bounds[1] and gb.bounds[3] >= ga.bounds[1]:
                cands.append((abs(d - 5), Solution([A, B]).to_json_dict(inst)))
    cands.sort(key=lambda c: c[0])
    res = oracle_check_many([(inst, c[1]) for c in cands])
    for (_, out), r in zip(cands, res):
        if not r["valid"] and validate(inst, out, method="exact")["valid"]:
            _SYN.append((inst, out))
            return _SYN[0]
    pytest.fail("could not construct a false-positive instance")


def test_synthetic_false_positive_and_repair():
    inst, out = synthetic()
    ex, orc = both(inst, out)
    assert ex is True and orc is False, "false positive must be reproduced"
    assert validate(inst, out, method="exact")["min_gap_found"] > 4.0
    fixed, rep = repair(inst, out)
    assert rep["ok"] and rep["rounds"] >= 1
    assert both(inst, fixed) == (True, True)
    assert both(inst, out) == (True, False)          # input not mutated


def test_synthetic_preventive_jitter():
    inst, out = synthetic()
    j = preventive_jitter(inst, out)
    assert both(inst, j) == (True, True)


@pytest.mark.skipif(not os.path.exists(H3), reason="h3 output missing")
def test_set_000270_pair():
    inst = load_instance(TRAIN + "/set_000270.json")
    out = json.load(open(H3))
    o = oracle_check_many([(inst, out)])[0]
    assert not o["valid"]
    assert set(parse_flagged_pairs(o["first"])[0]) == {199, 205}
    assert validate(inst, out, method="exact")["valid"]
    fixed, rep = repair(inst, out)
    assert rep["ok"], rep
    assert both(inst, fixed) == (True, True)
    assert rep["max_displacement"] < 1e-4


def test_parse_pairs():
    msgs = ["Placement #199 (piece8, bộ 8) và #205 (piece8, bộ 11) vi phạm khe",
            "GAP_VIOLATION: placements #3 (a, set 1) and #4 (b, set 2) gap 0.5"]
    assert parse_flagged_pairs(msgs) == [(199, 205), (3, 4)]


@pytest.mark.parametrize("run,sets", [("hybrid_h2_t80_bl", ["set_000033", "set_000041"]),
                                      ("module_tiling_best120", ["set_000033", "set_000037"])])
def test_repair_never_breaks_valid(run, sets):
    for s in sets:
        p = f"{ROOT}/results/bench/{run}/{s}.json"
        if not os.path.exists(p):
            pytest.skip("missing " + p)
        inst = load_instance(f"{TRAIN}/{s}.json")
        out = json.load(open(p))
        ex0 = validate(inst, out, method="exact")["valid"]
        fixed, rep = repair(inst, out)
        ex1, orc1 = both(inst, fixed)
        if ex0:
            assert ex1, "repair broke an exact-valid solution"
        if rep["ok"]:
            assert ex1 and orc1
        jit = preventive_jitter(inst, out)
        if ex0:
            assert validate(inst, jit, method="exact")["valid"]


def test_valid_input_untouched():
    inst = load_instance(TRAIN + "/set_000033.json")
    p = f"{ROOT}/results/bench/h3/p3/set_000033/solution_ours.json"
    if not os.path.exists(p):
        pytest.skip("missing")
    out = json.load(open(p))
    if both(inst, out) != (True, True):
        pytest.skip("not clean baseline")
    fixed, rep = repair(inst, out)
    assert fixed == out and rep["rounds"] == 0 and rep["ok"]
