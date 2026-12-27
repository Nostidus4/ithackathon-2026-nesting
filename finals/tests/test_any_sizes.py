"""Any size names (letters, numbers, other text), 1 to 12 sizes, any spelling in `order` and in `pieces`: the plan, the validator, the API round trip, the
database, the assistant. Small real plans (real engine, 2 processes, a few seconds each) for the shapes customers' files have."""

import functools, itertools, json, math, os, sqlite3
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from conftest import job_body, make_settings, submit, wait_for
from db_helpers import add_finished
from server import assistant, core, planner as PL
from server.app import create_app
from server.db import Database, jobs_repo, migrate, orders_repo, plans_repo, workspaces_repo
from server.plans import mix_text
from server.sizes import size_key, sort_sizes
from server.validate import validate

ROOT = Path(__file__).resolve().parents[1]
REAL = os.environ.get("ENGINE_BIN") or str(ROOT / "engine/target/release/marker")
real_engine = pytest.mark.skipif(not os.access(REAL, os.X_OK), reason="needs the Rust engine (ENGINE_BIN)")
KEEP = ("BK", "FL", "FR", "FAC", "FLYD", "PKT", "WBL", "YK", "DEM")  # nine of the pieces of size S of data/44720.json


def scaled(v, f):
    return [[round(x * f, 3), round(y * f, 3)] for x, y in v]


def make_input(order: dict, spell: dict | None = None, W=1500):
    """`order`: name -> quantity. The pieces of 44720 (size S), a little larger for every next size. `spell`: name -> how the pieces write that size (any JSON value)."""
    base = [p for p in json.load(open(ROOT / "data/44720.json"))["pieces"] if p["size"] == "S" and p["id"] in KEEP]
    pieces = [
        {
            "id": p["id"],
            "size": (spell or {}).get(n, n),
            "quantity": p["quantity"],
            "vertices": scaled(p["vertices"], 0.94 + 0.02 * i),
        }
        for i, n in enumerate(order)
        for p in base
    ]
    return {"W": W, "order": order, "pieces": pieces}


def tiny(order: dict, spell: dict | None = None, W=1500):
    """Two rectangle pieces per size, small enough for the fake engine's single-row layout."""
    pieces = [
        {
            "id": pid,
            "size": (spell or {}).get(n, n),
            "quantity": q,
            "vertices": [[0, 0], [100 + 10 * i, 0], [100 + 10 * i, h], [0, h]],
        }
        for i, n in enumerate(order)
        for pid, q, h in (("R1", 1, 200), ("R2", 2, 100))
    ]
    return {"W": W, "order": order, "pieces": pieces}


@pytest.fixture
def real(monkeypatch, tmp_path):
    monkeypatch.setattr(core, "ENGINE", REAL)
    monkeypatch.setattr("server.kinds.plan.Planner", functools.partial(PL.Planner, procs=2))  # two engine processes
    with TestClient(create_app(make_settings(tmp_path, cores=2, min_budget_s=5))) as c:
        yield c


CASES = {
    "numbers 41-46, JSON numbers in the pieces": (
        {f"{n}": 3 for n in range(41, 47)},
        {f"{n}": n for n in range(41, 47)},
    ),
    "three letter sizes": ({"S": 4, "M": 5, "L": 3}, {}),
    "eight sizes": ({str(n): 2 for n in range(36, 52, 2)}, {}),
    "XS to 3XL, mixed spelling": (
        {"XS": 2, "S": 3, "M": 4, "L": 3, "XL": 2, "2XL": 2, "3XL": 2},
        {"XS": "xs", "S": "Size S", "M": "m", "XL": "x-large", "2XL": "XXL", "3XL": "3 xl"},
    ),
    "one size, Free size": ({"Free size": 9}, {"Free size": "free size"}),
}


