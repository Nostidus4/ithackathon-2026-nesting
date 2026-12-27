"""X-Forwarded-For is believed only from a trusted proxy; otherwise a client could dodge every rate limit by inventing addresses."""

import pytest
from conftest import job_body, make_settings
from fastapi.testclient import TestClient
from server import proxy
from server.app import create_app


def test_untrusted_peer_cannot_choose_its_address():
    proxy.configure([])
    assert proxy.client_address("203.0.113.5", "1.2.3.4") == "203.0.113.5"
    assert proxy.client_address(None, "1.2.3.4") == "?"


def test_trusted_proxy_forwards_the_real_client():
    proxy.configure(["10.0.0.0/8", "192.168.1.1"])
    assert proxy.client_address("10.1.2.3", "198.51.100.7") == "198.51.100.7"
    assert (
        proxy.client_address("10.1.2.3", "6.6.6.6, 198.51.100.7") == "198.51.100.7"
    )  # a client-written first entry is ignored
    assert proxy.client_address("10.1.2.3", "198.51.100.7, 10.9.9.9") == "198.51.100.7"  # a proxy chain
    assert proxy.client_address("10.1.2.3", "") == "10.1.2.3"
    assert proxy.client_address("203.0.113.5", "198.51.100.7") == "203.0.113.5"  # peer not trusted
    proxy.configure([])


def test_fake_forwarded_addresses_do_not_bypass_the_per_address_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "60")
    with TestClient(
        create_app(make_settings(tmp_path, max_per_client=1, max_per_workspace=50))
    ) as a:  # default: no trusted proxy
        assert (
            a.post("/api/jobs", json=job_body("marker", budget=30), headers={"x-forwarded-for": "1.1.1.1"}).status_code
            == 200
        )
        b = TestClient(a.app)
        r = b.post("/api/jobs", json=job_body("marker", budget=30), headers={"x-forwarded-for": "2.2.2.2"})
        assert r.status_code == 429, "a made-up X-Forwarded-For must not give a new quota"
        for j in a.get("/api/jobs").json():
            a.post(f"/api/jobs/{j['job_id']}/stop")
