"""Look-ahead for single pieces (issue F45). The engine is a stub inside this process: `react` says what the marker looks like after a branch."""
import threading, time
import pytest
from server import core, critical, endgame, lookahead as LA, planner as PL
from server.core import Order

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
CFG = dict(look_width=3, look_beam=2, look_depth=3, look_secs=.2)


def order(q=None, sizes="S"):
    return Order.parse({"W": 1000, "order": q or {s: 4 for s in sizes}, "pieces": [{"id": i, "size": s, "quantity": n, "vertices": RECT(w, h)} for s in sizes for i, w, h, n in (("body", 300, 400, 1), ("sleeve", 200, 150, 2))]}, "t")


def row(items, gap=0.0, turned=0):
    """All pieces in one row; much longer than needed."""
    x, out = 0.0, []
    for i, it in enumerate(items):
        for _ in it.slots:
            d = it.angles[0]; w, h = max(a for a, _ in it.piece["vertices"]), max(b for _, b in it.piece["vertices"])
            out.append((i, d, x + (w if d else 0), float(h if d else 0))); x += w + gap
    return out


def make(monkeypatch, react=None, mode="free", procs=4, sizes="S", mixes=((1,),), gap=20.0, silent=lambda r: False, **kw):
    """Planner with one finished marker per mix, and the list of engine runs."""
    for k, v in CFG.items(): monkeypatch.setitem(PL.CFG, k, v)
    p = PL.Planner(order(sizes=sizes), mode, kw.pop("limits", {}), budget=60, procs=procs, end_share=0, **kw); runs = []; p.updates = []
    p.on_update = lambda pl, kd, n, u: p.updates.append((kd, n, u))
    class Stub:
        def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=.5, warm=None, pinned=()):
            self.items, self.T, self.seed, self.workers, self.warm = items, seconds, seed, workers, warm; self.stopped = False; self.best = None; self.err = ""; self.halt = threading.Event(); self.t = time.time(); runs.append(self)
        def run(self):
            if not silent(self): self.best = (self.warm["strip_width"], self.warm["items"])      # the real engine prints its first layout once the pieces are separated
            self.halt.wait(self.T); self.end = time.time()
            if not self.best: self.err = "" if self.stopped else "presep"; return None
            return react(self) if react else (self.warm["strip_width"], list(self.warm["items"]))
        def stop(self): self.stopped = True; self.halt.set()
    monkeypatch.setattr(LA, "MarkerRun", Stub)
    for n in mixes: assert p.accept(n, tuple(v // 2 for v in n) if mode == "per_set" else (), row(p.items(n, tuple(v // 2 for v in n)), gap)), p.last_err
    p.improved("fresh", mixes[0]); p.updates.clear(); return p, runs


def closer(run, by=5.0):
    """The marker after compression: a row with smaller gaps (`by` per run)."""
    x = max(0.0, (run.warm["strip_width"] - sum(300 * (i.piece["id"] == "body") * len(i.slots) + 200 * (i.piece["id"] == "sleeve") * len(i.slots) for i in run.items)) / (sum(len(i.slots) for i in run.items) - 1) - by)
    return run.warm["strip_width"], row(run.items, x)


def test_every_layout_gets_a_control_and_the_same_engine_time(monkeypatch):
    p, runs = make(monkeypatch, lambda r: closer(r, 1.0)); L = p.cols[(1,)].L; t = time.time()
    assert LA.run(p, 3) == 1 and time.time() - t < 3.3 and p.cols[(1,)].L < L and not p.running
    s = p.stats; assert s["look_steps"] >= 3 and s["look_runs"] == len(runs) == p.jobs and 0 < s["look_plain_runs"] < s["look_runs"] and s["look_saved_pct"] > 0
    assert len({r.seed for r in runs}) == len(runs) and {round(r.T, 3) for r in runs[:8]} == {.2} and all(r.workers == 1 for r in runs) and p.updates and all(u[0] == "end" for u in p.updates)


def test_a_branch_that_cannot_be_separated_starts_again_with_more_room(monkeypatch):
    tight = lambda r: r.warm["strip_width"] < 740 * (1 + LA.WIDE) - 1e-6 and r.warm["strip_width"] > 740 * 1.001
    p, runs = make(monkeypatch, silent=tight); LA.run(p, 1.5); s = p.stats
    assert s["look_retries"] > 0 and s["look_failed"] == 0 and len(runs) == s["look_runs"] + s["look_retries"]
    again = [r for r in runs if r.warm["strip_width"] >= 740 * (1 + LA.WIDE) - 1e-6]; assert again and all(.4 * .2 < r.T <= .13 for r in again)


def steps(monkeypatch):
    """What every step got: [(lines that went on, results)]."""
    seen = []; real = LA._Look.step
    def step(self, n, items, lines, *a): res = real(self, n, items, lines, *a); seen.append((len(lines), res)); return res
    monkeypatch.setattr(LA._Look, "step", step); return seen


@pytest.mark.parametrize("procs", [1, 2, 3, 11, 16])
def test_every_core_is_used_and_no_more(monkeypatch, procs):
    seen = steps(monkeypatch); p, runs = make(monkeypatch, procs=procs); LA.run(p, 3.5); full = -(-2 * 4 // procs) * procs
    assert all(r.workers == 1 and sum(q.t <= r.t < q.end for q in runs) <= procs for r in runs)
    assert len(seen) >= (1 if procs == 1 else 2) and len(seen[0][1]) == (full if procs > 1 else pytest.approx(4, abs=1)) and all(len(res) % procs == 0 for _, res in seen)


def test_a_layout_that_never_improves_still_gets_new_moves(monkeypatch):
    monkeypatch.setitem(PL.CFG, "look_secs", .03); monkeypatch.setattr(LA, "MARGIN", .02); seen = steps(monkeypatch); p, _ = make(monkeypatch); monkeypatch.setitem(PL.CFG, "look_secs", .03)
    p.budget = 1e4; LA.run(p, 10); assert len(seen) > 40 and all(len(res) == 8 for _, res in seen[:-3])
    assert all(r.moved for go, res in seen[:-3] for r in res if r.new) and sum(r.moved for _, res in seen[30:] for r in res) > 20


def test_solving_the_plan_does_not_stop_the_engines(monkeypatch):
    p, runs = make(monkeypatch, lambda r: closer(r, .3)); real = p.ilp; monkeypatch.setattr(p, "ilp", lambda *a, **k: (time.sleep(.8), real(*a, **k))[1]); LA.run(p, 4)
    ends = sorted(r.end for r in runs); starts = sorted(r.t for r in runs); assert p.updates and p.stats["look_saved_pct"] > 0
    assert max(t - max([e for e in ends if e <= t], default=t) for t in starts) < .3


def test_stop_while_the_plan_is_solved(monkeypatch):
    p, runs = make(monkeypatch); monkeypatch.setattr(p, "ilp", lambda *a, **k: time.sleep(5)); t = threading.Thread(target=LA.run, args=(p, 100), daemon=True); t.start(); time.sleep(.3); p.stop(); t.join(.5)
    assert not t.is_alive() and not runs


def test_too_little_time(monkeypatch):
    p, runs = make(monkeypatch); assert LA.run(p, .3) == 0 and LA.run(p, -1) == 0 and not runs


def test_a_move_of_the_last_step_that_pays_three_steps_later_wins(monkeypatch):
    """740 -> 745 after the move -> 744 -> 743 -> 710. The other moves are hopeless and are given up at once; without a move nothing improves."""
    monkeypatch.setitem(CFG, "look_depth", 4); made = []; real = LA._Look.propose
    def react(r):
        lay = r.warm["items"]; ext = max(x + (300 if r.items[i].piece["id"] == "body" else 200) for i, _, x, _ in lay); y = max(q[3] for q in lay)
        if y < 1: return ext, list(lay)
        total = 860 if y < 450 else 745 if ext < 742 else 744 if ext > 744.5 else 743 if ext > 743.5 else 710
        return 1.0, [(i, d, x, y0) for (i, d, x, _), (*_, y0) in zip(row(r.items, (total - 700) / 2), lay)]
    def propose(self, n, items, s, width, rng):
        """The good move only in the last step of the first round."""
        made.append(self.steps); good = self.steps == 4
        for _ in range(width): z = list(s.placed); i, d, x, y = z[1]; z[1] = (i, d, x, 500.0 if good else 300.0); yield z
    p, runs = make(monkeypatch, react); monkeypatch.setattr(LA._Look, "propose", propose)
    assert LA.run(p, 6) == 1 and 4 in made and p.cols[(1,)].L == pytest.approx(710)
    s = p.stats; assert s["look_late_won"] == s["look_moves_won"] == 1 and s["look_plain_won"] == 0 and s["look_fair_move"] == 1 and s["look_fair_plain"] >= 3 and s["look_fair_plain_gain"] >= 0


def test_equal_engine_time_for_a_move_and_its_control(monkeypatch):
    p, _ = make(monkeypatch, lambda r: closer(r, .5)); look = LA._Look(p, 100, PL.CFG); look.plan = {(1,): 1}; pairs = []
    real = look.learn
    def learn(*a):
        won = real(*a); pairs.extend((s, c, due) for s, c, _, due in look.pairs[(1,)] if s)
        for s, c, due in pairs: assert s not in look.lines[(1,)] or s.ran == c.ran or c.ran > due
        return won
    look.learn = learn; look.round((1,)); look.round((1,)); assert pairs and look.gain[2] >= 1 and look.count["fair_move"] + look.count["fair_plain"] <= look.gain[2]


@pytest.mark.parametrize("mode,kw", [("one_way", {}), ("per_set", {}), ("free", {"piece_rot": {("S", "body"): 180}})])
def test_directions_stay_allowed(monkeypatch, mode, kw):
    p, runs = make(monkeypatch, lambda r: closer(r, 1.0), mode=mode, mixes=((2,),), **kw); flips = p.cols[(2,)].flips; assert LA.run(p, 2) == 1
    assert p.cols[(2,)].flips == flips and p.stats["look_runs"] > p.stats["look_plain_runs"]
    for r in runs:
        assert all(d in r.items[i].angles for i, d, *_ in r.warm["items"]) and sorted(i for i, *_ in r.warm["items"]) == sorted(i for i, it in enumerate(r.items) for _ in it.slots)


def test_warm_starts_lie_inside_the_strip(monkeypatch):
    p, runs = make(monkeypatch); LA.run(p, 2)
    for r in runs:
        b = [g.bounds for g in critical._polys(r.items, r.warm["items"])]
        assert min(q[0] for q in b) > 0 and min(q[1] for q in b) > -1e-6 and max(q[2] for q in b) < r.warm["strip_width"] and max(q[3] for q in b) < 1000 + 1e-6


@pytest.mark.parametrize("react", [lambda r: None, lambda r: 1 / 0, lambda r: (1.0, [(i, d, 0.0, 0.0) for i, d, *_ in r.warm["items"]])])
def test_failures_and_invalid_layouts_keep_the_plan(monkeypatch, react):
    p, runs = make(monkeypatch, react); c = p.cols[(1,)]; before = c.L, list(c.placed); t = time.time()
    assert LA.run(p, 3.5) == 0 and runs[-1].t - t > 1.5 and time.time() - t < 3.8 and (c.L, c.placed) == before and not p.running and p.stats["look_saved_pct"] == 0


def test_broken_moves_leave_the_control(monkeypatch):
    p, runs = make(monkeypatch, lambda r: closer(r, 1.0)); monkeypatch.setattr(critical, "weights", lambda *a: 1 / 0)
    assert LA.run(p, 1.5) == 1 and "ZeroDivisionError" in p.last_err and p.stats["look_runs"] == p.stats["look_plain_runs"] > 0


def test_slow_moves_do_not_delay_the_end(monkeypatch):
    p, _ = make(monkeypatch); monkeypatch.setattr(critical, "weights", lambda *a: time.sleep(6)); t = time.time(); LA.run(p, 1.5); assert time.time() - t < 2


def test_stop(monkeypatch):
    p, runs = make(monkeypatch); monkeypatch.setitem(PL.CFG, "look_secs", 20.0); t = threading.Thread(target=LA.run, args=(p, 100), daemon=True); t.start(); time.sleep(.7)
    assert p.running; p.stop(); t.join(1.5); assert not t.is_alive() and not p.running and all(r.stopped for r in runs)
    k = len(runs); assert LA.run(p, 100) == 0 and len(runs) == k


def test_time_follows_the_fabric_of_the_plan(monkeypatch):
    p, runs = make(monkeypatch, sizes="SM", mixes=((1, 0), (0, 1))); monkeypatch.setattr(p, "ilp", lambda us, **k: {(1, 0): 9, (0, 1): 1}); LA.run(p, 6)
    n = [sum(it.size == s for r in runs for it in r.items[:1]) for s in "SM"]; assert n[0] > 2 * n[1] > 0


def test_a_layout_longer_than_the_table_is_never_used(monkeypatch):
    p, _ = make(monkeypatch, lambda r: (900, row(r.items, 100.0)), limits={"max_length": 745}); LA.run(p, 1.5)
    assert p.cols[(1,)].L == pytest.approx(740) and list(p.usable()) == [(1,)]


def test_the_planner_calls_it_at_the_end(monkeypatch):
    seen = []; monkeypatch.setitem(PL.CFG, "look", .5); monkeypatch.setattr(endgame, "MIN_SECONDS", 1.0); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setattr(LA, "run", lambda pl, s: seen.append((pl.ending, s))); PL.Planner(order(), "free", {}, budget=4, procs=4).run()
    assert len(seen) == 1 and seen[0][0] and .3 < seen[0][1] < 4