@real_engine
@pytest.mark.parametrize("case", list(CASES))
def test_real_plan_for_any_sizes(real, case):
    order, spell = CASES[case]
    inp = make_input(order, spell)
    r = real.post(
        "/api/jobs", json={"kind": "plan", "input": inp, "name": case, "mode": "free", "limits": {}, "time_budget_s": 8}
    )
    assert r.status_code == 200, r.text
    s = wait_for(real, r.json()["job_id"], timeout=90)
    assert s["status"] == "done", s["error"]
    names = sort_sizes(order)
    assert s["plans"]
    for p in s["plans"]:
        assert p["validation"]["ok"], p["validation"]["errors"][:3]
        produced = {n: sum(m["layers"] * m["counts"][n] for m in p["markers"]) for n in names}
        assert produced == order, (produced, order)  # the demand is met exactly
        assert all(
            list(m["counts"]) == names for m in p["markers"]
        )  # every size of the order, small to large, in the names of `order`
        assert {q["size"] for m in p["markers"] for q in m["placements"]} <= set(names)
        assert list(p["metrics"]["consumption_by_size"]) == names
    exported = real.get(f"/api/jobs/{r.json()['job_id']}/export").json()
    assert {q["size"] for q in exported["placements"]} <= set(names)
    check = real.post(
        "/api/validate", json={"input": inp, "result": exported, "mode": "free"}
    ).json()  # the original spelling of the file, not the unified one
    assert check["ok"], check["errors"][:3]


def test_twelve_sizes_do_not_blow_up_the_candidates():
    order = {f"{n}": 6 for n in range(30, 42)}
    p = PL.Planner(core.Order.parse(make_input(order), "t"), "free", {}, budget=5, procs=2)
    assert len(p.S) == 12 and 12 <= len(p.cand) < 1000 and all(sum(n) <= p.kf for n in p.cand)


# ---------------------------------------------------------------- compositions
@pytest.mark.parametrize("sizes", [1, 2, 3, 4])
def test_compositions_keep_the_old_order(sizes):
    for caps in ([100] * sizes, [3, 1, 2, 5][:sizes], [1] * sizes, [2.0, 7.0, 1.0, 4.0][:sizes]):
        for k in range(1, 7):
            old = [
                n
                for n in itertools.product(range(k + 1), repeat=sizes)
                if sum(n) == k and all(v <= q for v, q in zip(n, caps))
            ]
            assert list(PL.compositions(k, caps)) == old, (sizes, caps, k)


def test_compositions_of_many_sizes_are_only_the_wanted_ones():
    got = list(PL.compositions(3, [10] * 12))
    assert len(got) == math.comb(3 + 11, 11) and all(sum(n) == 3 for n in got) and len(set(got)) == len(got)
    assert got[0] == (0,) * 11 + (3,) and got[-1] == (3,) + (0,) * 11


# ---------------------------------------------------------------- readable mixes
def test_mix_text():
    assert mix_text((2, 0, 1, 1), ("S", "M", "L", "XL")) == "2S + 1L + 1XL"
    assert mix_text((2, 1), ("41", "42")) == "2x41 + 1x42"
    assert (
        mix_text((1, 3, 0), ("XS", "2XL", "3XL")) == "1XS + 3x2XL"
        and mix_text((3,), ("Free size",)) == "3xFree size"
        and mix_text((1, 1), ("38-40", "m")) == "1x38-40 + 1xm"
    )


# ---------------------------------------------------------------- the validator
def _result(inp, size, scale_set=1):
    """One set per size laid side by side on one marker (valid by construction when each piece sits in its own column)."""
    pls, x = [], 0.0
    for sz in inp["order"]:
        for p in [p for p in inp["pieces"] if size_key(p["size"]) == size_key(sz)]:
            xs = [v[0] for v in p["vertices"]]
            ys = [v[1] for v in p["vertices"]]
            for _ in range(p["quantity"]):
                pls.append(
                    {
                        "marker_id": 1,
                        "set_id": list(inp["order"]).index(sz) + 1,
                        "size": size(sz),
                        "piece_id": p["id"],
                        "vertices": [[a - min(xs) + x, b - min(ys)] for a, b in p["vertices"]],
                    }
                )
                x += max(xs) - min(xs) + 1
    return {"markers": [{"marker_id": 1, "spreads": [1]}], "placements": pls}


