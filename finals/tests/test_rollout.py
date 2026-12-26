"""CFG["rollout"]: the next job is chosen by simulated futures of the search (rollout.py). No engine is started; the whole-search tests use stub runs in real threads."""
import itertools
import json
import math
import os
import random
import pickle
import signal
import subprocess
import sys
import threading
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import server.planner as pl  # noqa: E402
from server import rollout as ro  # noqa: E402
from server.core import Order  # noqa: E402
from server.planner import Column, Planner  # noqa: E402

QTY = {"S": 40, "M": 60, "L": 30, "XL": 20}


def rect(w, h): return [[0, 0], [w, 0], [w, h], [0, h]]


def order(qty): return Order.parse({"W": 100, "order": qty, "pieces": [{"id": "R1", "size": s, "quantity": 1, "vertices": rect(40 + 2 * i, 30)} for i, s in enumerate(["S", "M", "L", "XL"])]}, "t")


@pytest.fixture
def helpers(): """Think in helper processes, as in a real run."""


@pytest.fixture
def cfg(monkeypatch, request):
    """Settings; unless the test asks for `helpers`, the lanes think in this process, where the parts can be replaced."""
    if "helpers" not in request.fixturenames:
        monkeypatch.setattr(ro.Crew, "watch", lambda self: None); monkeypatch.setattr(ro.Crew, "claim", lambda self: ro.Local() if ro.Local.lock.acquire(blocking=False) else "busy")
    def put(**kw):
        for k, v in kw.items(): monkeypatch.setitem(pl.CFG, k, v)
    put(rollout=8, roll_cands=4, roll_secs=3.0); return put


def ready(qty=QTY, at=.4, mode="free", limits=None, procs=4, budget=300.0, seed=0, sets=2):
    """A planner in the middle of its search: every mix of up to `sets` sets has a (valid) layout, one piece behind the other."""
    p = Planner(order(qty), mode, limits, budget=budget, procs=procs, seed=seed); g = random.Random(seed)
    for n in p.cand:
        if sum(n) <= sets:
            fl = p.rand_flips(n); placed, x = [], 0.0
            for i, t in enumerate(p.items(n, fl)):
                w = max(v[0] for v in t.piece["vertices"])
                for _ in t.slots: placed.append((i, t.angles[0], x + (w if t.angles[0] == 180 else 0), 30.0 if t.angles[0] == 180 else 0.0)); x += w
            c = p.cols[n] = Column(n, x * (1 - .01 * g.random()), fl, placed, 1, 10.0); p.model.add(n, 1.0, min(.95, p.util(n, c.L)))
    p.t0 = time.time() - at * budget; return p


def state(p): return p.rng.bit_generator.state, p.r.getstate(), dict(p.merged), dict(p.forced), {n: (c.L, c.runs, c.seconds) for n, c in p.cols.items()}, p.model.P.tolist(), dict(p.stats)


# ---- switched off
def test_off_means_untouched(cfg, monkeypatch):
    """rollout = 0: the worker never asks for a decision, and the module is not even imported."""
    cfg(rollout=0); monkeypatch.setattr(ro, "decide", lambda p: pytest.fail("called")); monkeypatch.setattr(ro, "commit", lambda *a: pytest.fail("called"))
    monkeypatch.setattr(pl, "MarkerRun", Run); p = Planner(order(QTY), budget=1.5, procs=2); p.run()
    assert not any(k.startswith("roll") for k in p.stats) and not hasattr(p, "roll_desk")
    code = "import sys, server.planner; sys.exit('server.rollout' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], cwd=os.path.join(HERE, "..")).returncode == 0


# ---- the fast LP and the light planner
def test_least_equals_highs():
    p = ready(); g = np.random.default_rng(0)
    for _ in range(60):
        ns = p.cand + [n for n in p.cand if g.random() < .3]; L = [float(p.A @ n) / 100 / g.uniform(.6, .95) for n in ns]
        v, y = ro.least(ns, L, p.q, p.singles); assert v == pytest.approx(p.lp(ns, L)[0], rel=1e-8)
        assert np.array(ns, float).T @ [y.get(i, 0) for i in range(len(ns))] == pytest.approx(p.q)
    assert ro.least([(1, 1, 0, 0)], [1.0], p.q, p.singles) is None


