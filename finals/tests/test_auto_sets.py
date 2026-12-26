"""Number of sets per marker without a fixed limit (issue #132): what bounds it, how sizes open, and the switch back."""
import math
import pytest
from server import planner as PL
from server.core import Order
from test_planner_limits import fake, planner


def loaded(monkeypatch, sets=(1, 2, 3), lim=None, qty=None, f=.6, budget=1000, better=.002):
    """One size, markers of the given sizes; larger ones are a little better per set, so the plan uses the largest."""
    monkeypatch.setitem(PL.CFG, "small_kits", 0); p = planner(qty or {"S": 960}, lim, budget=budget)
    for k in sets: fake(p, (k,), 14.0 * k * (1 - better * k))
    monkeypatch.setattr(p, "elapsed", lambda: f * p.budget); return p


def merges(p, monkeypatch, tries=150):
    """Mixes of the merges offered to the LP."""
    seen = set(); ip, lp = p.ip, p.lp; p.periodic = None
    monkeypatch.setattr(p, "ip", lambda ns, L, *a, **k: (seen.update(ns), ip(ns, L, *a, **k))[1]); monkeypatch.setattr(p, "lp", lambda ns, L: (seen.update(ns), lp(ns, L))[1])
    for _ in range(tries): p.choose()
    return {sum(n) for n in seen}


def test_limits_come_from_the_job(monkeypatch):
    monkeypatch.setitem(PL.CFG, "small_kits", 0)
    assert planner({"S": 40, "M": 50}).km == 90 and planner({"S": 40, "M": 50}, {"max_sets": 20}).km == 20
    assert planner({"S": 900}, {"max_length": 240}).km == 20                 # one set needs at least 40 * 30 / 100 = 12 mm


def test_sizes_open_step_by_step(monkeypatch):
    p = loaded(monkeypatch, (1, 2, 3)); assert p.size_limit([(1,)]) == 2 * p.kf and p.size_limit([(12,), (3,)]) == 24
    p = loaded(monkeypatch, (1, 2, 3, 12)); assert 24 in merges(p, monkeypatch) and max(merges(p, monkeypatch)) == 24


def test_a_size_that_is_not_used_does_not_open_the_next(monkeypatch):
    p = loaded(monkeypatch, (1, 2, 3)); fake(p, (12,), 14.0 * 12 * 1.05); assert max(merges(p, monkeypatch)) <= max(12, 2 * p.kf)


def test_typed_number_of_sets_and_table_are_obeyed(monkeypatch):
    p = loaded(monkeypatch, (1, 2, 3, 12), {"max_sets": 17}); assert max(merges(p, monkeypatch)) <= 17
    p = loaded(monkeypatch, (1, 2, 3, 12), {"max_length": 250}); assert max(merges(p, monkeypatch)) * 12 <= 250


def test_a_larger_marker_needs_time_for_its_compression(monkeypatch):
    p = loaded(monkeypatch, (1, 2, 3, 12), f=.9); monkeypatch.setattr(p, "job_time", lambda n: 10.0 * sum(n)); assert max(merges(p, monkeypatch)) == 12         # 100 s left


def test_steps_that_bring_nothing_lower_the_expected_gain(monkeypatch):
    p = loaded(monkeypatch); assert p.step_gain(24)[0] == pytest.approx(.007); p.steps[(24).bit_length()] = [0.0, 3]
    assert p.step_gain(24)[0] == pytest.approx(.0035) and p.step_gain(48)[0] == pytest.approx(.007) and p.expected("merge")[0] == .007


def test_switched_off_is_the_old_limit(monkeypatch):
    monkeypatch.setitem(PL.CFG, "auto_sets", 0); p = loaded(monkeypatch, (1, 2, 3, 12)); assert p.km == 12 and max(merges(p, monkeypatch)) == 12 and p.size_limit([(12,)]) == 12
