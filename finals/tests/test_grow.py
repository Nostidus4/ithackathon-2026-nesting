"""Grow runner (small pieces shrunk, then restored) and the planner's strategy choice, issue #81."""
import json, os, pathlib, threading, time
import pytest
from server import grow as G, planner as PL
from server.core import MarkerRun, Order, build_items, max_overlap, to_placements
from server.validate import validate

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
RAW = json.load(open(DATA / "228.json"))
ENGINE = pathlib.Path(os.environ.get("ENGINE_BIN") or str(pathlib.Path(__file__).resolve().parents[1] / "engine/target/release/marker"))
real = pytest.mark.skipif(not ENGINE.exists() or "fake" in str(ENGINE), reason="needs the real engine")


def order(): return Order.parse(RAW, "t")


@real
@pytest.mark.parametrize("mode", ["one_way", "per_set", "free"])
@pytest.mark.parametrize("variant", [1, 2])
def test_grown_layout_is_valid(mode, variant, monkeypatch):
    from server import core; monkeypatch.setattr(core, "ENGINE", str(ENGINE))      # conftest swaps in the fake engine
    S = (o := order()).sizes; cnt = {S[0]: 1, S[1]: 1}; flips = {S[0]: 1} if mode == "per_set" else None
    items = build_items(o, cnt, mode, flips); assert G.small_items(o, items)
    run = G.GrowRun(o, items, 6, seed=3, variant=variant); b = run.run()
    assert b and run.best is b and not run.fell_back, (run.err, run.trace)
    pl = to_placements(items, b[1]); ov, out = max_overlap(pl, o.W)
    assert ov < PL.SAFE_OVERLAP and out < PL.SAFE_OVERLAP, (mode, ov, out)
    assert len(pl) == sum(len(it.slots) for it in items)
    # whole-order check with the independent validator: one spread of this marker covers an order of exactly these two sets
    raw = dict(RAW, order={S[0]: 1, S[1]: 1}); res = {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": pl}
    assert validate(raw, res, mode, {})["ok"]


def test_stretch_negates_centroid_of_turned_pieces():
    o = order(); items = build_items(o, {o.sizes[0]: 1}, "free"); small = G.small_items(o, items); i = next(iter(small))
    from shapely.geometry import Polygon
    c = Polygon(items[i].piece["vertices"]).centroid
    w0 = G.stretch(items, small, 1000., [(i, 0.0, 10., 0.)], .75, 1.); w1 = G.stretch(items, small, 1000., [(i, 180.0, 10., 0.)], .75, 1.)
    g = w0["strip_width"] and (w0["strip_width"] - 5) / 1000.
    assert w0["items"][0][2] == pytest.approx(10 + (g - 1) * (10 + c.x)) and w1["items"][0][2] == pytest.approx(10 + (g - 1) * (10 - c.x))


class Stub:
    """MarkerRun stand-in: records the scale of the small pieces of each run; fails the stages listed in FAIL."""
    log = []; FAIL = set(); SLEEP = {}          # SLEEP: run index -> seconds it takes
    def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=.5, warm=None, pinned=()):
        self.items, self.seconds, self.warm = items, seconds, warm; self.err = ""; self.best = None; self.stopped = False; self.k = len(Stub.log)
        Stub.log.append(dict(seconds=seconds, warm=warm, first=items[0].piece["vertices"]))
    def run(self, on_improve=None):
        t = time.time()
        while time.time() - t < Stub.SLEEP.get(self.k, 0) and not self.stopped: time.sleep(.01)
        if self.stopped: return None
        if self.k in Stub.FAIL: self.err = "presep: could not separate the warm start"; return None
        self.best = (100.0 + self.k, [(i, 0.0, 0.0, 0.0) for i in range(len(self.items))])
        if on_improve: on_improve(self)
        return self.best
    def stop(self): self.stopped = True


@pytest.fixture
def stub(monkeypatch):
    Stub.log, Stub.FAIL, Stub.SLEEP = [], set(), {}; monkeypatch.setattr(G, "MarkerRun", Stub); return Stub


def mk(**kw):
    o = order(); items = build_items(o, {o.sizes[0]: 1, o.sizes[1]: 1}, "free"); return G.GrowRun(o, items, 10, **kw)


def test_stages_run_in_order_and_split_time(stub):
    r = mk(); b = r.run(); assert b[0] == 101.0 and len(stub.log) == 2 and r.err == "" and not r.fell_back
    assert [round(x["seconds"], 1) for x in stub.log] == [4.0, 6.0] and stub.log[1]["warm"]["strip_width"] > 100.0


