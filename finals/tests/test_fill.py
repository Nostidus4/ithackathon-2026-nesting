"""Hole filling at once (issue F54, #126): server/fill.py and its use by the planner."""
import os, threading, time
from pathlib import Path
import pytest
from server import core, endgame, fill, planner as PL
from server.core import MarkerRun, Order, build_items, max_overlap, to_placements

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
O = Order.parse({"W": 1500, "order": {"S": 4, "M": 4}, "pieces": [{"id": i, "size": s, "quantity": q, "vertices": RECT(w + 20 * (s == "M"), h)}
                for s in "SM" for i, w, h, q in (("body", 600, 400, 1), ("sleeve", 350, 200, 1), ("cuff", 80, 50, 6))]}, "t")
REAL = os.environ.get("ENGINE_BIN") and Path(os.environ["ENGINE_BIN"]).exists()
FAKE = str(Path(__file__).parent / "fake_engine.py")


def start(mode, rot=None, seconds=3):
    p = PL.Planner(O, mode, {}, piece_rot=rot, budget=5, procs=1); n = (1, 1); fl = (0, 0) if mode == "per_set" else (); it = p.items(n, fl)
    r = MarkerRun(O, it, seconds, 1, 1, .5).run(); assert r; c = PL.Column(n, r[0], fl, r[1]); return p, n, fl, it, {"strip_width": r[0] + .05, "items": p.shifted(c)}


@pytest.mark.skipif(not REAL, reason="needs the real engine (ENGINE_BIN)")
@pytest.mark.parametrize("mode,rot", [("free", None), ("per_set", None), ("free", {("S", "cuff"): 180})])
def test_valid_result_in_every_mode(monkeypatch, mode, rot):
    monkeypatch.setattr(core, "ENGINE", os.environ["ENGINE_BIN"])
    p, n, fl, it, warm = start(mode, rot); run = fill.FillRun(O, it, 14, 3, 1, warm); res = run.run()
    assert res and run.used, run.err
    pl = to_placements(it, res[1]); ov, out = max_overlap(pl, O.W); assert len(pl) == sum(len(t.slots) for t in it) and ov <= .01 and out <= .01
    if rot: assert all(q["rotation"] == 180 for q in pl if q["size"] == "S" and q["piece_id"] == "cuff")


def test_stop_ends_the_job_within_a_second(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", FAKE); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "30"); p = PL.Planner(O, "free", {}, budget=5, procs=1); it = p.items((1, 1), ())
    row = MarkerRun(O, it, 1, 1, 1, .5).run(); warm = {"strip_width": row[0] + .05, "items": p.shifted(PL.Column((1, 1), row[0], (), row[1]))}
    run = fill.FillRun(O, it, 60, 3, 1, warm); th = threading.Thread(target=run.run); th.start(); time.sleep(2.0); t = time.time(); run.stop(); th.join(5)
    assert not th.is_alive() and time.time() - t < 1.0


def test_failing_program_falls_back_to_plain_compression(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", FAKE); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.1"); p = PL.Planner(O, "free", {}, budget=5, procs=1); it = p.items((1, 1), ())
    row = MarkerRun(O, it, 1, 1, 1, .5).run(); warm = {"strip_width": row[0] + .05, "items": p.shifted(PL.Column((1, 1), row[0], (), row[1]))}
    def boom(*a, **k): raise RuntimeError("no solver")
    monkeypatch.setattr(fill, "milp", boom); run = fill.FillRun(O, it, 12, 3, 1, warm); res = run.run()
    assert res and "no solver" in run.err and not run.used


def test_off_means_no_fill_job(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", FAKE); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05"); monkeypatch.setitem(PL.CFG, "fill", 0.0)
    p = PL.Planner(O, "free", {}, budget=4, procs=4, seed=0).run(); assert "fill" not in p.stats and not p.filled


def test_unsupported_orders_are_not_offered():
    one = [t for t in build_items(O, {"S": 1}, "free") if t.piece["id"] != "cuff"]; assert not fill.supported(one) and fill.supported(build_items(O, {"S": 1}, "free"))


def test_fill_jobs_run_inside_the_planner_and_only_shorter_layouts_count(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", FAKE); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05"); monkeypatch.setitem(PL.CFG, "fill", 1.0); monkeypatch.setattr(fill, "MIN_SECONDS", 0.0)
    monkeypatch.setitem(PL.CFG, "cont_from", 0.0); p = PL.Planner(O, "free", {}, budget=8, procs=4, seed=1); before = []
    p.run(); assert p.stats.get("fill", 0) >= 1 and p.stats.get("fill_acc", 0) <= p.stats["fill"] and not p.running
    assert p.stats.get("fill_mm", 0.0) >= 0 and all(c.L > 0 for c in p.usable().values())
