"""Finished jobs survive a restart; a job that was running is reported as interrupted; the history is small and has no geometry."""
import json
from conftest import job_body, make_settings, submit, wait_for
from server.job import INTERRUPTED_TEXT, Job
from server.schemas import JobRequest
from server.storage import JobStore


def test_finished_job_survives_restart(start_app):
    c = start_app(); jid = submit(c); before = wait_for(c, jid); assert before["status"] == "done"
    c.__exit__(None, None, None)
    c2 = start_app(); after = c2.get(f"/api/jobs/{jid}").json()
    assert after["status"] == "done" and after["plans"] == before["plans"] and after["trace"] == before["trace"] and after["job_id"] == jid
    assert c2.get(f"/api/jobs/{jid}/export").status_code == 200
    ask = c2.post("/api/assistant/ask", json={"question": "Vì sao chọn phương án này?", "job_id": jid})
    assert ask.status_code == 200                                              # the assistant can answer about a stored job


def test_history_lists_recent_jobs_without_geometry(client):
    first = submit(client, job_body(name="don-mot"))
    wait_for(client, first); second = submit(client, job_body(name="don-hai")); wait_for(client, second)
    rows = client.get("/api/jobs?limit=5").json()
    assert [r["job_id"] for r in rows] == [second, first]                       # newest first
    r = rows[0]
    assert {"job_id", "name", "kind", "status", "settings", "efficiency", "total_fabric_m", "elapsed_s", "created_at", "finished_at"} <= set(r)
    assert r["name"] == "don-hai" and r["kind"] == "marker" and r["status"] == "done" and 0 < r["efficiency"] <= 100 and r["total_fabric_m"] > 0
    assert r["settings"]["mode"] == "free" and set(r["settings"]["limits"]) == {"max_layers", "max_sets", "max_length"}
    assert "placements" not in json.dumps(rows) and "vertices" not in json.dumps(rows)
    assert len(client.get("/api/jobs?limit=1").json()) == 1 and client.get("/api/jobs?limit=0").status_code == 400


def test_database_is_capped(start_app):
    c = start_app(max_stored_jobs=3); ids = []
    for i in range(5): ids.append(submit(c, job_body(name=f"n{i}", counts={"S": 1}))); wait_for(c, ids[-1])
    assert c.get("/api/health").json()["stored_jobs"] == 3
    assert [r["job_id"] for r in c.get("/api/jobs?limit=10").json()] == ids[:1:-1]    # the three newest
    assert c.get(f"/api/jobs/{ids[0]}").status_code == 404


def _checkpoint(tmp_path, preview, status="running"):
    """What a crashed server leaves behind: a row saved while the job was running."""
    job = Job(JobRequest(**job_body(budget=30)).model_dump(), "c")
    job.status, job.t0, job.preview = status, 1.0, preview
    store = JobStore(make_settings(tmp_path).data_dir / "jobs.db", 100); store.save(job); store.close()
    return job.id


def test_running_job_is_reported_interrupted_with_last_best_plan(start_app, tmp_path):
    c = start_app(); done = submit(c); marker = wait_for(c, done)["plans"][0]["markers"][0]; c.__exit__(None, None, None)
    preview = {"counts": marker["counts"], "length_mm": marker["length_mm"], "efficiency": marker["efficiency"], "placements": marker["placements"]}
    with_best, without_best = _checkpoint(tmp_path, preview), _checkpoint(tmp_path, None)
    c2 = start_app()
    s = c2.get(f"/api/jobs/{with_best}").json()
    assert s["interrupted"] is True and s["outcome"] == "interrupted" and s["status"] == "done" and s["plans"][0]["validation"]["ok"] and s["progress"] == 1.0
    s = c2.get(f"/api/jobs/{without_best}").json()
    assert s["interrupted"] is True and s["status"] == "error" and s["error"] == INTERRUPTED_TEXT and s["plans"] == []
    assert {r["job_id"]: r["outcome"] for r in c2.get("/api/jobs").json()}[without_best] == "interrupted"


def test_queued_job_left_by_a_crash_is_interrupted(start_app, tmp_path):
    jid = _checkpoint(tmp_path, None, status="queued")
    s = start_app().get(f"/api/jobs/{jid}").json(); assert s["status"] == "error" and s["interrupted"] is True


def test_damaged_checkpoint_does_not_stop_the_server_from_starting(start_app, tmp_path):
    jid = _checkpoint(tmp_path, {"counts": {"S": 1}, "length_mm": 1, "efficiency": 1, "placements": [{"vertices": []}]})
    s = start_app().get(f"/api/jobs/{jid}").json(); assert s["status"] == "error" and s["interrupted"] is True


def test_shared_history_is_off_unless_enabled(start_app):
    r = start_app(public_history=False).get("/api/jobs"); assert r.status_code == 403 and isinstance(r.json()["detail"], str)
