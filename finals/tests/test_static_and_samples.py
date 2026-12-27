"""Order list thumbnails and cache headers of the built web app."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from server.http_utils import WebFiles


def test_listing_has_small_outlines(client):
    r = client.get("/api/samples")
    assert len(r.content) < 20_000
    for s in r.json():
        assert 1 <= len(s["thumbs"]) <= 3 and all(3 <= len(t["vertices"]) <= 60 for t in s["thumbs"]), s["name"]


def test_cache_headers(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<p>x")
    (dist / "assets/a-123.js").write_text("1")
    app = FastAPI()
    app.mount("/", WebFiles(directory=dist, html=True))
    c = TestClient(app)
    assert (
        c.get("/").headers["cache-control"] == "no-cache"
        and "immutable" in c.get("/assets/a-123.js").headers["cache-control"]
    )


def test_body_limit_hands_over_to_the_real_receive():
    """After the replayed body the app must wait for the client's own messages, or a disconnect listener blocks the event loop."""
    import asyncio
    from server.http_utils import BodyLimitMiddleware

    incoming = iter([{"type": "http.request", "body": b"", "more_body": False}, {"type": "http.disconnect"}])
    seen = []

    async def receive():
        return next(incoming)

    async def app(scope, rcv, send):
        for _ in range(2):
            seen.append((await rcv())["type"])

    asyncio.run(BodyLimitMiddleware(app, 100)({"type": "http", "headers": []}, receive, None))
    assert seen == ["http.request", "http.disconnect"]
