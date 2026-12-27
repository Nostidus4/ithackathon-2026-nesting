"""Orders with very few size mixes (one size, or max_sets = 1) used to push the repeat penalty past the predicted
utilisation: lengths became infinite or negative, every worker died and the run ended early with a poor plan."""

import json, math
import pytest
from server import planner as PL
from server.core import Order

RAW = {
    "W": 1500,
    "order": {"M": 105},
    "pieces": [{"id": "A", "size": "M", "quantity": 1, "vertices": [[0, 0], [400, 0], [400, 300], [0, 300]]}],
}
RAW4 = json.load(open("data/228.json"))


def loaded(raw, limits=None, runs=500):
    """A planner in the middle of a run in which every mix has been repeated many times."""
    p = PL.Planner(Order.parse(raw, "t"), "free", limits or {}, budget=100, seed=0)
    for n in p.cand:
        c = p.cols.setdefault(n, PL.Column(n))
        c.L = float(p.A @ n) / (p.o.W * 0.85)
        c.runs = runs
        c.placed = [(0, 0.0, 0.0, 0.0)]
    p.shifted = lambda c, dx=0.01: []
    p.concat = lambda a, b: ((), {"strip_width": a.L + b.L, "items": []})
    return p


@pytest.mark.parametrize("raw,limits", [(RAW, None), (RAW, {"max_sets": 1}), (RAW4, {"max_sets": 1}), (RAW4, None)])
def test_choose_survives_many_repeats(raw, limits, monkeypatch):
    p = loaded(raw, limits)
    seen = []
    lp, ip = p.lp, p.ip
    p.lp = lambda ns, L, *a, **k: (seen.extend(L), lp(ns, L, *a, **k))[1]
    p.ip = lambda ns, L, *a, **k: (seen.extend(L), ip(ns, L, *a, **k))[1]
    for f in (0.2, 0.35, 0.45, 0.6, 0.95):
        monkeypatch.setattr(p, "elapsed", lambda f=f: f * p.budget)
        for _ in range(5):
            kind, n, *_ = p.choose()
            assert sum(n) >= 1
    assert seen and all(math.isfinite(x) and x > 0 for x in seen)


def test_worker_survives_a_failing_choice(monkeypatch):
    p = PL.Planner(Order.parse(RAW, "t"), "free", {}, budget=3, seed=0, procs=2)
    jobs = []

    class Run:
        err = ""

        def __init__(self, *a):
            jobs.append(1)

        def run(self):
            return None

        def stop(self):
            pass

    monkeypatch.setattr(PL, "MarkerRun", Run)
    monkeypatch.setattr(p, "choose", lambda: 1 / 0)
    import threading

    t = threading.Thread(target=p.worker, daemon=True)
    t.start()
    t.join(1.0)
    p.stop_flag = True
    t.join(3)
    assert len(jobs) > 1 and p.stats["choose_errors"] > 1 and not t.is_alive()


def test_small_kits_get_larger_markers_and_normal_orders_do_not():
    dev3 = PL.Planner(Order.parse(json.load(open("data/dev3-105-pcs.json")), "d"), "free", {})
    assert (dev3.kf, dev3.km) == (16, 16)
    assert PL.Planner(dev3.o, "free", {"max_sets": 5}).kf == 5
    for nm in (
        "228",
        "Z80252",
        "44720",
        "232161",
        "282626",
        "54304",
        "9968",
        "IN51",
        "PPJ-QJM-002-100CT",
        "V3207-BLUE",
    ):
        p = PL.Planner(Order.parse(json.load(open(f"data/{nm}.json")), nm), "free", {})
        assert (p.kf, p.km) == (3, 12), nm