@pytest.mark.parametrize("at", [.2, .4, .6, .95])
@pytest.mark.parametrize("learn", [0, 1, 2])
def test_first_candidate_is_the_job_choose_would_take(cfg, at, learn):
    cfg(learn_gain=learn)
    for seed in range(4):
        a, b = ready(at=at, seed=seed), ready(at=at, seed=seed); a.elapsed = b.elapsed = lambda: at * 300.0
        snap = ro.Snapshot(a); snap.limit = 5.0; c = ro.candidates(snap, 4, lambda: False)[0]; kd, n, _, _, T = b.choose()
        assert (c.kind, c.n, c.T) == (kd, n, pytest.approx(T)) and (kd != "merge" or b.merged == {c.ab: 1})


def test_simulation_leaves_the_planner_alone(cfg):
    p = ready(); snap = ro.Snapshot(p); before = state(p); c = ro.candidates(snap, 4, lambda: False)
    assert ro.compare(snap, c, 3, lambda: False, time.time() + 3) and state(p) == before


def test_common_random_numbers(cfg):
    """The same candidate twice has the same value in every world; different worlds differ."""
    p = ready(); snap = ro.Snapshot(p); c = ro.candidates(snap, 1, lambda: False)[0]; far = time.time() + 20
    V = ro.compare(snap, [c, c], 4, lambda: False, far); assert V[0] == V[1] and len(set(V[0])) > 1 and ro.rank(V) == [0, 1]


# ---- choosing
def test_noise_keeps_the_own_choice():
    g = np.random.default_rng(1); base = list(g.normal(100, 1, 8))
    assert ro.rank([base, [v + d for v, d in zip(base, (.5, -.6, .4, -.5, .3, -.4, .2, -.3))]])[0] == 0        # a little better on average, but not surely
    assert ro.rank([base, [v + 1 for v in base], [v - .5 for v in base], [v - .7 for v in base]])[:3] == [3, 2, 0]
    assert ro.rank([[5.0], [1.0]])[0] == 0 and ro.rank([[5.0, 5.0], [5.0, 5.0]])[0] == 0


def test_identical_candidates_give_the_base_decision(cfg, monkeypatch):
    p = ready(); real = ro.candidates
    def twins(snap, k, halt): c = real(snap, 1, halt)[0]; return [c, ro.Choice(*c.key, c.T, c.base), ro.Choice(*c.key, c.T, c.base)]
    monkeypatch.setattr(ro, "candidates", twins); got = ro.decide(p); assert got and p.stats["roll_changed"] == 0 and p.stats["roll_decisions"] == 1 and p.stats["roll_ms"] > 0


def test_looks_several_steps_ahead(cfg, monkeypatch):
    """One lane, time for three jobs, every merge gains 5 %, S + M nests about 1 % denser than S and M alone. Merging S + S is the best plan right
    afterwards (2.5 % against 1 %). After S + M the next two merges each improve the whole order, not half of it."""
    cfg(base=.2, merge_gain=[.05, .0005], cont_gain=[.0001, .0001], merge_from=.0, cont_from=.0, roll_secs=8.0, rollout=12)
    p = Planner(order({"S": 40, "M": 40}), limits={"max_sets": 8}, budget=100.0, procs=1)
    for n in ((1, 0), (0, 1)): p.cols[n] = Column(n, float(p.A @ n) / 100 / .85, (), [1], 1, 1000.0)
    for _ in range(40): [p.model.add(n, 16.0 / sum(n), .85 if sum(n) == 1 else .86) for n in p.cand]
    p.model.noise = .001
    p.budget, p.t0 = 100.0, time.time() - 51.0
    monkeypatch.setattr(Planner, "job_time", lambda self, n: 16.0)
    myopic = ro.Choice("merge", (2, 0), ((1, 0), (1, 0)), 16.0, p.cols[1, 0].L * 2); patient = ro.Choice("fresh", (1, 1), None, 16.0)
    snap = ro.Snapshot(p); w = ro.World(snap.sim, snap.beliefs, 1); now = snap.sim.vt
    short = [ro.future(snap, c, w, now + 1, False, lambda: False)[0] for c in (myopic, patient)]; assert short[0] < short[1]        # one step ahead
    V = np.array([[ro.future(snap, c, ro.World(snap.sim, snap.beliefs, k), math.inf, False, lambda: False)[0] for k in range(12)] for c in (myopic, patient)])
    assert V[1].mean() < V[0].mean()                                                                                                    # to the end
    monkeypatch.setattr(ro, "candidates", lambda snap, k, halt: [myopic, patient]); p.t0 = time.time() - 51.0
    assert ro.decide(p).key == patient.key and p.stats["roll_changed"] == 1
    with p.lock: kd, n, fl, warm, T = ro.commit(p, patient)
    assert (kd, n, fl, warm, p.expect) == ("fresh", (1, 1), (), None, None)


