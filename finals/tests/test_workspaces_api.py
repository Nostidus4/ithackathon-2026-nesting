"""Workspaces and the new endpoints through HTTP: cookie flow, isolation of every endpoint, versions, compare, sharing, deleting my data, limits."""

import copy, os, sqlite3, threading, time
import pytest
from fastapi.testclient import TestClient
from conftest import job_body, make_settings, submit, tiny_input, wait_for
from db_helpers import add_finished, plan
from server.app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(make_settings(tmp_path))


@pytest.fixture
def alice(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def bob(app, alice):
    return TestClient(app)  # another browser: its own cookie jar


@pytest.fixture
def anonymous(app, alice):
    return TestClient(app, cookies={})  # never posted anything: no cookie


def finished_marker(c, **kw):
    jid = submit(c, job_body("marker", budget=2, **kw))
    s = wait_for(c, jid)
    assert s["status"] == "done", s
    return jid, s


@pytest.fixture
def story(alice):
    """Alice: one finished marker job, one saved version V1 of it, V1 shared."""
    jid, s = finished_marker(alice)
    code = s["plans"][0]["id"]
    placements = s["plans"][0]["markers"][0]["placements"]
    v = alice.post(
        f"/api/jobs/{jid}/plans/{code}/versions",
        json={"markers": [{"marker_id": 1, "placements": placements}], "note": "bản thử"},
    )
    assert v.status_code == 201, v.text
    share = alice.post(f"/api/jobs/{jid}/plans/V1/share")
    assert share.status_code == 201
    oid = alice.get(f"/api/jobs/{jid}").json() and alice.get("/api/orders").json()[0]["order_id"]
    return {
        "job": jid,
        "code": code,
        "state": s,
        "version": v.json(),
        "token": share.json()["token"],
        "order": oid,
        "placements": placements,
    }


# ---------------------------------------------------------------- the cookie flow
def test_cookie_is_issued_by_the_first_submit_and_polling_works_at_once(app):
    with TestClient(app) as c:
        assert (
            c.get("/api/jobs").json() == []
            and "set-cookie" not in c.get("/api/jobs").headers
            and c.get("/api/me").json()["has_workspace"] is False
        )
        r = c.post("/api/jobs", json=job_body())
        cookie = r.headers["set-cookie"]
        assert (
            r.status_code == 200
            and cookie.startswith("cp_workspace=")
            and "HttpOnly" in cookie
            and "SameSite=lax" in cookie.replace("Lax", "lax")
            and "Path=/" in cookie
        )
        assert c.get(f"/api/jobs/{r.json()['job_id']}").status_code == 200  # the very next poll
        assert "set-cookie" not in c.get("/api/jobs").headers  # one workspace, not one per request
        assert c.get("/api/me").json()["has_workspace"] is True


def test_client_without_cookies_cannot_poll_and_token_is_never_stored(app, tmp_path):
    with TestClient(app) as c:
        r = c.post("/api/jobs", json=job_body())
        token = r.cookies["cp_workspace"]
        bare = TestClient(app)  # same job id, no cookie
        assert bare.get(f"/api/jobs/{r.json()['job_id']}").status_code == 404
        wait_for(c, r.json()["job_id"])
    assert token.encode() not in (tmp_path / "var" / "jobs.db").read_bytes()


def test_secure_flag_follows_https(app):
    with TestClient(app) as c:
        r = c.post("/api/jobs", json=job_body(), headers={"x-forwarded-proto": "https"})
        assert "Secure" in r.headers["set-cookie"]


# ---------------------------------------------------------------- isolation
def test_every_endpoint_hides_alices_data_from_others(story, bob, anonymous):
    j, code, o = story["job"], story["code"], story["order"]
    # a browser of someone else, and a browser with no cookie at all, must get the same answers: 404 / empty
    bob.post("/api/jobs", json=job_body(counts={"S": 1}))
    for who in (bob, anonymous):
        calls = [
            ("get", f"/api/jobs/{j}", None),
            ("post", f"/api/jobs/{j}/stop", None),
            ("get", f"/api/jobs/{j}/export", None),
            ("get", f"/api/jobs/{j}/export?plan=V1", None),
            ("patch", f"/api/jobs/{j}", {"name": "mine now"}),
            ("delete", f"/api/jobs/{j}", None),
            ("get", f"/api/jobs/{j}/plans", None),
            ("get", f"/api/jobs/{j}/plans/V1", None),
            (
                "post",
                f"/api/jobs/{j}/plans/{code}/versions",
                {"markers": [{"marker_id": 1, "placements": story["placements"]}]},
            ),
            ("patch", f"/api/jobs/{j}/plans/V1", {"note": "x"}),
            ("delete", f"/api/jobs/{j}/plans/V1", None),
            ("post", f"/api/jobs/{j}/plans/V1/share", None),
            ("delete", f"/api/jobs/{j}/plans/V1/share", None),
            ("get", f"/api/orders/{o}", None),
            ("get", f"/api/orders/{o}/input", None),
            ("get", f"/api/orders/{o}/compare", None),
            ("patch", f"/api/orders/{o}", {"name": "x"}),
            ("delete", f"/api/orders/{o}", None),
        ]
        for method, url, body in calls:
            r = getattr(who, method)(url, **({"json": body} if body is not None else {}))
            assert r.status_code == 404, (method, url, r.status_code, r.text)
        ask = who.post("/api/assistant/ask", json={"question": "Vì sao chọn phương án này?", "job_id": j})
        assert ask.status_code == 404
    assert j not in [r["job_id"] for r in bob.get("/api/jobs").json()] and story["order"] not in [
        r["order_id"] for r in bob.get("/api/orders").json()
    ]


def test_deleting_a_job_of_someone_else_that_is_still_in_memory_is_404(app, alice, bob, monkeypatch):
    jid, _ = finished_marker(alice)
    service = app.state.cutplan._service
    live = type("Live", (), {"id": jid, "workspace_id": -7, "finished": True})()
    bob.post("/api/jobs", json=job_body(counts={"S": 1}))
    monkeypatch.setattr(service.queue, "live", lambda j: live if j == jid else None)
    assert bob.delete(f"/api/jobs/{jid}").status_code == 404


def test_alice_still_has_everything_after_bob_deletes_his_data(story, alice, bob):
    bob.post("/api/jobs", json=job_body(counts={"S": 1}))
    bob.delete("/api/me")
    assert (
        alice.get(f"/api/jobs/{story['job']}").json()["plans"] == story["state"]["plans"]
        and alice.get(f"/api/jobs/{story['job']}/plans/V1").status_code == 200
    )


def test_the_assistant_answers_only_about_your_own_job(story, alice, bob):
    ok = alice.post("/api/assistant/ask", json={"question": "Vì sao chọn phương án này?", "job_id": story["job"]})
    assert ok.status_code == 200
    assert bob.post("/api/assistant/ask", json={"question": "Vì sao?", "job_id": story["job"]}).status_code == 404


# ---------------------------------------------------------------- saved versions
def test_saved_version_is_validated_and_measured_by_the_server(story, alice):
    v = story["version"]
    parent = story["state"]["plans"][0]
    assert (
        v["id"] == "V1"
        and v["source"] == "edited"
        and v["parent_code"] == story["code"]
        and v["note"] == "bản thử"
        and v["valid"] is True
        and v["recommended"] is False
    )
    assert (
        v["metrics"]["efficiency"] == pytest.approx(parent["metrics"]["efficiency"], rel=1e-12)
        and v["markers"][0]["length_mm"] == parent["markers"][0]["length_mm"]
    )
    assert [p["id"] for p in alice.get(f"/api/jobs/{story['job']}").json()["plans"]] == [
        story["code"]
    ]  # job state is unchanged: edited versions live next to it
    listing = {p["code"]: p for p in alice.get(f"/api/jobs/{story['job']}/plans").json()}
    assert set(listing) == {story["code"], "V1"} and listing["V1"]["shared"] is True and "markers" not in listing["V1"]
    assert (
        alice.get(f"/api/jobs/{story['job']}/export?plan=V1").json()["placements"]
        == alice.get(f"/api/jobs/{story['job']}/export").json()["placements"]
    )


def test_client_numbers_are_ignored_and_bad_layouts_are_saved_as_invalid(story, alice):
    j, code = story["job"], story["code"]
    pl = copy.deepcopy(story["placements"])
    forged = alice.post(
        f"/api/jobs/{j}/plans/{code}/versions",
        json={
            "markers": [{"marker_id": 1, "placements": pl, "efficiency": 99.9, "length_mm": 1}],
            "efficiency": 99.9,
            "metrics": {"efficiency": 99.9},
        },
    )
    assert forged.status_code == 201 and forged.json()["metrics"]["efficiency"] < 99
    pl[0]["vertices"] = copy.deepcopy(pl[1]["vertices"])  # two pieces on top of each other
    overlap = alice.post(
        f"/api/jobs/{j}/plans/{code}/versions", json={"markers": [{"marker_id": 1, "placements": pl}], "name": "chồng"}
    ).json()
    assert (
        overlap["valid"] is False
        and overlap["validation"]["errors"]
        and overlap["name"] == "chồng"
        and overlap["id"] == "V3"
    )
    missing = alice.post(
        f"/api/jobs/{j}/plans/{code}/versions", json={"markers": [{"marker_id": 1, "placements": pl[:-1]}]}
    ).json()
    assert missing["valid"] is False
    assert (
        alice.post(
            f"/api/jobs/{j}/plans/{code}/versions", json={"markers": [{"marker_id": 7, "placements": pl}]}
        ).status_code
        == 400
    )
    assert alice.post(f"/api/jobs/{j}/plans/{code}/versions", json={"markers": []}).status_code == 400
    assert (
        alice.post(
            f"/api/jobs/{j}/plans/ZZ/versions", json={"markers": [{"marker_id": 1, "placements": pl}]}
        ).status_code
        == 400
    )
    child = alice.post(
        f"/api/jobs/{j}/plans/V1/versions", json={"markers": [{"marker_id": 1, "placements": story["placements"]}]}
    ).json()
    assert child["parent_code"] == "V1"


def test_rename_note_delete_version(story, alice):
    j = story["job"]
    assert (
        alice.patch(f"/api/jobs/{j}/plans/V1", json={"name": "bản tốt", "note": "chọn cái này"}).json()["name"]
        == "bản tốt"
    )
    assert alice.get(f"/api/jobs/{j}/plans/V1").json()["note"] == "chọn cái này"
    assert alice.patch(f"/api/jobs/{j}/plans/V1", json={"name": ""}).status_code == 400
    assert alice.delete(f"/api/jobs/{j}/plans/{story['code']}").status_code == 409  # the algorithm's plan stays
    assert (
        alice.delete(f"/api/jobs/{j}/plans/V1").status_code == 204
        and alice.get(f"/api/jobs/{j}/plans/V1").status_code == 404
    )
    assert (
        alice.patch(f"/api/jobs/{j}", json={"name": "đơn của tôi"}).json()["name"] == "đơn của tôi"
        and alice.get("/api/jobs").json()[0]["name"] == "đơn của tôi"
    )
    assert (
        alice.patch(f"/api/orders/{story['order']}", json={"name": "PPJ"}).status_code == 200
        and alice.get(f"/api/orders/{story['order']}").json()["name"] == "PPJ"
    )


def test_share_link_is_read_only_revocable_and_replaceable(story, alice, anonymous):
    shared = anonymous.get(f"/api/shared/{story['token']}")
    assert shared.status_code == 200
    body = shared.json()
    assert (
        body["plan"]["id"] == "V1"
        and "job_id" not in body["plan"]
        and body["order"]["order"] == {"S": 20, "M": 20}
        and "set-cookie" not in shared.headers
    )
    assert (
        anonymous.delete(f"/api/shared/{story['token']}").status_code == 405
        and anonymous.get(f"/api/jobs/{story['job']}").status_code == 404
    )  # the link opens one plan, nothing else
    new = alice.post(f"/api/jobs/{story['job']}/plans/V1/share").json()["token"]
    assert (
        new != story["token"]
        and anonymous.get(f"/api/shared/{story['token']}").status_code == 404
        and anonymous.get(f"/api/shared/{new}").status_code == 200
    )
    assert (
        alice.delete(f"/api/jobs/{story['job']}/plans/V1/share").status_code == 204
        and anonymous.get(f"/api/shared/{new}").status_code == 404
    )
    assert anonymous.get("/api/shared/not-a-token").status_code == 404


# ---------------------------------------------------------------- orders, compare, history
def test_repeated_order_runs_again_and_is_listed_as_history(alice):
    first, _ = finished_marker(alice)
    second = submit(alice, job_body("marker", budget=2))
    now = alice.get(f"/api/jobs/{second}").json()
    assert now["status"] in ("queued", "running") and now["plans"] == [], (
        "a repeated order is computed again, never answered from the database"
    )
    wait_for(alice, second)
    orders = alice.get("/api/orders").json()
    assert (
        len(orders) == 1
        and orders[0]["n_jobs"] == 2
        and orders[0]["order"] == {"S": 20, "M": 20}
        and orders[0]["W"] == 1500
    )
    detail = alice.get(f"/api/orders/{orders[0]['order_id']}").json()
    assert {j["job_id"] for j in detail["jobs"]} == {first, second} and detail["jobs"][0]["created_at"] >= detail[
        "jobs"
    ][1]["created_at"]
    assert alice.get(f"/api/orders/{orders[0]['order_id']}/input").json()["order"] == {"S": 20, "M": 20}
    cmp = alice.get(f"/api/orders/{orders[0]['order_id']}/compare").json()
    assert (
        [p["job_id"] for p in cmp["plans"]].count(first) == 1
        and len(cmp["plans"]) == 2
        and cmp["plans"][0]["total_fabric_m"] <= cmp["plans"][1]["total_fabric_m"]
    )
    assert {"code", "name", "efficiency", "total_fabric_m", "valid", "settings", "job_created_at", "source"} <= set(
        cmp["plans"][0]
    ) and "markers" not in cmp["plans"][0]
    assert alice.get(f"/api/orders/{orders[0]['order_id']}/compare?limit=1").json()["plans"].__len__() == 1


def test_history_pagination_and_filters(app, alice):
    jid, _ = finished_marker(alice)
    store = app.state.cutplan.service().store
    ws = store.open_workspace(alice.cookies["cp_workspace"], False)[0]
    add_finished(store.db, ws, 30)
    page = alice.get("/api/jobs?limit=10&offset=5")
    assert len(page.json()) == 10 and page.headers["x-total-count"] == "31"
    assert page.json()[0]["created_at"] >= page.json()[-1]["created_at"]
    assert (
        len(alice.get("/api/jobs?kind=plan&limit=100").json()) == 30
        and len(alice.get("/api/jobs?kind=marker").json()) == 1
    )
    row = alice.get("/api/jobs?kind=marker").json()[0]
    assert {
        "job_id",
        "name",
        "kind",
        "status",
        "settings",
        "efficiency",
        "total_fabric_m",
        "elapsed_s",
        "created_at",
        "finished_at",
        "order_id",
    } <= set(row) and "placements" not in str(row)
    assert alice.get("/api/jobs?limit=0").status_code == 400 and alice.get("/api/jobs?kind=x").status_code == 400
    assert alice.get("/api/orders?limit=1").headers["x-total-count"] == "2"


def test_200_stored_jobs_endpoints_answer_under_50_ms(app, alice):
    jid, _ = finished_marker(alice)
    store = app.state.cutplan.service().store
    ws = store.open_workspace(alice.cookies["cp_workspace"], False)[0]
    add_finished(store.db, ws, 200, req=None)
    oid = alice.get("/api/orders").json()[0]["order_id"]
    target = alice.get("/api/jobs?limit=1").json()[0]["job_id"]
    for url in (
        "/api/jobs?limit=20",
        "/api/orders",
        f"/api/orders/{oid}",
        f"/api/orders/{oid}/compare",
        f"/api/jobs/{target}",
        f"/api/jobs/{target}/plans",
    ):
        alice.get(url)
        t = time.perf_counter()
        [alice.get(url) for _ in range(5)]
        ms = (time.perf_counter() - t) / 5 * 1000
        assert ms < 50, f"{url}: {ms:.1f} ms"


# ---------------------------------------------------------------- my data
def test_delete_my_data_stops_running_work_and_leaves_nothing(app, alice, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "60")
    running = submit(alice, job_body("marker", budget=30))
    wait_for(alice, running, lambda s: s["phase"] == "Nén sơ đồ")
    me = alice.get("/api/me").json()
    assert me["stored"]["jobs"] == 1 and me["limits"]["retention_days"] == 30
    r = alice.delete("/api/me")
    assert (
        r.status_code == 200 and "cp_workspace=" in r.headers["set-cookie"] and "Max-Age=0" in r.headers["set-cookie"]
    )
    time.sleep(2.5)  # the stopped job ends; it must not write itself back
    store = app.state.cutplan.service().store
    with store.db.read() as c:
        assert [
            c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("workspaces", "orders", "jobs", "plans", "markers")
        ] == [0, 0, 0, 0, 0]
    assert (
        alice.get(f"/api/jobs/{running}").status_code == 404
        and alice.get("/api/jobs").json() == []
        and app.state.cutplan.service().queue.busy is False
    )


def test_delete_job_and_order(alice, monkeypatch):
    jid, _ = finished_marker(alice)
    oid = alice.get("/api/orders").json()[0]["order_id"]
    assert (
        alice.delete(f"/api/jobs/{jid}").status_code == 204
        and alice.get(f"/api/jobs/{jid}").status_code == 404
        and alice.delete(f"/api/jobs/{jid}").status_code == 404
    )
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "60")
    run = submit(alice, job_body("marker", budget=30))
    wait_for(alice, run, lambda s: s["status"] == "running")
    assert alice.delete(f"/api/jobs/{run}").status_code == 409 and alice.delete(f"/api/orders/{oid}").status_code == 409
    alice.post(f"/api/jobs/{run}/stop")
    wait_for(alice, run)
    assert (
        alice.delete(f"/api/orders/{oid}").status_code == 204
        and alice.get(f"/api/orders/{oid}").status_code == 404
        and alice.get("/api/jobs").json() == []
    )


