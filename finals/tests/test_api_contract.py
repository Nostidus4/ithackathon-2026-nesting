"""Every endpoint, success and error shapes. Errors must be Vietnamese strings in `detail`, unknown ids 404, bodies bounded."""

import copy, json
import pytest
from conftest import job_body, make_settings, submit, tiny_input, wait_for


def test_health(client):
    h = client.get("/api/health").json()
    assert (
        h["status"] == "ok"
        and h["engine_present"] is True
        and h["cores"] == 2
        and h["queue_length"] == 0
        and h["running"] is False
    )
    assert {"version", "max_queued", "stored_jobs", "uptime_s"} <= set(h)
    assert "path" not in json.dumps(h).lower()


def test_health_degraded_without_engine(client, monkeypatch):
    from server import core

    monkeypatch.setattr(core, "ENGINE", "/nonexistent/marker")
    h = client.get("/api/health").json()
    assert h["status"] == "degraded" and h["engine_present"] is False


def test_samples(client):
    names = client.get("/api/samples").json()
    assert len(names) >= 10 and {"name", "W", "order"} <= set(names[0])
    s = client.get(f"/api/samples/{names[0]['name']}").json()
    assert {"W", "order", "pieces"} <= set(s)
    r = client.get("/api/samples/nope")
    assert r.status_code == 404 and "bộ dữ liệu" in r.json()["detail"]
    assert client.get("/api/samples/..%2Fserver%2Fapp").status_code == 404


def test_openapi_docs_available(client):
    spec = client.get("/api/openapi.json").json()
    paths = spec["paths"]
    assert {
        "/api/jobs",
        "/api/jobs/{job_id}",
        "/api/jobs/{job_id}/stop",
        "/api/jobs/{job_id}/export",
        "/api/validate",
        "/api/health",
        "/api/samples",
    } <= set(paths)
    assert "JobRequest" in spec["components"]["schemas"] and client.get("/api/docs").status_code == 200


# ---------------------------------------------------------------- validate
def _plan_result(client):
    jid = submit(client, kind="marker")
    s = wait_for(client, jid)
    assert s["status"] == "done", s
    return jid, s


def test_validate_accepts_exported_result_and_rejects_tampering(client):
    jid, s = _plan_result(client)
    result = client.get(f"/api/jobs/{jid}/export").json()
    ok = client.post(
        "/api/validate", json={"input": tiny_input({"S": 1, "M": 1}), "result": result, "mode": "free"}
    ).json()
    assert ok["ok"] is True and ok["errors"] == []
    bad = copy.deepcopy(result)
    bad["placements"].pop()
    r = client.post("/api/validate", json={"input": tiny_input({"S": 1, "M": 1}), "result": bad, "mode": "free"}).json()
    assert r["ok"] is False and r["errors"] and all(isinstance(e["message"], str) for e in r["errors"])


def test_validate_errors(client):
    assert client.post("/api/validate", json={"input": {}, "result": "x"}).status_code == 400
    r = client.post("/api/validate", json={"input": {}, "result": {}, "mode": "diagonal"})
    assert r.status_code == 400 and "mode" in r.json()["detail"]
    garbage = client.post("/api/validate", json={"input": {"W": "x"}, "result": {"markers": 5}}).json()
    assert garbage["ok"] is False and garbage["errors"]  # explained, not a server error


# ---------------------------------------------------------------- creating jobs: bad requests
def _bad(client, mutate, expect):
    body = job_body()
    mutate(body)
    r = client.post("/api/jobs", json=body)
    assert r.status_code == 400, (r.status_code, r.text)
    assert isinstance(r.json()["detail"], str) and expect in r.json()["detail"], r.json()["detail"]


@pytest.mark.parametrize(
    "mutate, expect",
    [
        (lambda b: b.update(kind="dance"), "kind"),
        (lambda b: b["input"].update(W=-5), "input.W"),
        (lambda b: b["input"].update(W=1e9), "input.W"),
        (lambda b: b["input"].pop("order"), "input.order"),
        (lambda b: b["input"].update(order={"S": 0, "M": 0}), "không có sản phẩm nào"),
        (lambda b: b["input"].update(order={"S": -3}), "số lượng"),
        (lambda b: b["input"].update(order={"XXL": 5}), "cỡ XXL có trong đơn hàng nhưng không có rập"),
        (lambda b: b["input"].update(order={"M": 5, "m": 7}), "hai cách ghi của cùng một cỡ"),
        (lambda b: b["input"]["order"].update({"": 5}), "Tên cỡ đang để trống"),
        (lambda b: b["input"]["pieces"][0].update(size=None), "input.pieces.0.size"),
        (lambda b: b["input"].update(order={"S": 10, "L": 5}), "cỡ L"),
        (lambda b: b["input"].update(pieces=[]), "input.pieces"),
        (lambda b: b["input"]["pieces"][0].update(vertices=[[0, 0], [1, 1]]), "ít nhất 3 đỉnh"),
        (lambda b: b["input"]["pieces"][0].update(vertices=[[0, 0], [1, 0], [2, 0]]), "suy biến"),
        (lambda b: b["input"]["pieces"][0].update(vertices=[[0, 0, 1], [1, 0], [1, 1]]), "vertices"),
        (lambda b: b["input"]["pieces"][0].update(quantity=0), "quantity"),
        (lambda b: b["input"]["pieces"][0].update(quantity=1.5), "quantity"),
        (lambda b: b["input"]["pieces"][0].update(vertices=[[0, 0]] * 2001), "đỉnh"),
        (lambda b: b["input"].update(pieces=b["input"]["pieces"] * 101), "input.pieces"),
        (lambda b: b.update(mode="diagonal"), "mode"),
        (lambda b: b["limits"].update(max_layers=0), "max_layers"),
        (lambda b: b["limits"].update(max_length=-1), "max_length"),
        (lambda b: b["limits"].update(max_sets="many"), "max_sets"),
        (lambda b: b.update(time_budget_s=0.1), "time_budget_s"),
        (lambda b: b.update(time_budget_s=99999), "time_budget_s"),
        (lambda b: b.update(counts={"S": -1}), "counts"),
        (lambda b: b.update(counts={"S": 1, "XL": 2}), "XL"),
        (lambda b: b.update(piece_rot=[{"size": "S", "id": "R1", "angle": 90}]), "angle"),
    ],
)
def test_create_job_rejects_bad_input(client, mutate, expect):
    _bad(client, mutate, expect)


