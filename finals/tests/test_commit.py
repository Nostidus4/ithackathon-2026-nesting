"""Issue #124 (F49): commit = 1 queues the other new columns of a sampled plan; the trace of the planner decisions. Fake engine."""
import json
from pathlib import Path
import numpy as np
from server import core, planner as PL
from server.core import Order, max_overlap, to_placements

O = Order.parse(json.load(open("data/44720.json")), "o")


def make(monkeypatch, commit, seed=0, budget=8):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "commit", commit); monkeypatch.setitem(PL.CFG, "pair_share", 0.0)
    p = PL.Planner(O, "free", {}, budget=budget, seed=seed, procs=2); p.end_share = 0.0; return p


def test_off_by_default_and_queue_stays_empty(monkeypatch):
    assert PL.CFG["commit"] == 0
    p = make(monkeypatch, 0); p.run(); assert p.queue == {} and "commit" not in p.stats and p.trace is None


def test_commit_runs_queued_columns_with_valid_layouts(monkeypatch):
    p = make(monkeypatch, 1, budget=12); p.trace = []; p.run()
    assert p.usable() and p.stats.get("commit", 0) > 0
    for n, c in p.usable().items():
        pl = to_placements(p.items(n, c.flips), c.placed); assert max(max_overlap(pl, O.W)) < .01


def test_queued_skips_owned_busy_and_useless(monkeypatch):
    p = make(monkeypatch, 1); us = {(1, 0, 0, 0): PL.Column((1, 0, 0, 0), 1000.0, (), [(0, 0, 0, 0)])}
    p.cols = dict(us); y = [1000.0] + [0.0] * 3
    monkeypatch.setattr(p, "duals", lambda u: y)
    p.queue = {(1, 0, 0, 0): 1.0, (0, 1, 0, 0): 5000.0, (0, 0, 1, 0): 500.0}          # owned, useless (y.n = 0 <= L), useful (y.n = 0?)
    assert p.queued(us, [], .1) is None and p.queue == {}
    y[2] = 800.0; p.queue = {(0, 0, 1, 0): 500.0, (0, 0, 0, 1): 10.0}; y[3] = 5.0
    job = p.queued(us, [], .1); assert job[0] == "fresh" and job[1] == (0, 0, 1, 0)
    p.queue = {(0, 0, 1, 0): 500.0}; assert p.queued(us, [(0, 0, 1, 0)], .1) is None      # running elsewhere
    p.queue = {(0, 0, 1, 0): 500.0}; assert p.queued(us, [], .9) is None                   # fresh phase over
