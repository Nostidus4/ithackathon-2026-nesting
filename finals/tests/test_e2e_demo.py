"""The DEMO.md flow through the API with the REAL engine: plan (table 8000 mm, 80 layers, free rotation), export, independent check, re-nest around locked pieces.
Opt-in because it needs the built engine and takes ~40 s of CPU:
    CUTPLAN_E2E=1 python experiments/with_lock.py ../.venv/bin/python -m pytest tests/test_e2e_demo.py -s      (from finals/; ENGINE_BIN as usual)
"""

import json, os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from conftest import make_settings, wait_for
from server import core
from server.app import create_app

pytestmark = pytest.mark.skipif(
    os.environ.get("CUTPLAN_E2E") != "1", reason="set CUTPLAN_E2E=1 to run against the real engine"
)
SAMPLE = os.environ.get("CUTPLAN_E2E_SAMPLE", "228")
BUDGET = int(os.environ.get("CUTPLAN_E2E_SECONDS", "30"))
LIMITS = {"max_layers": 80, "max_sets": None, "max_length": 8000}


@pytest.fixture
def real(monkeypatch, tmp_path):
    engine = os.environ.get("ENGINE_BIN") or str(Path(__file__).resolve().parents[1] / "engine/target/release/marker")
    assert os.path.exists(engine), "build the engine first"
    monkeypatch.setattr(core, "ENGINE", engine)
    with TestClient(create_app(make_settings(tmp_path, cores=os.cpu_count() or 4, min_budget_s=5))) as c:
        yield c


def test_demo_flow(real):
    c = real
    inp = c.get(f"/api/samples/{SAMPLE}").json()
    jid = c.post(
        "/api/jobs",
        json={"kind": "plan", "input": inp, "name": SAMPLE, "mode": "free", "limits": LIMITS, "time_budget_s": BUDGET},
    ).json()["job_id"]
    s = wait_for(c, jid, timeout=BUDGET + 60)
    assert s["status"] == "done", s["error"]
    assert len(s["plans"]) >= 1 and s["plans"][0]["recommended"]
    print(
        f"\nplan: {len(s['plans'])} plans, best efficiency {s['plans'][0]['metrics']['efficiency']:.2f}% fabric {s['plans'][0]['metrics']['total_fabric_m']:.2f} m in {s['elapsed_s']} s"
    )
    for p in s["plans"]:
        assert p["validation"]["ok"]
        assert all(m["length_mm"] <= 8000 + 1e-6 and max(m["spreads"]) <= 80 for m in p["markers"])
    exported = c.get(f"/api/jobs/{jid}/export").json()
    check = c.post("/api/validate", json={"input": inp, "result": exported, "mode": "free", "limits": LIMITS}).json()
    assert check["ok"], check["errors"]
    assert json.loads(json.dumps(exported)) == exported and set(exported) == {"markers", "placements"}
    # re-nest the longest marker with every second piece locked
    marker = max(s["plans"][0]["markers"], key=lambda m: m["length_mm"])
    pl = marker["placements"]
    locked = list(range(0, len(pl), 2))
    rid = c.post(
        "/api/jobs",
        json={
            "kind": "renest",
            "input": inp,
            "name": SAMPLE,
            "mode": "free",
            "limits": LIMITS,
            "time_budget_s": 8,
            "placements": pl,
            "locked": locked,
        },
    ).json()["job_id"]
    r = wait_for(c, rid, timeout=60)
    assert r["status"] == "done", r["error"]
    out = r["plans"][0]["markers"][0]["placements"]
    assert r["plans"][0]["validation"]["ok"]
    for i in locked:
        assert any(
            q["vertices"] == pl[i]["vertices"] and (q["set_id"], q["piece_id"]) == (pl[i]["set_id"], pl[i]["piece_id"])
            for q in out
        ), f"locked piece {i} moved"
    print(
        f"renest: length {marker['length_mm']:.1f} -> {r['plans'][0]['markers'][0]['length_mm']:.1f} mm, {len(locked)} locked pieces unmoved"
    )
