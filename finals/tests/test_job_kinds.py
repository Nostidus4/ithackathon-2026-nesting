"""The three job kinds through the API, with the fake engine (layouts are valid but not optimised: this tests the plumbing, not the efficiency)."""

import copy
from conftest import job_body, submit, tiny_input, wait_for


def produced(plan):
    out = {}
    for m in plan["markers"]:
        for s, n in m["counts"].items():
            out[s] = out.get(s, 0) + n * m["layers"]
    return {s: n for s, n in out.items() if n}


def test_plan_gives_valid_plans_with_exact_quantities_and_limits(client):
    inp = tiny_input({"S": 20, "M": 12})
    jid = submit(
        client, job_body("plan", budget=5, input=inp, limits={"max_layers": 8, "max_sets": 4, "max_length": None})
    )
    s = wait_for(client, jid, timeout=60)
    assert s["status"] == "done" and s["kind"] == "plan" and s["plans"], s["error"]
    best = s["plans"][0]
    assert best["recommended"] is True and best["id"] == "P1" and best["validation"]["ok"]
    for p in s["plans"]:
        assert p["validation"]["ok"] and produced(p) == {"S": 20, "M": 12}
        assert all(max(m["spreads"]) <= 8 and sum(m["counts"].values()) <= 4 for m in p["markers"]) and all(
            sum(m["spreads"]) == m["layers"] for m in p["markers"]
        )
        assert (
            p["suggested_source"]["max_layers"] == "user"
            and p["suggested_source"]["max_length"] == "auto"
            and p["suggested"]["max_layers"] == 8
        )
        assert {
            "n_markers",
            "n_spreads",
            "total_fabric_m",
            "efficiency",
            "consumption_avg_m",
            "consumption_by_size",
            "waste_m",
            "time_min",
        } <= set(p["metrics"])
    fabrics = [p["metrics"]["total_fabric_m"] for p in s["plans"]]
    assert fabrics == sorted(fabrics)
    assert s["trace"] and s["log"] and all(isinstance(m["msg"], str) for m in s["log"])


def test_plan_respects_cutting_table_length_or_says_infeasible(client):
    jid = submit(
        client,
        job_body(
            "plan",
            budget=5,
            input=tiny_input({"S": 10}),
            limits={"max_layers": None, "max_sets": None, "max_length": 50},
        ),
    )
    s = wait_for(client, jid, timeout=60)
    assert s["status"] == "infeasible" and "bàn cắt" in s["error"]


def test_marker_with_given_counts(client):
    jid = submit(client, job_body("marker", budget=2, counts={"S": 1, "M": 1}))
    s = wait_for(client, jid)
    m = s["plans"][0]["markers"][0]
    assert (
        s["status"] == "done"
        and len(s["plans"]) == 1
        and m["counts"] == {"S": 1, "M": 1}
        and m["layers"] == 1
        and s["mixes"] is None
    )
    assert s["plans"][0]["id"] == "M1" and s["preview"]["counts"] == {"S": 1, "M": 1} and s["preview"]["placements"]


def test_marker_proposes_counts_when_none_given(client):
    jid = submit(client, job_body("marker", budget=6, counts=None, input=tiny_input({"S": 20, "M": 20})))
    s = wait_for(client, jid, timeout=60)
    assert s["status"] == "done", s["error"]
    assert (
        s["mixes"]
        and sum(1 for x in s["mixes"] if x["chosen"]) == 1
        and s["mixes"] == sorted(s["mixes"], key=lambda x: -x["efficiency"])
    )
    chosen = next(x for x in s["mixes"] if x["chosen"])
    assert s["plans"][0]["markers"][0]["counts"]["S"] == chosen["counts"].get("S", 0)


def _first_marker(client):
    jid = submit(client, job_body("marker", budget=2, counts={"S": 1, "M": 1}))
    s = wait_for(client, jid)
    return s["plans"][0]["markers"][0]


def test_renest_keeps_locked_pieces_exactly_where_they_are(client):
    marker = _first_marker(client)
    placements = marker["placements"]
    locked = [0, 3, 5]
    jid = submit(
        client,
        job_body(
            "renest", budget=2, counts=None, input=tiny_input({"S": 1, "M": 1}), placements=placements, locked=locked
        ),
    )
    s = wait_for(client, jid)
    assert s["status"] == "done", s["error"]
    out = s["plans"][0]["markers"][0]["placements"]
    assert s["plans"][0]["id"] == "R1" and s["plans"][0]["validation"]["ok"] and len(out) == len(placements)
    key = lambda q: (q["set_id"], q["size"], q["piece_id"])
    before = {}
    for i in locked:
        before.setdefault(key(placements[i]), []).append(placements[i]["vertices"])
    for k, verts in before.items():
        after = [q["vertices"] for q in out if key(q) == k]
        assert all(v in after for v in verts), f"locked piece moved: {k}"


def test_renest_puts_back_deleted_pieces(client):
    placements = _first_marker(client)["placements"]
    kept = placements[:-2]
    jid = submit(
        client,
        job_body("renest", budget=2, counts=None, input=tiny_input({"S": 1, "M": 1}), placements=kept, locked=[0, 1]),
    )
    s = wait_for(client, jid)
    assert (
        s["status"] == "done"
        and len(s["plans"][0]["markers"][0]["placements"]) == len(placements)
        and s["plans"][0]["validation"]["ok"]
    )
    assert any("đã bị xóa" in m["msg"] for m in s["log"])


def test_renest_with_overlapping_locked_pieces_is_infeasible(client):
    placements = copy.deepcopy(_first_marker(client)["placements"])
    placements[1]["vertices"] = placements[0]["vertices"]
    jid = submit(
        client,
        job_body(
            "renest", budget=2, counts=None, input=tiny_input({"S": 1, "M": 1}), placements=placements, locked=[0, 1]
        ),
    )
    s = wait_for(client, jid)
    assert s["status"] == "infeasible" and "chồng" in s["error"]


def test_marker_with_all_counts_zero_is_rejected(client):
    from conftest import job_body

    for counts in ({"S": 0, "M": 0}, {}):
        r = client.post("/api/jobs", json=job_body(counts=counts))
        assert r.status_code == 400 and "bằng 0" in r.json()["detail"], counts
    assert client.post("/api/jobs", json=job_body(counts={"S": 1, "M": 0})).status_code == 200