# ---------------------------------------------------------------- limits
def test_limits_per_workspace_and_per_address(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "60")
    app = create_app(
        make_settings(
            tmp_path,
            max_per_workspace=2,
            max_per_client=50,
            new_workspaces_per_hour=2,
            submits_per_min=1000,
            trusted_proxies=("testclient",),
        )
    )
    with TestClient(app) as a:
        ids = [submit(a, job_body("marker", budget=30)) for _ in range(2)]
        r = a.post("/api/jobs", json=job_body())
        assert r.status_code == 429 and "tối đa 2" in r.json()["detail"]
        b = TestClient(app)
        assert (
            b.post("/api/jobs", json=job_body("marker", budget=30), headers={"x-forwarded-for": "9.9.9.9"}).status_code
            == 200
        )  # another workspace is not blocked by Alice's
        c = TestClient(app)
        assert c.post("/api/jobs", json=job_body(), headers={"x-forwarded-for": "9.9.9.9"}).status_code == 200
        d = TestClient(app)
        r = d.post("/api/jobs", json=job_body(), headers={"x-forwarded-for": "9.9.9.9"})
        assert r.status_code == 429 and "phiên làm việc mới" in r.json()["detail"] and "set-cookie" not in r.headers
        for who in (a, b, c):
            [who.post(f"/api/jobs/{j['job_id']}/stop") for j in who.get("/api/jobs").json()]