def test_renest_requires_valid_placements(client):
    for extra, expect in [
        ({}, "sơ đồ trống"),
        ({"placements": []}, "sơ đồ trống"),
        (
            {
                "placements": [{"set_id": 1, "size": "S", "piece_id": "R1", "vertices": [[0, 0], [1, 0], [1, 1]]}],
                "locked": [4],
            },
            "locked",
        ),
        ({"placements": [{"set_id": 1, "size": "S", "piece_id": "ZZ", "vertices": [[0, 0], [1, 0], [1, 1]]}]}, "ZZ"),
    ]:
        r = client.post("/api/jobs", json=job_body("renest", **extra))
        assert r.status_code == 400 and expect in r.json()["detail"], (extra, r.text)


def test_non_json_and_wrong_type_bodies(client):
    r = client.post("/api/jobs", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422 and "JSON" in r.json()["detail"]
    r = client.post("/api/jobs", json=[1, 2, 3])
    assert r.status_code == 400 and isinstance(r.json()["detail"], str)
    assert client.post("/api/jobs").status_code in (400, 422)


def test_body_size_limit(tmp_path, start_app):
    c = start_app(max_body_bytes=20_000)
    body = job_body()
    body["name"] = "x" * 100
    body["input"]["pieces"][0]["extra"] = "y" * 30_000
    r = c.post("/api/jobs", json=body)
    assert r.status_code == 413 and "quá lớn" in r.json()["detail"]
    chunked = c.post(
        "/api/jobs", content=(b"x" * 30_000 for _ in range(1)), headers={"Content-Type": "application/json"}
    )
    assert chunked.status_code == 413


def test_unknown_job_ids_404(client):
    for method, path in [("get", "/api/jobs/nope"), ("post", "/api/jobs/nope/stop"), ("get", "/api/jobs/nope/export")]:
        r = getattr(client, method)(path)
        assert r.status_code == 404 and "Không tìm thấy" in r.json()["detail"], path


# ---------------------------------------------------------------- a job end to end
def test_job_lifecycle_and_export(client):
    jid, s = _plan_result(client)
    assert (
        s["kind"] == "marker"
        and s["progress"] == 1.0
        and s["ahead"] == 0
        and s["outcome"] == "completed"
        and s["interrupted"] is False
    )
    assert {
        "job_id",
        "status",
        "error",
        "phase",
        "progress",
        "elapsed_s",
        "log",
        "trace",
        "plans",
        "ahead",
        "preview",
        "mixes",
    } <= set(s)
    plan = s["plans"][0]
    assert plan["validation"]["ok"] and plan["id"] == "M1" and len(plan["markers"]) == 1
    exp = client.get(f"/api/jobs/{jid}/export")
    assert exp.status_code == 200 and "attachment" in exp.headers["content-disposition"]
    assert set(exp.json()) == {"markers", "placements"} and all("rotation" not in q for q in exp.json()["placements"])
    assert client.get(f"/api/jobs/{jid}/export?plan=P9").status_code == 404
    stop = client.post(f"/api/jobs/{jid}/stop")
    assert stop.status_code == 200 and stop.json()["status"] == "done"  # stopping a finished job changes nothing


def test_infeasible_limit_is_reported_not_raised(client):
    jid = submit(client, kind="marker", limits={"max_layers": None, "max_sets": 2, "max_length": None}, counts={"S": 3})
    s = wait_for(client, jid)
    assert s["status"] == "infeasible" and "số bộ tối đa" in s["error"]


def test_marker_with_missing_pieces_is_rejected_up_front(client):
    r = client.post("/api/jobs", json=job_body(counts={"L": 1}))
    assert r.status_code == 400 and "«L»" in r.json()["detail"] and "(các cỡ có: S, M)" in r.json()["detail"]


def test_wrong_size_name_message_is_plain_vietnamese(client):
    """Any size name is accepted; a size that is ordered but has no pieces, or a size the input does not have, is said in plain words."""
    body = job_body()
    body["input"]["order"] = {"XXL": 5}
    detail = client.post("/api/jobs", json=body).json()["detail"]
    assert "XXL" in detail and "không có rập" in detail and " or " not in detail and "Literal" not in detail
    body = job_body()
    body["input"]["pieces"][0]["size"] = "XXL"
    assert client.post("/api/jobs", json=body).status_code == 200  # a size that only the pieces have is not an error
