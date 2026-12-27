"""The log of what the model predicted before each job and what came out (shown as "AI đã học gì?"). Fake engine; plumbing, not efficiency."""

import json, pathlib
import numpy as np
import server.planner as PL
from server.core import Order
from conftest import job_body, submit, tiny_input, wait_for

RAW = json.loads((pathlib.Path(__file__).parents[1] / "data/44720.json").read_text(encoding="utf8"))


def planner(seed=0, budget=6):
    return PL.Planner(Order.parse(RAW, "t"), "free", {}, budget=budget, seed=seed, procs=2)


def test_entries_are_recorded_with_real_numbers():
    p = planner()
    p.run()
    r = p.decisions_report()
    assert (
        r and r["items"] and sum(r["counts"].values()) >= len(r["items"]) and r["counts"]["fresh"] == p.stats["fresh"]
    )
    fresh = [e for e in r["items"] if e["kind"] == "fresh"]
    assert fresh
    for e in fresh:
        assert e["predicted"] is not None and 0 <= e["predicted"] <= 1 and e["sd"] > 0 and set(e["mix"]) <= set(p.S)
        assert e["actual"] is None or 0 < e["actual"] <= 1
    assert any(e["actual"] is not None for e in fresh)
    for e in r["items"]:
        if e["kind"] != "fresh":
            assert e["predicted"] is None and e["before"] is None or e["before"] > 0


def test_recording_does_not_touch_the_random_streams():
    p = planner()
    n = p.cand[0]
    p.model.add(n, 0.1, 0.8)
    a, b = p.rng.bit_generator.state, p.r.getstate()
    e = p.dec_open("fresh", n, 3.0)
    p.dec_close(e, n, (1000.0, []), True)
    assert p.rng.bit_generator.state == a and p.r.getstate() == b
    assert e["actual"] == round(p.util(n, 1000.0), 4) and e["better"] is True
    c = p.dec_open("fresh", n, 3.0)
    p.dec_close(c, n, None, False)
    assert c["actual"] is None and c["after"] is None  # a job that was cut


def test_prediction_matches_the_models_own_mean():
    p = planner()
    n = p.cand[0]
    x = p.model.x(n, 3.0 / float(p.pc @ n))
    want = float(x @ np.linalg.inv(p.model.P) @ p.model.b)
    assert abs(p.dec_open("fresh", n, 3.0)["predicted"] - min(1, max(0, want))) < 1e-4


def test_list_is_capped_but_counts_stay_right():
    p = planner()
    n = p.cand[0]
    for _ in range(p.DEC_CAP + 25):
        p.dec_open("fresh", n, 3.0)
    r = p.decisions_report()
    assert len(r["items"]) == p.DEC_CAP and r["counts"]["fresh"] == p.DEC_CAP + 25


def test_a_failing_record_never_reaches_the_worker(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no solve")

    monkeypatch.setattr(np.linalg, "solve", boom)  # the one linear solve of dec_open fails every time
    p = planner()
    assert p.dec_open("fresh", p.cand[0], 3.0) is None and "decisions" in p.last_err
    p.dec_close(None, p.cand[0], None, False)
    p.dec_close({"kind": "fresh"}, p.cand[0], ("x", []), True)  # garbage in: no exception
    q = planner()
    q.run()
    assert q.best_u > 0 and q.decisions_report() is None or q.decisions_report()["counts"].get("end", 0) >= 0


def test_same_seed_with_and_without_recording_chooses_the_same_first_jobs():
    def first(rec):
        p = planner(seed=3, budget=3)
        if not rec:
            p.dec_open = lambda *a, **k: None
            p.dec_close = lambda *a, **k: None
        out = []
        with p.lock:
            for _ in range(8):
                kd, n, *_ = p.choose()
                out.append((kd, n))
        return out

    assert first(True) == first(False)


def test_api_has_decisions_only_when_finished_and_for_plan_kind(client):
    jid = submit(client, job_body("plan", budget=5, input=tiny_input({"S": 20, "M": 12})))
    s = wait_for(client, jid, timeout=60)
    assert s["status"] == "done"
    d = s["decisions"]
    assert d["items"] and d["counts"]["fresh"] >= 1 and d["cap"] > 0
    assert all(
        set(e) == {"t", "kind", "mix", "predicted", "sd", "actual", "better", "before", "after"} for e in d["items"]
    )
    json.dumps(d)
    jid = submit(client, job_body("marker", budget=2, counts={"S": 1, "M": 1}))
    assert "decisions" not in wait_for(client, jid)