def test_submit_rate_and_storage_quota_per_workspace(tmp_path):
    with TestClient(create_app(make_settings(tmp_path, submits_per_min=2))) as c:
        assert [c.post("/api/jobs", json=job_body(counts={"S": 1})).status_code for _ in range(3)] == [200, 200, 429]
    with TestClient(create_app(make_settings(tmp_path / "q", max_workspace_bytes=300))) as c:
        jid = submit(c)
        wait_for(c, jid)
        r = c.post("/api/jobs", json=job_body())
        assert r.status_code == 429 and "MB" in r.json()["detail"] and "xóa bớt" in r.json()["detail"]
        assert (
            c.delete(f"/api/jobs/{jid}").status_code == 204 and c.post("/api/jobs", json=job_body()).status_code == 200
        )


# ---------------------------------------------------------------- restart, interruption, disk trouble, readers while a job runs
def test_everything_survives_a_restart_with_the_same_cookie(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings)) as c:
        jid, s = finished_marker(c)
        c.post(
            f"/api/jobs/{jid}/plans/{s['plans'][0]['id']}/versions",
            json={"markers": [{"marker_id": 1, "placements": s["plans"][0]["markers"][0]["placements"]}]},
        )
        token = c.cookies["cp_workspace"]
    with TestClient(create_app(settings), cookies={"cp_workspace": token}) as c2:
        again = c2.get(f"/api/jobs/{jid}").json()
        assert again["plans"] == s["plans"] and again["trace"] == s["trace"]
        assert (
            c2.get(f"/api/jobs/{jid}/plans/V1").json()["metrics"]
            == c2.get(f"/api/jobs/{jid}/plans/{s['plans'][0]['id']}").json()["metrics"]
            and len(c2.get("/api/orders").json()) == 1
        )
        assert TestClient(c2.app).get(f"/api/jobs/{jid}").status_code == 404  # without the cookie it is gone from view


