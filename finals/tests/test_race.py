"""Racing of fresh jobs (issue #86): the rule, the planner hook, and that the flag off changes nothing."""
import json, pathlib, re, threading, time
import pytest
from server import planner as PL, race as RC
from server.core import Order

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
RAW = json.load(open(DATA / "228.json"))


def order(): return Order.parse(RAW, "t")


def test_rule_stops_only_runs_clearly_behind():
    r = RC.Racer(); hist = [1000.0, 1004.0]; exp = r.expected(None, hist) * (1 + r.gain)
    assert not r.should_stop(exp, None, hist) or r.thr < 0
    assert r.should_stop(exp * 1.02, None, hist) and not r.should_stop(exp * .98, None, hist)
    assert r.excess(1000., None, []) is None and not r.should_stop(1000., None, [])      # nothing to compare with: never stop


def test_gain_is_learnt_and_projected_length_uses_it():
    r = RC.Racer(); g0 = r.gain
    for _ in range(200): r.observe(1030.0, 1000.0)
    assert r.gain > g0 and abs(r.gain - .03) < .002 and r.projected(1030.) == pytest.approx(1030. / (1 + r.gain))


def test_expectation_combines_model_and_history_by_precision():
    r = RC.Racer(); assert r.expected(1000., []) == pytest.approx(1000.)
    e = r.expected(1100., [1000.] * 4); assert 1000. < e < 1050.


# ---- planner
class Stub:
    """MarkerRun stand-in: writes a length 'cur' at once, lives for `life` seconds, returns 'final' unless it is stopped."""
    cur, final, life = 1000.0, 990.0, 1.0
    def __init__(self, *a, **k): self.best = None; self.stopped = False; self.err = ""
    def run(self, *a):
        self.best = (Stub.cur, [(0, 0.0, 0.0, 0.0)]); t = time.time()
        while time.time() - t < Stub.life and not self.stopped: time.sleep(.01)
        if not self.stopped: self.best = (Stub.final, self.best[1])
        return self.best
    def stop(self): self.stopped = True


class Dice:
    def __init__(self, v): self.v = v
    def random(self): return self.v


def mkplanner(monkeypatch, race, hist=None):
    monkeypatch.setitem(PL.CFG, "race", race); monkeypatch.setattr(PL, "MarkerRun", Stub)
    p = PL.Planner(order(), "free", {}, budget=1000, seed=0, procs=1); p.accept = lambda *a: False
    if hist is not None: p.hist = hist
    return p


def run_one(p, n, T, elapsed=0.0):
    p.elapsed = lambda: elapsed; run = Stub(); run.raced = run.audited = run.checked = False; run.at_check = None
    t = threading.Thread(target=lambda: run.run()); t.start(); time.sleep(.05); p.race_check(run, n, T, True); t.join(3); return run


def test_stops_a_repeated_run_that_is_behind(monkeypatch):
    p = mkplanner(monkeypatch, 1); n = p.cand[-1]
    p.hist = {n: [900.0, 905.0]}; p.rrng = Dice(1.0)           # no audit
    Stub.cur = 1000.0; r = run_one(p, n, 10); assert r.raced and r.stopped and p.stats["race_stopped"] == 1
    p.hist = {n: [900.0]}; Stub.cur = 880.0; r = run_one(p, n, 10); assert not r.raced           # ahead of expectation


@pytest.mark.parametrize("why", ["first", "late", "audit", "stopped"])
def test_never_stops_protected_runs(monkeypatch, why):
    p = mkplanner(monkeypatch, 1); n = p.cand[-1]; p.hist = {} if why == "first" else {n: [900.0, 905.0]}; p.rrng = Dice(0.0 if why == "audit" else 1.0)
    Stub.cur = 1000.0; p.stop_flag = why == "stopped"
    r = run_one(p, n, 10, elapsed=900.0 if why == "late" else 0.0); assert not r.raced and not r.stopped or why == "stopped"


def test_worker_never_races_singles_or_first_runs_and_flag_off_is_inert(monkeypatch):
    for race in (0, 1):
        p = mkplanner(monkeypatch, race); Stub.life = .05; Stub.cur = Stub.final = 1000.0
        p.budget = 3; p.procs = 1; p.t0 = time.time(); p.worker()
        assert p.stats.get("race_stopped", 0) == 0 and ("race_checked" in p.stats) == bool(race)
        assert bool(p.hist) == bool(race)
    Stub.life = 1.0


def test_stopped_run_enters_history_with_projected_length(monkeypatch):
    p = mkplanner(monkeypatch, 1); Stub.life = 30.0; Stub.cur = 1000.0
    n = p.cand[-1]; p.hist = {n: [900.0, 905.0]}; p.rrng = Dice(1.0); p.choose = lambda: ("fresh", n, (), None, 10.0)
    p.budget = 40; p.t0 = time.time(); orig = RC.FRAC; monkeypatch.setattr(RC, "FRAC", .05)
    t = threading.Thread(target=p.worker, daemon=True); t.start(); time.sleep(1.0); p.stop_flag = True; p.stop(); t.join(5)
    Stub.life = 1.0
    assert p.stats["race_stopped"] >= 1 and p.hist[n][2] == pytest.approx(1000.0 / (1 + p.racer.gain), rel=1e-3)


def test_flag_off_choice_sequence_unchanged(monkeypatch):
    def seq(race):
        monkeypatch.setitem(PL.CFG, "race", race); p = PL.Planner(order(), "free", {}, budget=1000, seed=0, procs=1); out = []; k = [0]
        p.elapsed = lambda: k[0] * 2.0
        orig = p.choose
        def ch():
            k[0] += 1
            if k[0] > 40: p.stop_flag = True
            r = orig(); out.append((r[0], r[1], round(r[4], 3))); return r
        monkeypatch.setattr(PL, "MarkerRun", lambda *a, **k: type("R", (), {"best": None, "err": "", "stopped": False, "run": lambda s, *a: None, "stop": lambda s: None})())
        p.choose = ch; p.worker(); return out
    assert seq(0) == seq(0) and len(seq(0)) > 20 and seq(1)[:15] == seq(0)[:15]     # the rule does not touch choose()


def test_no_order_names_in_code():
    src = (pathlib.Path(PL.__file__).parent / "race.py").read_text() + pathlib.Path(PL.__file__).read_text()
    for f in DATA.glob("*.json"): assert not re.search(r'["\']' + re.escape(f.stem) + r'["\']', src), f.stem
