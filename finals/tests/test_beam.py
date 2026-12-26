"""Beam over whole layouts (issue #118) with the fake engine."""
import json, threading, time
from pathlib import Path
import pytest
from server import beam, core, planner as PL
from server.core import Order, max_overlap, to_placements

O = Order.parse(json.load(open("data/V3207-BLUE.json")), "v")


def planner(monkeypatch, mode="free", budget=6, secs="0.05"):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", secs)
    monkeypatch.setitem(PL.CFG, "pair_share", 0.0)
    return PL.Planner(O, mode, {}, budget=budget, seed=0, procs=2)


def test_beam_run_returns_a_valid_layout(monkeypatch):
    p = planner(monkeypatch); b = beam.BeamRun(p, tuple([1] * len(p.S)), (), 2.0, 5); res = b.run()
    assert res and max(max_overlap(to_placements(p.items(b.n, ()), res[1]), O.W)) < .01 and not b.err


def test_beam_with_two_stages_and_stop(monkeypatch):
    p = planner(monkeypatch, secs="30"); n = tuple([1] * len(p.S)); b = beam.BeamRun(p, n, (), 60.0, 1, [[4, .125], [1, .5]])
    out = []; t = threading.Thread(target=lambda: out.append(b.run())); t0 = time.time(); t.start(); time.sleep(1.5); b.stop(); t.join(10)
    assert not t.is_alive() and time.time() - t0 < 8 and out and (out[0] is None or out[0][0] > 0)


def test_a_failing_stage_keeps_the_layout_of_an_earlier_one(monkeypatch):
    p = planner(monkeypatch); n = tuple([1] * len(p.S)); b = beam.BeamRun(p, n, (), 2.0, 1)
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(p, "shifted", boom); res = b.run()
    assert res and not b.stopped


def test_no_layout_at_all_gives_the_plain_job(monkeypatch):
    p = planner(monkeypatch); n = tuple([1] * len(p.S)); b = beam.BeamRun(p, n, (), 2.0, 1); calls = []
    orig = b.valid
    def v(r): calls.append(1); return len(calls) > 4 and orig(r)       # the four starts look invalid
    b.valid = v; res = b.run(); assert res


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_planner_runs_beam_jobs_and_every_column_is_valid(mode, monkeypatch):
    p = planner(monkeypatch, mode, budget=8)
    for k, v in {"beam_share": 1.0, "beam_min": 0.0, "beam_len": 1.5}.items(): monkeypatch.setitem(PL.CFG, k, v)
    p.start_pairs = lambda: None; p.run()
    assert p.stats.get("beam", 0) > 0 and p.usable()
    for n, c in p.usable().items(): assert max(max_overlap(to_placements(p.items(n, c.flips), c.placed), O.W)) < .01


def test_off_means_no_beam_and_no_extra_draw(monkeypatch):
    p = planner(monkeypatch); p.start_pairs = lambda: None; p.run(); assert "beam" not in p.stats
    monkeypatch.setitem(PL.CFG, "beam_share", 1.0); monkeypatch.setitem(PL.CFG, "beam_min", 1e9)       # on, but every job is shorter than the minimum
    q = planner(monkeypatch); q.start_pairs = lambda: None; q.run(); assert "beam" not in q.stats