def _leftover(tmp_path, token, preview, status="running"):
    """What a killed server leaves in the file: a job saved as running (and a checkpoint with the best layout so far)."""
    from server.db import Provenance, Store
    from server.job import Job
    from server.schemas import JobRequest

    store = Store(tmp_path / "var" / "jobs.db", Provenance("t", None, 2), (30, 50, 10**9))
    ws = store.open_workspace(token, False)[0]
    job = Job(JobRequest(**job_body(budget=30)).model_dump(), "c", ws)
    job.status, job.t0, job.preview = status, time.time() - 5, preview
    store.start_job(job)
    store.checkpoint(job)
    store.close()
    return job.id


def test_running_job_is_interrupted_after_a_crash_with_its_last_best_plan(tmp_path):
    settings = make_settings(tmp_path)
    with TestClient(create_app(settings)) as c:
        jid, s = finished_marker(c)
        token = c.cookies["cp_workspace"]
        marker = s["plans"][0]["markers"][0]
    preview = {
        "counts": {"S": 1, "M": 1},
        "length_mm": marker["length_mm"],
        "efficiency": marker["efficiency"],
        "placements": marker["placements"],
    }
    with_best, without = _leftover(tmp_path, token, preview), _leftover(tmp_path, token, None)
    with TestClient(create_app(settings), cookies={"cp_workspace": token}) as c:
        a = c.get(f"/api/jobs/{with_best}").json()
        b = c.get(f"/api/jobs/{without}").json()
        assert (
            a["interrupted"]
            and a["outcome"] == "interrupted"
            and a["status"] == "done"
            and a["plans"][0]["validation"]["ok"]
        )
        assert b["interrupted"] and b["status"] == "error" and "khởi động lại" in b["error"] and b["plans"] == []
        assert (
            c.get("/api/jobs?limit=5").json()[0]["outcome"] == "interrupted"
            and c.get("/api/health").json()["queue_length"] == 0
        )