@pytest.mark.parametrize("fail", [0, 1])
def test_failing_growth_stage_falls_back_to_cold_run(stub, fail):
    stub.FAIL = {fail}; r = mk(); b = r.run()
    assert r.fell_back and b is not None and r.best is b and "presep" in r.err
    assert len(stub.log) == (2 if fail == 0 else 3) and stub.log[-1]["warm"] is None and stub.log[-1]["seconds"] <= 10


def test_everything_failing_returns_none(stub):
    stub.FAIL = {0, 1}; r = mk(); assert r.run() is None and r.best is None


@pytest.mark.parametrize("stage", [0, 1])
def test_stop_during_each_stage(stub, stage):
    stub.SLEEP = {stage: 5.0}; r = mk(); out = []
    t = threading.Thread(target=lambda: out.append(r.run())); t.start(); time.sleep(.3); r.stop(); t.join(3)
    assert not t.is_alive() and out == [None] and len(stub.log) == stage + 1 and r.best is None and not r.fell_back


def test_stop_before_run_prevents_all_stages(stub):
    r = mk(); r.stop(); assert r.run() is None and stub.log == []


def test_small_piece_definition():
    o = order(); items = build_items(o, {o.sizes[0]: 1}, "free")
    from server.core import area
    for i, it in enumerate(items):
        assert (i in G.small_items(o, items)) == (area(it.piece["vertices"]) * int(it.piece["quantity"]) < .05 * o.kit_area[it.size])


# ---- planner
class FakeRun:
    kinds = []
    def __init__(self, *a, **k): FakeRun.kinds.append(type(self).__name__); self.err = ""; self.best = None
    def run(self, *a): return None
    def stop(self): pass


def drive(monkeypatch, cfg, steps=40, seed=0):
    """Choice sequence of one worker with the engine replaced by a stub that returns nothing."""
    for k, v in cfg.items(): monkeypatch.setitem(PL.CFG, k, v)
    seq = []; p = PL.Planner(order(), "free", {}, budget=1000, seed=seed, procs=1)
    class R(FakeRun):
        def __init__(s, o, items, T, seed=0, *a, **k): super().__init__(); seq.append(("grow" if "Grow" in type(s).__name__ else "cold", len(items), round(T, 3), seed))
    class GrowStub(R): pass
    monkeypatch.setattr(PL, "MarkerRun", R); monkeypatch.setattr(PL, "GrowRun", lambda *a, **k: GrowStub(*a[:4]))
    orig_choose = p.choose; calls = [0]; p.elapsed = lambda: calls[0] * 2.0       # a fake clock: the sequence must not depend on wall time
    def ch():
        calls[0] += 1
        if calls[0] > steps: p.stop_flag = True
        r = orig_choose(); seq.append(("choose", r[0], r[1], round(r[4], 3))); return r
    p.choose = ch; p.worker(); return p, seq


def test_flag_off_choice_sequence_unchanged(monkeypatch):
    a, sa = drive(monkeypatch, {"grow": 0, "grow_cont": 0.0}); b, sb = drive(monkeypatch, {"grow": 0, "grow_cont": 0.0})
    assert sa == sb and not any(s[0] == "grow" for s in sa) and set(a.stats) == {"fresh", "merge", "cont"}
    assert [s for s in sa if s[0] == "choose"], "no jobs chosen"


def test_flag_on_picks_both_strategies_at_least_twice(monkeypatch):
    p, seq = drive(monkeypatch, {"grow": 1, "grow_cont": 0.0}, steps=12)
    assert p.strat["cold"][0] >= PL.GROW_MIN_TRIES and p.strat["grow"][0] >= PL.GROW_MIN_TRIES
    assert any(s[0] == "grow" for s in seq)


def test_thompson_prefers_the_better_strategy(monkeypatch):
    p = PL.Planner(order(), "free", {}, budget=100, seed=1)
    p.strat = {"cold": [30, 30, -.3], "grow": [30, 30, .9]}      # mean residual -.01 vs +.03
    picks = [p.pick_strategy() for _ in range(100)]; assert picks.count("grow") > 90


def test_grow_cont_uses_grow_runner_only_for_cont_and_merge(monkeypatch):
    p, seq = drive(monkeypatch, {"grow": 0, "grow_cont": 1.0}, steps=30)
    assert p.stats["grow_cont_n"] == p.stats["cont"] + p.stats["merge"]


def test_no_order_names_in_code():
    import re
    src = (pathlib.Path(PL.__file__).parent / "grow.py").read_text() + pathlib.Path(PL.__file__).read_text()
    for f in DATA.glob("*.json"):
        assert not re.search(r'["\']' + re.escape(f.stem) + r'["\']', src), f.stem