def test_validator_reads_every_spelling_and_still_rejects_a_wrong_size():
    inp = make_input({"41": 1, "42": 1})
    inp["W"] = 5000
    for mapper in (lambda s: s, lambda s: int(s), lambda s: f"Size {s}", lambda s: f"{s}.0"):
        res = _result(inp, mapper)
        v = validate(inp, res, "free", None)
        assert v["ok"], (mapper(41), v["errors"][:2])
    unified = make_input({"M": 1, "XXL": 1})
    unified["W"] = 5000
    res = _result(unified, lambda s: {"M": "m", "XXL": "2XL"}[s])
    assert validate(unified, res, "free", None)["ok"]
    wrong = _result(inp, lambda s: s)
    wrong["placements"][0]["size"] = "M"
    assert not validate(inp, wrong, "free", None)["ok"] and "unknown_size" in {
        e["code"] for e in validate(inp, wrong, "free", None)["errors"]
    }
    sw = _result(inp, lambda s: s)
    sw["placements"][0]["size"] = "43"
    assert not validate(inp, sw, "free", None)["ok"]  # a number is not matched with another one
    dup = make_input({"M": 1})
    dup["order"] = {"M": 1, "m": 1}
    assert not validate(dup, _result(make_input({"M": 1}), lambda s: s), "free", None)["ok"]
    for spelled in (
        "41",
        "Size 41",
        41,
    ):  # piece_rot sizes are read the same way: the angle of BK of size 41 is checked
        v = validate(inp, _result(inp, lambda s: s), "free", None, [{"size": spelled, "id": "BK", "angle": 180}])
        assert not v["ok"] and any(e["code"] == "wrong_rotation" or "rot" in e["code"] for e in v["errors"]), v[
            "errors"
        ][:2]


# ---------------------------------------------------------------- request models
def test_request_sizes_are_mapped_to_the_names_of_the_order(client):
    inp = tiny({"41": 1, "42": 1}, {"41": 41, "42": " 42.0 "})
    body = job_body(
        "marker", input=inp, counts={"Size 41": 1, "42": 1}, piece_rot=[{"size": "41.0", "id": "R1", "angle": 180}]
    )
    body["limits"] = {}
    s = wait_for(client, submit(client, body))
    assert s["status"] == "done", s["error"]
    m = s["plans"][0]["markers"][0]
    assert m["counts"] == {"41": 1, "42": 1} and {q["size"] for q in m["placements"]} == {"41", "42"}
    bad = client.post("/api/jobs", json=job_body("marker", input=inp, counts={"43": 1}))
    assert bad.status_code == 400 and "«43»" in bad.json()["detail"] and "41, 42" in bad.json()["detail"]
    bad = client.post(
        "/api/jobs",
        json=job_body("marker", input=inp, counts={"41": 1}, piece_rot=[{"size": "L", "id": "BK", "angle": 0}]),
    )
    assert bad.status_code == 400 and "«L»" in bad.json()["detail"]
    too_many = {
        "order": {str(n): 1 for n in range(30, 43)},
        "W": 1500,
        "pieces": tiny({str(n): 1 for n in range(30, 43)})["pieces"],
    }
    r = client.post("/api/jobs", json=job_body("marker", input=too_many))
    assert r.status_code == 400 and "Tối đa 12 cỡ" in r.json()["detail"]