def test_newer_database_file_makes_the_server_refuse_to_start_politely(tmp_path):
    from server.db import Database, SchemaTooNew
    import sqlite3

    path = tmp_path / "var" / "jobs.db"
    Database(path).close()
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO schema_version VALUES (99, 'x', 0)")
    conn.commit()
    conn.close()
    with pytest.raises(SchemaTooNew, match="mới hơn"):
        with TestClient(create_app(make_settings(tmp_path))):
            pass


class FullDisk:
    """Stands in for the writer connection of a disk that refuses every write (the real SQLITE_FULL path is tested in test_db_store.py)."""

    def __init__(self, real):
        self.real = real

    in_transaction = False

    def execute(self, sql, *args):
        if sql.startswith("BEGIN"):
            raise sqlite3.OperationalError("database or disk is full")
        return self.real.execute(sql, *args)


def fill_disk(db):
    db._real_writer = db._writer
    db._writer = FullDisk(db._writer)


def free_disk(db):
    db._writer = db._real_writer


def test_disk_full_while_a_job_runs_the_job_still_finishes_and_says_not_saved(app, alice):
    store = app.state.cutplan.service().store
    first, _ = finished_marker(alice)
    fill_disk(store.db)
    try:
        jid = submit(alice, job_body("marker", budget=2))
        s = wait_for(alice, jid)
        assert s["status"] == "done" and s["plans"] and s["saved"] is False  # computed and shown, not stored
        h = alice.get("/api/health").json()
        assert h["saving"] is False and h["status"] == "degraded" and alice.get("/api/me").json()["saving"] is False
        assert alice.get(f"/api/jobs/{first}").status_code == 200  # reads of what is stored keep working
    finally:
        free_disk(store.db)
    done = submit(alice, job_body("marker", budget=2))
    assert wait_for(alice, done)["saved"] is True and alice.get("/api/health").json()["saving"] is True


