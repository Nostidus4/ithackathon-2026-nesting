"""Periodic blocks (issue #132) with the fake engine: geometry of the copies, limits, modes, fallbacks, time."""
import json, os, time
from pathlib import Path
import pytest
from server import core, periodic, planner as PL
from server.core import Order, max_overlap, to_placements
from server.periodic import Periodic, repeated, times
from server.validate import validate

SLANT = lambda b: [[0, 0], [b, 0], [b + 60, 200], [60, 200]]
RAW = {"W": 210, "order": {"S": 24, "M": 48}, "pieces": [{"id": i, "size": s, "quantity": q, "vertices": SLANT(b + 10 * (s == "M"))} for s in "SM" for i, b, q in (("a", 100, 1), ("b", 60, 2))]}


def planner(monkeypatch, mode="free", lim=None, budget=6, periodic_engine="1", raw=RAW, **kw):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.03"); monkeypatch.setenv("FAKE_ENGINE_PERIODIC", periodic_engine)
    monkeypatch.setitem(PL.CFG, "pair_share", 0.0); monkeypatch.setattr(PL.Planner, "job_time", lambda self, n: .1)
    return PL.Planner(Order.parse(raw, "t"), mode, lim, budget=budget, seed=0, procs=4, end_share=kw.pop("end_share", 0), **kw)


def result(p):
    y = p.ilp(p.usable()); res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]}); res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    return y, res


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_blocks_are_made_repeated_and_used(monkeypatch, mode):
    p = planner(monkeypatch, mode).run(); y, res = result(p); rep = p.plan_report(y)
    assert p.stats["block"] > 0 and p.stats["blocks_ok"] > 0 and p.stats["repeat"] > 0 and p.stats["repeat_won"] > 0, (p.stats, p.last_err)
    assert rep["plan_periodic"] > 0 and p.stats["plan_periodic_cloth"] > 0
    v = validate(RAW, res, mode, {}); assert v["ok"], v["errors"]
    assert p.periodic.active == 0 and p.periodic.spent <= PL.CFG["periodic_share"] * 4 * 6 + 1e-9
    for b in p.periodic.blocks.values():
        for m in (2, 3, 5): pl = to_placements(p.items(times(b.n, m), times(b.flips, m)), repeated(b.placed, b.P, m)); assert max(max_overlap(pl, 210)) < .006 and len({q["set_id"] for q in pl}) == m * sum(b.n)


@pytest.mark.parametrize("lim", [{"max_sets": 5}, {"max_length": 1500}, {"max_sets": 2}, {"max_sets": 1}])
def test_limits_of_the_user_hold(monkeypatch, lim):
    p = planner(monkeypatch, lim=lim, budget=4).run(); _, res = result(p); v = validate(RAW, res, "free", lim); assert v["ok"], v["errors"]
    if "max_sets" in lim: assert max(map(sum, p.cols)) <= lim["max_sets"] and all(2 * sum(n) <= lim["max_sets"] for n in p.periodic.blocks)
    if lim != {"max_sets": 1}: assert p.stats.get("repeat")


def test_angles_fixed_by_the_user_hold(monkeypatch):
    fixed = {("S", "a"): 180, ("M", "b"): 0}; p = planner(monkeypatch, piece_rot=fixed, budget=4).run(); _, res = result(p)
    assert p.stats.get("repeat") and all(q["rotation"] == fixed.get((q["size"], q["piece_id"]), q["rotation"]) for q in res["placements"])


@pytest.mark.parametrize("engine,why", [("", ""), ("fail", "engine failed")])
def test_an_engine_without_periodic_blocks_leaves_the_search_as_it_was(monkeypatch, engine, why):
    """"": the fake engine echoes the start, whose copies fit by their edge profiles: valid, but no better than a merge."""
    p = planner(monkeypatch, periodic_engine=engine, budget=4).run(); y, res = result(p)
    assert validate(RAW, res, "free", {})["ok"] and p.stats["merge"] > 0 and not p.stats.get("choose_errors")
    if engine: assert p.periodic.why == why and p.stats["block"] <= 4 and not p.stats.get("repeat") and p.plan_report(y)["plan_periodic"] == 0


def test_an_error_in_the_blocks_does_not_stop_the_search(monkeypatch):
    monkeypatch.setattr(Periodic, "mixes", lambda *a: 1 / 0); p = planner(monkeypatch, budget=3).run(); assert p.usable() and p.periodic.why == "error" and not p.stats.get("choose_errors")
    monkeypatch.undo(); monkeypatch.setattr(Periodic, "make_block", lambda *a: 1 / 0); p = planner(monkeypatch, budget=3).run(); assert p.usable() and p.periodic.why == "engine failed" and p.periodic.active == 0


