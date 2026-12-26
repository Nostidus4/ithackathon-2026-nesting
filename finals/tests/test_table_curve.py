"""kind=table_curve with the fake engine: plumbing, monotone curve, recommendation rules."""
from conftest import job_body, submit, tiny_input, wait_for
from server.kinds.table_curve import recommend


def _pt(L, eff, fab, src="measured"):
    return {"length_mm": L, "efficiency": eff, "fabric_m": fab, "valid": True, "source": src}


def test_curve_job_points_monotone_and_valid(client):
    body = job_body("table_curve", budget=20, input=tiny_input({"S": 6, "M": 6}), limits={"max_layers": None, "max_sets": 3, "max_length": 600})
    s = wait_for(client, submit(client, body), timeout=90)
    assert s["status"] == "done", s["error"]; c = s["curve"]
    pts = [p for p in c["points"] if p["efficiency"] is not None]
    assert c["done"] and len(c["points"]) >= 3 and pts and all(p["valid"] for p in pts)
    effs = [p["efficiency"] for p in pts]; assert effs == sorted(effs)
    assert all(p["longest_marker_mm"] <= p["length_mm"] + .01 for p in pts) and c["recommendation"]["text"]


def test_user_lengths_below_one_set_are_not_given_a_value(client):
    body = job_body("table_curve", budget=15, input=tiny_input({"S": 4}), lengths=[5, 400, 800], limits={"max_layers": None, "max_sets": 2, "max_length": None})
    s = wait_for(client, submit(client, body), timeout=90); c = s["curve"]
    low = next(p for p in c["points"] if p["length_mm"] == 5); assert low["efficiency"] is None and low["status"] == "infeasible"


def test_recommend_rules():
    pts = [_pt(1500, 73.4, 1074), _pt(2500, 84.3, 990), _pt(5000, 85.2, 980), _pt(6000, 85.1, 981)]
    assert "Không đáng đổi" in recommend(pts, 5000)["text"]
    r = recommend(pts, 1500); assert r["worth_changing"] and r["recommended_mm"] == 5000 and "5.000 mm" in r["text"] and r["delta_fabric_m"] == 94
    assert "Không đáng đổi" in recommend([_pt(2500, 84.3, 990), _pt(5000, 84.5, 989)], 5000)["text"]
    assert "chưa" in recommend([], 5000)["text"].lower()


def test_recommend_near_best_has_no_zero_gap_text():
    t = recommend([_pt(3000, 84.2, 712), _pt(5000, 84.51, 709.5), _pt(7500, 84.56, 709.2)], 5000)["text"]
    assert "0,0 điểm" not in t and "gần bằng" in t