def test_reads_stay_fast_while_a_job_runs_and_writes_happen(app, alice, monkeypatch):
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "60")
    store = app.state.cutplan.service().store
    finished_marker(alice)
    ws = store.open_workspace(alice.cookies["cp_workspace"], False)[0]
    add_finished(store.db, ws, 100)
    run = submit(alice, job_body("marker", budget=8))
    wait_for(alice, run, lambda s: s["status"] == "running")
    slowest, errors = [0.0], []

    def reader(n):
        c = TestClient(app, cookies=dict(alice.cookies))
        for _ in range(n):
            for url in ("/api/jobs?limit=20", "/api/orders", f"/api/jobs/{run}"):
                t = time.perf_counter()
                r = c.get(url)
                slowest[0] = max(slowest[0], time.perf_counter() - t)
                if r.status_code != 200:
                    errors.append((url, r.status_code))

    threads = [threading.Thread(target=reader, args=(15,)) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    alice.post(f"/api/jobs/{run}/stop")
    wait_for(alice, run)
    assert errors == [] and slowest[0] < 1.0, (errors[:3], slowest[0])


def test_health_and_docs_list_the_new_endpoints(alice):
    spec = alice.get("/api/openapi.json").json()["paths"]
    assert {
        "/api/orders",
        "/api/orders/{order_id}/compare",
        "/api/jobs/{job_id}/plans/{code}/versions",
        "/api/jobs/{job_id}/plans/{code}/share",
        "/api/shared/{token}",
        "/api/me",
    } <= set(spec)


def test_huge_order_id_is_404_not_500(client):
    for path in (
        "/api/orders/99999999999999999999",
        "/api/orders/99999999999999999999/compare",
        "/api/orders/99999999999999999999/input",
        "/api/orders/0",
    ):
        r = client.get(path)
        assert r.status_code == 404, path
    assert client.patch("/api/orders/99999999999999999999", json={"name": "x"}).status_code == 404
    assert client.delete("/api/orders/99999999999999999999").status_code == 404
    assert client.get("/api/jobs?order_id=99999999999999999999").status_code == 400


def test_order_card_best_efficiency_counts_whole_plans_only(client):
    """A single marker or a re-nest from the editor always looks better than a whole order; it must not set the card's "best"."""
    plan = submit(client, job_body("plan", budget=5))
    wait_for(client, plan, timeout=60)
    marker = submit(client, job_body("marker", counts={"S": 1}))
    wait_for(client, marker, timeout=60)
    rows = client.get("/api/orders").json()
    assert len(rows) == 1
    plan_eff = client.get(f"/api/jobs/{plan}/plans").json()[0]["efficiency"]
    assert rows[0]["best_efficiency"] == __import__("pytest").approx(plan_eff)
    assert rows[0]["n_jobs"] == 2