def test_gains_of_this_run_reach_the_simulator(cfg):
    for learn in (0, 1, 2):
        cfg(learn_gain=learn); p = ready()
        for _ in range(30): p.believe("merge", .001, 1.0) if learn == 2 else p.learn("merge", (100.0, 1.0), 99.9)
        b = ro.beliefs(p); assert b["merge"].m == pytest.approx((3 * .007 + 30 * .001) / 33) and b["cont"].m == pytest.approx(.003)
        assert p.belief["merge"] is not b["merge"]


# ---- modes, limits, small orders
@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
@pytest.mark.parametrize("limits", [None, {"max_sets": 1}, {"max_sets": 3, "max_length": 130, "max_layers": 10}])
@pytest.mark.parametrize("at", [.05, .4, .7])
def test_every_mode_and_limit(cfg, mode, limits, at):
    cfg(roll_secs=.8, rollout=3); p = ready(mode=mode, limits=limits, at=at); got = ro.decide(p); assert not p.last_err
    with p.lock: kd, n, fl, warm, T = ro.commit(p, got) if got else p.choose()
    assert kd in ro.KINDS and T > 0 and sum(n) <= (limits or {}).get("max_sets", 99) and (warm is None) == (kd == "fresh") and (p.expect is None) == (kd == "fresh")
    assert len(fl) == (4 if mode == "per_set" else 0)
    if warm: assert len(warm["items"]) == sum(n) and warm["strip_width"] <= p.expect[0] * 1.02 + .1
    if limits and "max_length" in limits and got and kd == "merge": assert p.expect[0] * .9 <= 130


@pytest.mark.parametrize("qty", [{"S": 1}, {"S": 2, "XL": 1}, {"S": 105}])
def test_small_orders(cfg, qty):
    cfg(roll_secs=.5); p = ready(qty, at=.6); got = ro.decide(p); assert not p.last_err
    with p.lock: assert (ro.commit(p, got) if got else p.choose())[4] > 0


def test_none_while_the_order_cannot_be_cut(cfg):
    p = Planner(order(QTY), budget=300); assert ro.decide(p) is None and not p.last_err and "roll_decisions" not in p.stats
    p = ready(at=.5); del p.cols[p.singles[0]]; assert ro.decide(p) is None and not p.last_err


# ---- time, stop, errors
@pytest.mark.parametrize("secs", [0.0, .001, .1, .6])
def test_deadline(cfg, secs):
    cfg(roll_secs=secs, rollout=10**6, roll_cands=8); p = ready(); t = time.time(); ro.decide(p); assert time.time() - t < secs + .5
    p.t0 = time.time() - 298.8; t = time.time(); ro.decide(p); assert time.time() - t < .5                    # hardly any budget left


def test_stop_ends_a_decision_at_once(cfg):
    cfg(roll_secs=10.0, rollout=10**6); p = ready(); out = []; th = threading.Thread(target=lambda: out.append(ro.decide(p))); th.start(); time.sleep(.4)
    assert th.is_alive(); t = time.time(); p.stop(); th.join(5); assert time.time() - t < .6 and out == [None] and not ro.desk(p).held


