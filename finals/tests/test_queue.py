"""One optimisation at a time; the others wait in order, can be cancelled, and nothing leaves engine processes behind."""

import os, subprocess, time
import pytest
from conftest import job_body, submit, wait_for

SLOW = {"FAKE_ENGINE_SECONDS": "60"}


def engine_children():
    """Live child processes of this test run that are the fake engine."""
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    return [line for line in out.splitlines() if f" {os.getpid()} " in line and "fake_engine.py" in line]


@pytest.fixture
def slow_engine(monkeypatch):
    for k, v in SLOW.items():
        monkeypatch.setenv(k, v)


def slow_job(client, **kw):
    return submit(client, job_body(budget=30, **kw))


def test_jobs_run_one_at_a_time_in_arrival_order(client, slow_engine):
    a, b, c = slow_job(client), slow_job(client), slow_job(client)
    sa = wait_for(client, a, lambda s: s["status"] == "running")
    sb, sc = client.get(f"/api/jobs/{b}").json(), client.get(f"/api/jobs/{c}").json()
    assert (sb["status"], sb["ahead"], sb["queue_position"], sb["queue_length"]) == ("queued", 1, 1, 2)
    assert (sc["status"], sc["ahead"], sc["queue_position"]) == ("queued", 2, 2)
    assert sc["wait_estimate_s"] > sb["wait_estimate_s"] > 0
    assert client.get("/api/health").json()["queue_length"] == 2
    client.post(f"/api/jobs/{a}/stop")
    wait_for(client, a)
    wait_for(client, b, lambda s: s["status"] == "running")
    assert client.get(f"/api/jobs/{c}").json()["ahead"] == 1  # c moved up
    for j in (b, c):
        client.post(f"/api/jobs/{j}/stop")
    wait_for(client, c)


def test_cancel_queued_job_at_once(client, slow_engine):
    a, b = slow_job(client), slow_job(client)
    wait_for(client, a, lambda s: s["status"] == "running")
    s = client.post(f"/api/jobs/{b}/stop").json()
    assert s["status"] == "error" and s["error"] == "Đã hủy trước khi bắt đầu tính." and s["outcome"] == "cancelled"
    assert client.get("/api/health").json()["queue_length"] == 0
    client.post(f"/api/jobs/{a}/stop")
    wait_for(client, a)
    assert client.get(f"/api/jobs/{b}").json()["status"] == "error"  # never started, stays cancelled


def test_stop_running_job_keeps_best_result(client, slow_engine):
    jid = slow_job(client)
    wait_for(client, jid, lambda s: s["phase"] == "Nén sơ đồ")
    time.sleep(1)  # the fake engine has printed its first layout
    t = time.time()
    client.post(f"/api/jobs/{jid}/stop")
    s = wait_for(client, jid, timeout=15)
    assert time.time() - t < 10, "stop must not wait for the time budget"
    assert (
        s["status"] == "done"
        and s["outcome"] == "stopped"
        and len(s["plans"]) == 1
        and s["plans"][0]["validation"]["ok"]
    )
    assert engine_children() == []


def test_stop_before_any_result_is_infeasible_not_a_crash(client, slow_engine):
    jid = slow_job(client, counts={"S": 1, "M": 1})
    client.post(f"/api/jobs/{jid}/stop")
    s = wait_for(client, jid, timeout=15)
    assert s["status"] in ("done", "infeasible", "error") and s["outcome"] in ("stopped", "completed", "cancelled")
    assert engine_children() == []


def test_per_client_limit_and_queue_limit(start_app, slow_engine):
    c = start_app(
        max_per_client=2, max_queued=2, trusted_proxies=("testclient",)
    )  # the test client plays the reverse proxy
    mine = [slow_job(c), slow_job(c)]
    r = c.post("/api/jobs", json=job_body())
    assert r.status_code == 429 and "tối đa 2" in r.json()["detail"]
    other = lambda n: {"x-forwarded-for": f"10.0.0.{n}"}
    r = c.post("/api/jobs", json=job_body(budget=30), headers=other(1))
    assert r.status_code == 200  # a different client still gets in (queue: 1 waiting + new = 2)
    r = c.post("/api/jobs", json=job_body(budget=30), headers=other(2))
    assert r.status_code == 429 and "Hàng đợi đang đầy" in r.json()["detail"]
    for j in mine:
        c.post(f"/api/jobs/{j}/stop")


