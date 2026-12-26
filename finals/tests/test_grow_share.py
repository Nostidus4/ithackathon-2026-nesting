"""The planner's grow jobs (small pieces shrunk first): off by default, only long fresh jobs, valid columns in every mode."""
import json
from pathlib import Path
import pytest
from server import core, planner as PL
from server.core import Order, max_overlap, to_placements
O = Order.parse(json.load(open(Path(__file__).resolve().parents[1] / "data/9968.json")), "t")


def test_off_by_default(): assert PL.CFG["grow_share"] == 0


@pytest.mark.parametrize("mode", ["free", "per_set", "one_way"])
@pytest.mark.parametrize("share,least,used", [(1., 0., True), (1., 1e9, False)])
def test_grow_jobs(mode, share, least, used, monkeypatch):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "grow_share", share); monkeypatch.setitem(PL.CFG, "grow_min", least)
    real = PL.GrowRun                                        # the fake engine echoes a warm start, so the full-size stage starts from nothing here
    monkeypatch.setattr(PL, "GrowRun", lambda *a: real(*a, stages=[(1., 1., .5)]))
    p = PL.Planner(O, mode, {}, budget=8, seed=0, procs=2); p.start_pairs = lambda: None; p.run()
    assert bool(p.stats.get("grow")) == used and p.usable()
    for n, c in p.usable().items():
        assert max(max_overlap(to_placements(p.items(n, c.flips), c.placed), O.W)) < .01
