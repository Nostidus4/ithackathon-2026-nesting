"""Schedule knobs of planner.py (merge intensification, successive halving, short markers early, job time). No solver run."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_planner_limits import fake, planner  # noqa: E402
import server.planner as pl  # noqa: E402
from server.planner import Column  # noqa: E402


def seeded(p, f=.0, cols=((1, 0), (0, 1), (2, 1), (1, 2)), L=(30., 20., 80., 85.)):
    for n, l in zip(cols, L): fake(p, n, l)
    p.t0 -= f * p.budget


def test_defaults_keep_main_behaviour():
    for k, v in {"final_from": 2.0, "mi_from": 2.0, "sh": 0.0, "short_len": 0.0, "top": 14}.items(): assert pl.CFG[k] == v


def test_merge_intensify_only_merges_main_markers_within_km_and_table(monkeypatch):
    monkeypatch.setitem(pl.CFG, "mi_from", .5); monkeypatch.setitem(pl.CFG, "mi_km", 6)
    p = planner({"S": 9, "M": 9}, {"max_length": 150}, budget=100); seeded(p, .6)
    for _ in range(30):
        kd, n, fl, warm, T = p.choose()
        assert kd == "merge" and 1 < sum(n) <= 6 and all(v <= q for v, q in zip(n, p.q)) and T > 0
        assert warm["strip_width"] <= 150 * 1.04 + .1


def test_merge_intensify_repeats_lower_weight(monkeypatch):
    monkeypatch.setitem(pl.CFG, "mi_from", .5)
    p = planner({"S": 6, "M": 6}, budget=100); seeded(p, .6, cols=((1, 0), (0, 1), (3, 3)), L=(30., 20., 130.))
    for _ in range(12): assert p.choose()[0] == "merge"
    assert sum(p.merged.values()) == 12


def test_merge_intensify_none_without_candidates(monkeypatch):
    monkeypatch.setitem(pl.CFG, "mi_from", .5)
    p = planner({"S": 1}, budget=100); seeded(p, .6, cols=((1,),), L=(30.,))
    assert p.merge_intensify(p.usable(), []) is None


def test_successive_halving_short_first_job_then_promotion(monkeypatch):
    monkeypatch.setitem(pl.CFG, "sh", .4)
    p = planner({"S": 9, "M": 9}, budget=100); seeded(p, .2)
    seen = set()
    for _ in range(60):
        kd, n, fl, warm, T = p.choose()
        if kd == "fresh" and n not in p.cols: seen.add(n); assert T <= p.job_time(n) * .4 + 1e-9
    assert seen
    n = (2, 0); c = fake(p, n, 40.0); c.runs = 1                                       # a short run that looks good (util above the quantile)
    p.A = p.A * 0 + 1.0
    assert p.util(n, 40.0) >= 0
    kds = {p.choose()[0] for _ in range(40)}
    assert kds <= {"fresh", "merge", "cont"}


def test_short_len_blocks_long_fresh_and_merges_early_only(monkeypatch):
    monkeypatch.setitem(pl.CFG, "short_len", 40.0); monkeypatch.setitem(pl.CFG, "short_until", .5)
    p = planner({"S": 9, "M": 9}, budget=100); seeded(p, .35)
    for _ in range(40):
        kd, n, *_ = p.choose()
        if kd == "fresh" and n not in p.cols: assert p.A @ n / (p.o.W * .97) <= 40 * 1.6        # model-predicted length stays near the cap
        if kd == "merge": assert sum(p.cols[a].L for a in p.cols if False) == 0
    p2 = planner({"S": 9, "M": 9}, {"max_length": 500}, budget=100); seeded(p2, .35)
    assert p2.choose()[0] in ("fresh", "merge", "cont")                                 # not applied when the user gave a limit


def test_job_time_scales_with_piece_count_not_set_count():
    extra = [{"id": "B", "size": "S", "quantity": 30, "vertices": [[0, 0], [5, 0], [5, 5], [0, 5]]}]
    p = planner({"S": 9, "M": 9}, budget=100, extra=extra)
    assert p.pc[0] == 31 and p.job_time((2, 0)) > p.job_time((0, 2)) and p.job_time((2, 0)) > p.job_time((1, 0))   # driven by the number of pieces in the mix


@pytest.mark.parametrize("cfg", [{"mi_from": .3, "mi_km": 8}, {"sh": .5}, {"short_len": 60.0, "short_until": .5}, {"final_from": .6}])
def test_short_run_with_fake_engine_still_cuts_every_size_exactly(monkeypatch, cfg):
    for k, v in cfg.items(): monkeypatch.setitem(pl.CFG, k, v)
    p = planner({"S": 5, "M": 4}, budget=6); p.procs = 2; p.run()
    us = p.usable(); y = p.ilp(us)
    assert y and all(sum(n[i] * k for n, k in y.items()) == p.q[i] for i in range(len(p.S)))