def test_shutdown_stops_job_saves_best_and_kills_engines(start_app, slow_engine):
    c = start_app()
    jid = slow_job(c)
    wait_for(c, jid, lambda s: s["phase"] == "Nén sơ đồ")
    time.sleep(1)
    c.__exit__(None, None, None)  # server shutdown while the job runs
    assert engine_children() == []
    c2 = start_app(cookies_from=c)
    s = c2.get(f"/api/jobs/{jid}").json()
    assert s["status"] == "done" and s["outcome"] == "stopped" and s["plans"]


def test_kill_engine_children_kills_stray_processes():
    from server.processes import kill_engine_children

    stray = subprocess.Popen(["/bin/sleep", "60"])
    unrelated = subprocess.Popen(["/bin/cat"], stdin=subprocess.PIPE)
    try:
        time.sleep(0.2)
        assert kill_engine_children("/bin/sleep") == 1
        assert stray.wait(timeout=5) is not None and unrelated.poll() is None
    finally:
        unrelated.kill()
        stray.kill()


# ---- a job nobody watches any more (closed tab) is stopped; a reload or a short outage is not
def _queue(client):
    return client.app.state.cutplan.service().queue


def test_unwatched_running_job_is_stopped_and_keeps_best_result(client, slow_engine):
    jid = slow_job(client)
    wait_for(
        client, jid, lambda s: s["preview"] is not None, timeout=60
    )  # the first layout exists, so a stop keeps a result even on a loaded machine
    q = _queue(client)
    limit = q.settings.orphan_s
    q.reap_orphans(now=time.time() + limit - 5)  # a reload or short network loss: still waiting for the page
    assert client.get(f"/api/jobs/{jid}").json()["status"] == "running"
    q.reap_orphans(now=time.time() + limit + 5)  # nobody asked for longer than the limit
    s = wait_for(client, jid, timeout=15)
    assert (
        s["status"] == "done"
        and s["outcome"] == "stopped"
        and len(s["plans"]) == 1
        and s["plans"][0]["validation"]["ok"]
    )
    assert any("không còn ai theo dõi" in e["msg"] for e in s["log"])
    assert engine_children() == []


def test_poll_from_background_tab_gets_longer_grace(client, slow_engine):
    jid = slow_job(client)
    wait_for(client, jid, lambda s: s["status"] == "running")
    q = _queue(client)
    s = q.settings
    assert client.get(f"/api/jobs/{jid}?bg=1").status_code == 200
    q.reap_orphans(now=time.time() + s.orphan_s + 10)  # a throttled background tab polls rarely: not punished
    assert client.get(f"/api/jobs/{jid}?bg=1").json()["status"] == "running"
    q.reap_orphans(now=time.time() + s.orphan_hidden_s + 10)
    wait_for(client, jid, timeout=15)


def test_unwatched_waiting_job_is_cancelled_and_polling_keeps_it(client, slow_engine):
    a, b = slow_job(client), slow_job(client)
    wait_for(client, a, lambda s: s["status"] == "running")
    q = _queue(client)
    client.get(f"/api/jobs/{a}")  # a is watched, b is not
    live_b = q.live(b)
    live_b.last_seen -= q.settings.orphan_s + 10
    q.reap_orphans()
    assert client.get(f"/api/jobs/{b}").json()["outcome"] == "cancelled"
    assert client.get(f"/api/jobs/{a}").json()["status"] == "running"
    client.post(f"/api/jobs/{a}/stop")
    wait_for(client, a)


def test_orphan_check_can_be_switched_off(start_app, slow_engine):
    c = start_app(orphan_s=0)
    jid = slow_job(c)
    wait_for(c, jid, lambda s: s["status"] == "running")
    _queue(c).reap_orphans(now=time.time() + 100000)
    assert c.get(f"/api/jobs/{jid}").json()["status"] == "running"
    c.post(f"/api/jobs/{jid}/stop")
    wait_for(c, jid)