def test_overlapping_copies_are_refused(monkeypatch):
    p = planner(monkeypatch); it = p.items((2, 0), ()); placed, x = [], 0.0
    for i, t in enumerate(it):
        for _ in t.slots: placed.append((i, 0.0, x, 0.0)); x += t.piece["vertices"][1][0]
    b = p.periodic.make_block(p, (2, 0), (), (x, placed)); assert b and b.width == pytest.approx(x + 60)
    assert p.periodic.make_block(p, (2, 0), (), (x - .1, placed)) is None


def test_the_block_is_cut_where_it_is_narrowest():
    ends = [(0.0, 90.0), (10.0, 60.0), (95.0, 100.0)]; w, x0, k = periodic.cut(ends, 100.0)          # from 0: 100; from 10: 180; from 95: the two others follow, to 190
    assert (w, x0, k) == (95.0, 95.0, [1, 1, 0])
    w, x0, k = periodic.cut([(0.0, 20.0), (50.0, 130.0)], 100.0); assert w == 80.0 and x0 == 50.0 and k == [1, 0]                  # the short piece fits above the end of the long one
    for ends in ([(3.0, 260.0), (120.0, 150.0), (-40.0, 10.0)],): w, x0, k = periodic.cut(ends, 100.0); a = [(l + 100 * j, r + 100 * j) for (l, r), j in zip(ends, k)]; assert min(a)[0] == x0 and max(r for _, r in a) - x0 == pytest.approx(w) and all(x0 <= l < x0 + 100 for l, _ in a)


def test_it_stops_when_nothing_is_gained():
    b = Periodic(.2, .007); [b.note(0.0) for _ in range(periodic.PATIENCE - 1)]; b.note(.001); assert not b.off
    for _ in range(periodic.PATIENCE): b.note(0.0)
    assert b.off and b.why == "no gain"


def test_budget_endgame_and_stop(monkeypatch):
    monkeypatch.setattr(PL.endgame, "MIN_SECONDS", 1.0); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "1"); p = planner(monkeypatch, budget=6, end_share=.38); t = time.time(); p.run()
    assert time.time() - t < 7.5 and p.stats["repeat"] and p.stats["end"] and validate(RAW, result(p)[1], "free", {})["ok"]
    import threading
    p = planner(monkeypatch, budget=60); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "30"); th = threading.Thread(target=p.run, daemon=True); th.start(); time.sleep(1); p.stop(); th.join(8); assert not th.is_alive()


def test_switches_off_give_the_same_decisions_as_before(monkeypatch):
    """Recorded with main (16de32c): the jobs one thread chooses, with an engine that always answers the same and a clock that moves with the jobs."""
    monkeypatch.setitem(PL.CFG, "auto_sets", 0); monkeypatch.setitem(PL.CFG, "periodic", 0); got = decisions(monkeypatch, PL)
    want = json.loads((Path(__file__).parent / "fixtures/f62_main_decisions.json").read_text()); assert got == want


def decisions(monkeypatch, PL):
    """[[kind, mix, warm width, seconds]] of a whole search on order 228."""
    log = []; clock = [0.0]; o = Order.parse(json.load(open("data/228.json")), "228"); monkeypatch.setitem(PL.CFG, "pair_share", 0.0)
    class Run:
        err = ""; stopped = False
        def __init__(self, o, items, seconds, seed, workers, explore, warm=None): self.a = items, seconds, seed, warm
        def run(self, *a):
            items, T, seed, warm = self.a; clock[0] += T / 8; A = sum(PL.area(t.piece["vertices"]) * len(t.slots) for t in items) / o.W; u = .84 + .02 * (seed % 97) / 97
            self.L = min(A / u, warm["strip_width"] * (1 - .01 * (seed % 89) / 89) if warm else 1e9); return self.L, [(i, 0.0, 0.0, 0.0) for i, t in enumerate(items) for _ in t.slots]
        def stop(self): pass
    p = PL.Planner(o, "free", {}, budget=300, seed=3, procs=1)
    def accept(n, flips, placed):
        c = p.cols.setdefault(n, PL.Column(n)); L = p.last.L
        if L < c.L: c.L, c.placed = L, placed; return True
        return False
    def make(*a): p.last = Run(*a); return p.last
    monkeypatch.setattr(PL, "MarkerRun", make); p.accept = accept; p.shifted = lambda c, dx=.01: []; p.concat = lambda a, b: ((), {"strip_width": a.L + b.L, "items": []}); p.elapsed = lambda: clock[0]
    choose = p.choose
    def spy(): j = choose(); log.append([j[0], [int(v) for v in j[1]], round(j[3]["strip_width"], 6) if j[3] else None, round(float(j[4]), 6)]); return j
    p.choose = spy; p.worker(); return log