def test_lock_is_free_while_simulating(cfg):
    cfg(roll_secs=1.5, rollout=10**6); p = ready(); th = threading.Thread(target=ro.decide, args=(p,)); th.start(); time.sleep(.3); worst = 0
    while th.is_alive() and worst < 1:
        t = time.time()
        with p.lock: worst = max(worst, time.time() - t)
        time.sleep(.01)
    assert worst < .3


@pytest.mark.parametrize("where", ["Snapshot", "candidates", "compare", "rank"])
def test_an_exception_falls_back(cfg, monkeypatch, where):
    monkeypatch.setattr(ro, where, lambda *a: 1 / 0); p = ready(); assert ro.decide(p) is None and "ZeroDivisionError" in p.last_err and not ro.desk(p).held
    assert p.lock.acquire(timeout=0); p.lock.release()


# ---- several workers
def test_two_workers_do_not_take_the_same_job(cfg, monkeypatch):
    """Both think at the same time about the same candidates: the later one takes its next best."""
    p = ready(); a = ro.Choice("fresh", (1, 1, 0, 0), None, 5.0); b = ro.Choice("fresh", (0, 0, 1, 1), None, 5.0); gate = threading.Barrier(2, timeout=5); out = []; monkeypatch.setattr(ro.Local, "lock", threading.Semaphore(2))
    monkeypatch.setattr(ro, "candidates", lambda *_: [ro.Choice(*a.key, 5.0), ro.Choice(*b.key, 5.0)])
    monkeypatch.setattr(ro, "compare", lambda *_: gate.wait() and [[1.0, 1.0]] * 2 or [[1.0, 1.0]] * 2)
    th = [threading.Thread(target=lambda: out.append(ro.decide(p))) for _ in range(2)]; [t.start() for t in th]; [t.join() for t in th]
    assert {c.key for c in out} == {a.key, b.key} and len(ro.desk(p).held) == 2
    with p.lock: assert {j.n for j in ro.Snapshot(p).jobs} == {a.n, b.n}; ro.commit(p, out[0])                                  # a third worker sees both as running
    assert len(ro.desk(p).held) == 1


def test_reservations_are_released(cfg, monkeypatch):
    p = ready(); d = ro.desk(p); c = ro.Choice("merge", (2, 0, 0, 0), ((1, 0, 0, 0),) * 2, 5.0)
    d.reserve(c, time.time()); monkeypatch.setattr(p, "concat", lambda a, b: 1 / 0)
    with pytest.raises(ZeroDivisionError): ro.commit(p, c)
    assert not d.held and not p.merged                                             # a failed commit: the worker falls back
    d.reserve(c, time.time() - 2 * ro.FORGET); assert d.active(time.time()) == []         # the worker never came back
    d.reserve(c, time.time()); d.release_mine(); assert not d.held                          # it came back for another decision


def test_stale_choice_is_replaced(cfg):
    p = ready(); gone = (1, 1, 0, 0); del p.cols[gone]
    with p.lock:
        for c in (ro.Choice("merge", (2, 2, 0, 0), (gone, gone)), ro.Choice("cont", gone), ro.Choice("fresh", (9, 9, 9, 9))):
            kd, n, *_ = ro.commit(p, c); assert (kd, n) != (c.kind, c.n) and n in set(p.cand) | {tuple(np.add(a, b)) for a, b in itertools.product(p.cols, repeat=2)}


def test_running_jobs_are_recognised(cfg):
    p = ready(); n, m = (1, 0, 0, 0), (2, 0, 0, 0); now = time.time()
    class R: pass
    def job(warm, trace=()): r = R(); r.job = {"explore": 10.0, "compress": 10.0, "warm": warm}; r.trace = list(trace); r.best = (33.0, []) if trace else None; return r
    p.running = {1: (job(None), n), 2: (job({"strip_width": p.cols[n].L + .05}, [(12.0, 33.0)]), n), 3: (job({"strip_width": 95.05}), m)}; p.jobs = 3
    a, b, c = ro.Snapshot(p).jobs; assert [j.kind for j in (a, b, c)] == ["fresh", "cont", "merge"] and c.base == pytest.approx(95)
    assert a.T == pytest.approx(20, abs=.5) and b.T == pytest.approx(8, abs=.5) and b.seen == 33.0 and a.seen == math.inf