def test_numeric_sizes_round_trip_through_store_history_and_versions(start_app):
    c = start_app()
    inp = tiny({"41": 2, "42": 1, "43": 0}, {"41": 41, "42": 42, "43": 43})
    jid = submit(c, job_body("marker", input=inp, counts={"41": 1, "42": 1}, limits={}))
    s = wait_for(c, jid)
    assert s["status"] == "done", s["error"]
    plan = s["plans"][0]
    assert plan["markers"][0]["counts"] == {"41": 1, "42": 1, "43": 0}
    d = start_app(cookies_from=c)  # a restart: everything now comes from the database
    stored = d.get(f"/api/jobs/{jid}").json()
    assert stored["plans"][0]["markers"][0]["counts"] == {"41": 1, "42": 1, "43": 0}
    hist = d.get("/api/jobs").json()
    assert [h["job_id"] for h in hist] == [jid]
    order = d.get("/api/orders").json()[0]
    assert order["order"] == {"41": 2, "42": 1} and list(
        d.get(f"/api/orders/{order['order_id']}/input").json()["order"]
    ) == ["41", "42", "43"]
    placements = [
        {**q, "size": int(q["size"]) if i % 2 else f"Size {q['size']}"}
        for i, q in enumerate(stored["plans"][0]["markers"][0]["placements"])
    ]  # the page spells it differently, also as numbers
    v = d.post(
        f"/api/jobs/{jid}/plans/{plan['id']}/versions", json={"markers": [{"marker_id": 1, "placements": placements}]}
    )
    assert v.status_code == 201, v.text
    assert v.json()["valid"] and {q["size"] for q in v.json()["markers"][0]["placements"]} == {"41", "42"}
    token = d.post(f"/api/jobs/{jid}/plans/V1/share").json()["token"]
    shared = d.get(f"/api/shared/{token}").json()
    assert list(shared["order"]["order"]) == ["41", "42"] and shared["plan"]["markers"][0]["counts"] == {
        "41": 1,
        "42": 1,
        "43": 0,
    }
    bad = d.post(
        f"/api/jobs/{jid}/plans/{plan['id']}/versions",
        json={"markers": [{"marker_id": 1, "placements": [{**placements[0], "size": "50"}]}]},
    )
    assert bad.status_code == 400 and "«50»" in bad.json()["detail"]
    exported = d.get(f"/api/jobs/{jid}/export").json()
    assert {q["size"] for q in exported["placements"]} == {"41", "42"}
    assert d.post(
        "/api/validate", json={"input": {**inp, "order": {"41": 1, "42": 1}}, "result": exported, "mode": "free"}
    ).json()["ok"]


def test_sizes_sort_small_to_large_in_stored_orders(start_app):
    c = start_app()
    inp = tiny({"XL": 1, "S": 1, "M": 1, "2XL": 1})
    wait_for(c, submit(c, job_body("marker", input=inp, counts={"S": 1}, limits={})))
    assert list(c.get("/api/orders").json()[0]["order"]) == ["S", "M", "XL", "2XL"]


# ---------------------------------------------------------------- migration 0004
def test_migration_0004_keeps_every_row_and_lifts_the_size_check(tmp_path, monkeypatch):
    path = tmp_path / "jobs.db"
    all_steps = migrate.steps
    monkeypatch.setattr(migrate, "steps", lambda: [s for s in all_steps() if s[0] <= 3])
    db = Database(path)
    assert migrate.current_version(db._writer) == 3
    with db.write() as c:
        ws = workspaces_repo.create(c)[0]
    add_finished(db, ws, 3)
    with pytest.raises(sqlite3.IntegrityError), db.write() as c:
        c.execute("INSERT INTO order_quantities VALUES (1, '41', 5)")  # the old CHECK is there
    tables = ("jobs", "plans", "markers", "marker_sets", "spreads", "orders", "order_quantities")
    with db.read() as c:
        before = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        rows = (
            c.execute("SELECT * FROM order_quantities ORDER BY 1, 2").fetchall(),
            c.execute("SELECT * FROM marker_sets ORDER BY 1, 2").fetchall(),
        )
    db.close()
    monkeypatch.setattr(migrate, "steps", all_steps)
    db = Database(path)
    try:
        assert (
            migrate.current_version(db._writer) == 4 and db.check() == [] and list(tmp_path.glob("jobs.db.before-v3-*"))
        )
        with db.read() as c:
            assert {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables} == before
            assert (
                c.execute("SELECT * FROM order_quantities ORDER BY 1, 2").fetchall(),
                c.execute("SELECT * FROM marker_sets ORDER BY 1, 2").fetchall(),
            ) == rows
        with db.write() as c:
            order = c.execute("SELECT id FROM orders").fetchone()[0]
            marker = c.execute("SELECT id FROM markers").fetchone()[0]
            c.execute("INSERT INTO order_quantities VALUES (?, '41', 5)", (order,))
            c.execute("INSERT INTO order_quantities VALUES (?, 'Free size', 5)", (order,))
            c.execute("INSERT INTO marker_sets VALUES (?, '41.5', 2)", (marker,))
            with pytest.raises(sqlite3.IntegrityError):
                c.execute("INSERT INTO order_quantities VALUES (?, '', 5)", (order,))
            with pytest.raises(sqlite3.IntegrityError):
                c.execute("INSERT INTO order_quantities VALUES (999, '41', 5)")  # the foreign key is kept
            c.execute("DELETE FROM orders WHERE id=?", (order,))  # ON DELETE CASCADE still works
        with db.read() as c:
            assert c.execute("SELECT COUNT(*) FROM order_quantities WHERE order_id=?", (order,)).fetchone()[0] == 0
        assert db.check() == []
    finally:
        db.close()


