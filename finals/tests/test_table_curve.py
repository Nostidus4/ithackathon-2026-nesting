"""kind=table_curve with the fake engine: plumbing, monotone curve, recommendation rules."""

from conftest import job_body, submit, tiny_input, wait_for
from server.kinds.table_curve import recommend


def _pt(L, eff, fab, src="measured"):
    return {"length_mm": L, "efficiency": eff, "fabric_m": fab, "valid": True, "source": src}


def test_curve_job_points_monotone_and_valid(client):
    body = job_body(
        "table_curve",
        budget=20,
        input=tiny_input({"S": 6, "M": 6}),
        limits={"max_layers": None, "max_sets": 3, "max_length": 600},
    )
    s = wait_for(client, submit(client, body), timeout=90)
    assert s["status"] == "done", s["error"]
    c = s["curve"]
    pts = [p for p in c["points"] if p["efficiency"] is not None]
    assert c["done"] and len(c["points"]) >= 3 and pts and all(p["valid"] for p in pts)
    effs = [p["efficiency"] for p in pts]
    assert effs == sorted(effs)
    assert all(p["longest_marker_mm"] <= p["length_mm"] + 0.01 for p in pts) and c["recommendation"]["text"]


def test_user_lengths_below_one_set_are_not_given_a_value(client):
    body = job_body(
        "table_curve",
        budget=15,
        input=tiny_input({"S": 4}),
        lengths=[5, 400, 800],
        limits={"max_layers": None, "max_sets": 2, "max_length": None},
    )
    s = wait_for(client, submit(client, body), timeout=90)
    c = s["curve"]
    low = next(p for p in c["points"] if p["length_mm"] == 5)
    assert low["efficiency"] is None and low["status"] == "infeasible"


def test_recommend_rules():
    pts = [_pt(1500, 73.4, 1074), _pt(2500, 84.3, 990), _pt(5000, 85.2, 980), _pt(6000, 85.1, 981)]
    assert "Không đáng đổi" in recommend(pts, 5000)["text"]
    r = recommend(pts, 1500)
    assert r["worth_changing"] and r["recommended_mm"] == 2500 and "2.500 mm" in r["text"] and r["delta_fabric_m"] == 84
    assert "Không đáng đổi" in recommend([_pt(2500, 84.3, 990), _pt(5000, 84.5, 989)], 5000)["text"]
    small = recommend([_pt(2500, 84.0, 990), _pt(5000, 84.9, 980)], 2500)
    assert not small["worth_changing"] and "Không đáng đổi" in small["text"]  # 0.9 points: below the 1-point band
    assert recommend(pts, 5000)["disclaimer"] and recommend([], 1)["disclaimer"]
    assert "chưa" in recommend([], 5000)["text"].lower()


def test_recommend_near_best_has_no_zero_gap_text():
    t = recommend([_pt(3000, 84.2, 712), _pt(5000, 84.56, 709.5), _pt(7500, 84.56, 709.2)], 5000)["text"]
    assert "0,0 điểm" not in t


def test_curve_over_http_survives_restart_and_is_listed(tmp_path):
    """Cookie jar = one browser. The finished curve comes back after a restart, through the new job_curves table, and GET /api/jobs?kind= finds it."""
    from fastapi.testclient import TestClient
    from conftest import make_settings
    from server.app import create_app

    settings = make_settings(tmp_path)
    body = job_body(
        "table_curve",
        budget=15,
        input=tiny_input({"S": 6, "M": 6}),
        limits={"max_layers": None, "max_sets": 3, "max_length": 600},
    )
    with TestClient(create_app(settings)) as c:
        s = wait_for(c, submit(c, body), timeout=90)
        jid = s["job_id"]
        assert s["status"] == "done" and s["curve"]["done"] and s["curve"]["recommendation"]["disclaimer"]
        listed = c.get("/api/jobs", params={"kind": "table_curve"}).json()
        assert [j["job_id"] for j in listed] == [jid]
        assert c.get("/api/jobs", params={"kind": "plan"}).json() == []
        token = c.cookies["cp_workspace"]
    with TestClient(create_app(settings), cookies={"cp_workspace": token}) as c2:
        again = c2.get(f"/api/jobs/{jid}").json()
        assert again["curve"] == s["curve"] and again["status"] == "done"
        assert TestClient(c2.app).get(f"/api/jobs/{jid}").status_code == 404  # another browser does not see it


def test_migration_creates_the_curve_table(tmp_path):
    from server.db.database import Database

    db = Database(tmp_path / "x.db")
    with db.read() as c:
        assert c.execute("SELECT name FROM sqlite_master WHERE name='job_curves'").fetchone()


def test_curve_takes_the_table_length_of_an_earlier_plan(client):
    """The page always sends from_job_id; the worker thread must find that job although it has no request (and no cookie) of its own."""
    inp = tiny_input({"S": 6, "M": 6})
    plan = submit(client, job_body("plan", input=inp, limits={"max_layers": None, "max_sets": 3, "max_length": 600}))
    assert wait_for(client, plan)["status"] == "done"
    s = wait_for(client, submit(client, job_body("table_curve", budget=15, input=inp, from_job_id=plan)), timeout=90)
    assert s["status"] == "done", s["error"]
    assert (
        s["curve"]["current_mm"] == 600
        and s["curve"]["current_source"] == "job"
        and s["curve"]["reference_job"]["job_id"] == plan
    )