class Run:
    """Stub engine: pieces in three rows; a warm start comes back unchanged."""
    err = ""; stopped = False
    def __init__(self, o, items, T, seed, workers, frac, warm=None): self.items, self.warm, self.T = items, warm, T
    def stop(self): self.stopped = True
    def run(self):
        time.sleep(.05)
        if self.warm: return self.warm["strip_width"], self.warm["items"]
        ids = [i for i, it in enumerate(self.items) for _ in it.slots]; return 46.0 * ((len(ids) + 2) // 3), [(i, 0.0, 46.0 * (k // 3), 30.0 * (k % 3)) for k, i in enumerate(ids)]


@pytest.mark.parametrize("learn", [0, 2])
def test_whole_search_with_threads(cfg, monkeypatch, learn):
    cfg(learn_gain=learn, roll_secs=.25, rollout=4, pair_share=0.0); monkeypatch.setattr(pl, "MarkerRun", Run); p = Planner(order(QTY), budget=6.0, procs=4); t = time.time(); p.run()
    assert time.time() - t < 8 and "choose_errors" not in p.stats and p.stats["roll_decisions"] > 0 and not p.last_err
    y = p.ilp(p.usable()); assert (np.array(list(y)).T @ list(y.values())).tolist() == p.q.tolist()


def test_real_order_gets_decisions(cfg):
    """An order of the exam: futures do fit into the default second."""
    o = Order.parse(json.load(open(os.path.join(HERE, "..", "data", "9968.json"), encoding="utf8")), "9968"); cfg(roll_secs=2.0, roll_cands=6)
    p = Planner(o, budget=370.0, procs=16); p.t0 = time.time() - 150
    for n in p.cand:
        if sum(n) <= 2: p.cols[n] = Column(n, float(p.A @ n) / o.W / .86, (), [1], 1, 30.0); p.model.add(n, 1.0, .86)
    assert ro.decide(p) and p.stats["roll_decisions"] == 1 and not p.last_err


# ---- luck of repeated mixes
def test_repeats_of_a_mix_share_most_of_their_luck(cfg):
    """One marker of a mix scatters as in Model; a second one is mostly the same again. What a nested marker has shown is expected again."""
    p = ready(sets=1); s = ro.Snapshot(p); new, old = (1, 1, 0, 0), (1, 0, 0, 0); W = [ro.World(s.sim, s.beliefs, k) for k in range(4000)]
    a, b = (np.array([w.fresh(new, k) for w in W]) for k in (0, 1)); assert a.std() == pytest.approx(.012, rel=.06) and np.corrcoef(a, b)[0, 1] == pytest.approx(.75, abs=.05)
    c = p.cols[old]; x = p.model.x(old, c.seconds / c.runs / float(p.pc @ old)); shown = p.util(old, c.L) - np.mean([x @ w.theta for w in W])
    d = np.array([w.fresh(old, 0) for w in W]); assert d.mean() == pytest.approx(.75 * shown, abs=.002)
    c.runs = 4; s = ro.Snapshot(p); assert np.mean([ro.World(s.sim, s.beliefs, k).fresh(old, 0) for k in range(1000)]) < d.mean()            # the best of four was partly luck


# ---- helper processes
def alive(pid):
    try: return open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError: return False


def exists(pid): return os.path.exists(f"/proc/{pid}")          # also a zombie


def until(f, seconds=15):
    end = time.time() + seconds
    while not f() and time.time() < end: time.sleep(.02)
    return f()


def crew_of(p, n=None):
    """The crew after all helpers have started."""
    ro.decide(p); c = ro.desk(p).crew; assert until(lambda: len(c.free) == (n or c.size), 40), (c.free, c.broken); return c, [h.proc.pid for h in c.team]


linux = pytest.mark.skipif(not os.path.exists("/proc/self/stat"), reason="needs /proc")


def test_a_helper_decides_like_the_lane_itself(cfg, helpers):
    cfg(roll_secs=20.0, rollout=3, base=60.0 / 300); p = ready(); snap = ro.Snapshot(p); twin = pickle.loads(pickle.dumps(snap)); c, _ = crew_of(p)
    a = c.claim().think(twin, 20.0, lambda: False); b = ro.think(snap, 20.0); assert [x.key for x in a[0]] == [x.key for x in b[0]] and a[1][0] == b[1][0]
    assert len(c.team) == 1 and until(lambda: len(c.free) == 1); got = ro.decide(p); assert got and p.stats["roll_decisions"] >= 1 and p.stats["roll_none_starting"] == 1; p.stop()


@linux
def test_stop_kills_the_helpers_in_the_middle_of_a_decision(cfg, helpers):
    cfg(roll_secs=30.0, rollout=10**6); p = ready(procs=8, budget=3000.0); c, pids = crew_of(p); assert len(pids) == 2 and all(map(alive, pids)); out = []
    th = threading.Thread(target=lambda: out.append(ro.decide(p))); th.start(); time.sleep(.5); assert th.is_alive(); t = time.time(); p.stop(); th.join(5)
    assert time.time() - t < .3 and out == [None] and until(lambda: not any(map(exists, pids)), 1.5) and ro.decide(p) is None


@linux
@pytest.mark.parametrize("how", ["time", "endgame", "gone"])
def test_helpers_end_with_the_search(cfg, helpers, how):
    cfg(); p = ready(); _, pids = crew_of(p)
    if how == "time": p.t0 = time.time() - 299.5
    elif how == "endgame": p.ending = True
    else: del p, _
    assert until(lambda: not any(map(exists, pids)), 3)


@linux
def test_helpers_die_with_the_parent():
    """A parent that is killed cannot clean up: the helpers see the end of their input."""
    code = ("import sys, time; sys.path[:0] = ['tests', '.']; import test_rollout as t; t.pl.CFG.update(rollout=10**6, roll_secs=60.0); p = t.ready(budget=30000.0)\n"
            "c, pids = t.crew_of(p); print(pids[0], flush=True); t.ro.decide(p)")
    r = subprocess.Popen([sys.executable, "-c", code], cwd=os.path.join(HERE, ".."), stdout=subprocess.PIPE, text=True); pid = int(r.stdout.readline()); time.sleep(.5); assert alive(pid)
    r.send_signal(signal.SIGKILL); r.wait(); r.stdout.close(); assert until(lambda: not alive(pid), 3)


@linux
def test_a_dead_helper_is_replaced_by_the_lane(cfg, helpers):
    cfg(roll_secs=1.0, rollout=3); p = ready(); c, pids = crew_of(p); os.kill(pids[0], signal.SIGKILL); assert until(lambda: c.broken) and not exists(pids[0])
    assert ro.decide(p) and not p.last_err and not ro.Local.lock.locked(); p.stop()


def test_no_helper_can_be_started(cfg, helpers, monkeypatch):
    cfg(roll_secs=1.0, rollout=3); monkeypatch.setattr(ro.sys, "executable", "/no/such/python"); p = ready(); ro.decide(p); c = ro.desk(p).crew; assert until(lambda: c.broken)
    assert ro.decide(p)
    with ro.Local.lock: assert ro.decide(p) is None and p.stats["roll_none_busy"] == 1
    p.stop()


def test_busy_helpers_are_not_waited_for(cfg, helpers):
    cfg(roll_secs=20.0); p = ready(budget=3000.0); c, _ = crew_of(p); h = c.claim(); t = time.time(); assert ro.decide(p) is None and time.time() - t < .3
    assert p.stats["roll_none"] == sum(v for k, v in p.stats.items() if k.startswith("roll_none_")) and "roll_decisions" not in p.stats; c.ready(h); p.stop()


@pytest.mark.parametrize("procs", [4, 16])
def test_whole_search_with_helpers(cfg, helpers, monkeypatch, procs):
    class Slow(Run):
        def run(self): time.sleep(min(self.T, 1.0)); return super().run()
    cfg(rollout=16, roll_secs=5.0, pair_share=0.0); monkeypatch.setattr(pl, "MarkerRun", Slow); p = Planner(order(QTY), budget=12.0, procs=procs); p.run(); s = p.stats
    assert s["roll_decisions"] > 0 and not p.last_err and "choose_errors" not in s and until(lambda: not ro.desk(p).crew.team, 3)