# ---------------------------------------------------------------- the assistant
NUM_CTX = {"order": {"41": 1, "42": 1, "43": 1, "44": 1}, "limits": {}}


def parsed(text, ctx=NUM_CTX):
    return assistant.parse_settings_basic(text, ctx)


def test_assistant_reads_numeric_sizes_only_where_it_is_clear():
    assert parsed("đơn hàng 41 200 cái, 42 300")["order"] == {"41": 200, "42": 300}
    assert parsed("size 41: 200")["order"] == {"41": 200} and parsed("cỡ 42=150, cỡ 44 x 80")["order"] == {
        "42": 150,
        "44": 80,
    }
    assert parsed("41=200, 42 x 300")["order"] == {"41": 200, "42": 300}
    assert parsed("3 bộ cỡ 41 và 2 bộ size 42")["sets_per_size"] in ({"41": 3}, {"41": 3, "42": 2})
    for text in (
        "bàn cắt 42 mét",
        "chạy 41 phút",
        "42 lớp",
        "tối đa 43 bộ",
        "bàn cắt 8000 mm, 41 lớp, 5 phút",
        "số lớp 42",
        "dài 44 m",
    ):
        p = parsed(text)
        assert p["order"] == {} and p["sets_per_size"] == {}, text
    p = parsed("bàn cắt 8 mét, 42 lớp, chạy 3 phút")
    assert p["values"] == {"max_length": 8000.0, "max_layers": 42, "time_budget": 3.0}
    assert parsed("S 100, M 200, XL 50 đơn hàng", {})["order"] == {"S": 100, "M": 200, "XL": 50} and parsed(
        "S 100, M 200, XL 50 đơn hàng", None
    )["order"] == {"S": 100, "M": 200, "XL": 50}
    assert parsed("đơn hàng XXL 50, 3XL 7, xs 4", {"order": {"XS": 1, "S": 1, "2XL": 1, "3XL": 1}})["order"] == {
        "XS": 4,
        "2XL": 50,
        "3XL": 7,
    }
    assert parsed("đơn hàng free size 40", {"order": {"Free size": 5}})["order"] == {"Free size": 40}


def test_assistant_finalize_and_schema_use_the_sizes_of_the_order():
    out = assistant.finalize(parsed("size 41: 200, size 42: 300"), {**NUM_CTX, "order": {"41": 10, "42": 20, "43": 30}})
    ch = {c["key"]: c for c in out["changes"]}
    assert (
        ch["order"]["value"] == {"41": 200, "42": 300, "43": 30}
        and ch["order"]["new_text"] == "41 200 · 42 300 · 43 30"
    )
    schema = assistant.settings_schema(["41", "42"])
    assert schema["properties"]["order"]["items"]["properties"]["size"]["enum"] == ["41", "42"]
    assert assistant.SETTINGS_SCHEMA["properties"]["order"]["items"]["properties"]["size"]["enum"] == [
        "S",
        "M",
        "L",
        "XL",
    ]
    P = assistant.proposal_from_ai(
        {
            "intent": "apply",
            "order": [{"size": "Size 41", "quantity": 7}, {"size": "99", "quantity": 1}],
            "sets_per_size": [{"size": "42", "sets": 2}],
        },
        ["41", "42"],
    )
    assert P["order"] == {"41": 7} and P["sets_per_size"] == {"42": 2}
    s = assistant.build_summary({"plans": [], "status": "done"}, {"input": {"order": {"41": 3}}})
    assert s is None
