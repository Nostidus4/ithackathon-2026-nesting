"""Shared fixtures for the API tests. Everything runs against the fake engine unless a test asks for the real one."""

import dataclasses, os, sys, time
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from server import core  # noqa: E402
from server.app import create_app  # noqa: E402
from server.settings import SETTINGS  # noqa: E402

FAKE_ENGINE = str(HERE / "fake_engine.py")


def rectangle(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def tiny_input(order=None, W=1500):
    """Two rectangle pieces per size; small enough that the fake engine's single-row layout fits the cloth height."""
    order = order or {"S": 20, "M": 20}
    sizes = {"S": 100, "M": 110, "L": 120, "XL": 130}
    pieces = [
        {"id": pid, "size": s, "quantity": q, "vertices": rectangle(sizes[s], h)}
        for s in order
        for pid, q, h in (("R1", 1, 200), ("R2", 2, 100))
    ]
    return {"W": W, "order": order, "pieces": pieces}


def job_body(kind="marker", budget=2, **extra):
    body = {
        "kind": kind,
        "input": tiny_input(),
        "name": "test",
        "mode": "free",
        "limits": {"max_layers": None, "max_sets": None, "max_length": None},
        "time_budget_s": budget,
    }
    if kind == "marker":
        body["counts"] = {"S": 1, "M": 1}
    body.update(extra)
    return body


@pytest.fixture(autouse=True)
def fake_engine(monkeypatch):
    monkeypatch.setattr(core, "ENGINE", FAKE_ENGINE)
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.3")


def make_settings(tmp_path, **overrides):
    base = dict(
        data_dir=tmp_path / "var",
        min_budget_s=1,
        max_per_client=50,
        max_queued=20,
        cores=2,
        max_per_workspace=50,
        submits_per_min=1000,
    )
    return dataclasses.replace(SETTINGS, **{**base, **overrides})


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(make_settings(tmp_path))) as c:
        yield c


@pytest.fixture
def start_app(tmp_path):
    """start_app(**settings) -> TestClient inside its lifespan; all are shut down at the end. Same data dir across calls = a restart."""
    opened = []

    def start(cookies_from=None, **overrides):
        c = TestClient(create_app(make_settings(tmp_path, **overrides)))
        c.__enter__()
        opened.append(c)
        if cookies_from is not None:
            c.cookies.update(cookies_from.cookies)  # the same browser after a restart
        return c

    yield start
    for c in reversed(opened):
        try:
            c.__exit__(None, None, None)
        except Exception:
            pass


def wait_for(client, job_id, until=lambda s: s["status"] not in ("queued", "running"), timeout=30):
    end = time.time() + timeout
    s = None
    while time.time() < end:
        s = client.get(f"/api/jobs/{job_id}").json()
        if until(s):
            return s
        time.sleep(0.1)
    raise AssertionError(f"timeout waiting for job {job_id}; last state: {s and s['status']} {s and s['phase']}")


def submit(client, body=None, **kw):
    r = client.post("/api/jobs", json=body or job_body(**kw))
    assert r.status_code == 200, r.text
    return r.json()["job_id"]
