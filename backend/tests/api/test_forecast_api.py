import httpx
from fastapi.testclient import TestClient

from radar.decode import decode_image_bytes
from tests.api.conftest import ims_handler, make_store


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_forecast_for_a_point_in_israel(client):
    body = client.get("/api/forecast", params={"lat": 32.0853, "lon": 34.7818}).json()
    assert body["status"] == "ok"
    assert 0 < body["probability"] < 1
    assert 0 < body["p_0_15"] <= body["probability"]
    assert 0 < body["p_15_30"] <= body["probability"]
    assert body["radar_age_minutes"] == 8
    assert body["radar_time"].startswith("2026-12-07T09:50:00")
    assert body["source"] == "ims"
    assert body["intensity"] in {"none", "light", "moderate", "heavy"}
    assert body["current_intensity"] in {"none", "light", "moderate", "heavy"}


def test_forecast_is_high_where_it_is_already_raining(client, app):
    import asyncio
    import numpy as np

    state = asyncio.run(app.state.store.get_state())
    # a pixel in heavy rain, traced forward to where that rain is "now"
    y, x = np.unravel_index(state.latest.argmax(), state.latest.shape)
    vx, vy = state.motion.field[y, x] * 8
    lat, lon = state.grid.to_latlon(x + vx, y + vy)
    body = client.get("/api/forecast", params={"lat": lat, "lon": lon}).json()
    assert body["raining_now"] is True
    assert body["probability"] > 0.9
    assert body["current_intensity"] in {"light", "moderate", "heavy"}


def test_outside_coverage(client):
    body = client.get("/api/forecast", params={"lat": 40.71, "lon": -74.0}).json()
    assert body["status"] == "outside_coverage"
    assert "probability" not in body


def test_invalid_coordinates(client):
    assert client.get("/api/forecast", params={"lat": 123, "lon": 34}).status_code == 422
    assert client.get("/api/forecast").status_code == 422


def test_frames_listing_and_images(client):
    body = client.get("/api/frames").json()
    assert [f["lead"] for f in body["frames"]] == list(range(16))
    assert body["bounds"][0][0] < body["bounds"][1][0]
    assert body["frames"][0]["time"].startswith("2026-12-07T09:58")
    assert body["frames"][15]["time"].startswith("2026-12-07T10:13")
    first = client.get(body["frames"][0]["url"])
    last = client.get(body["frames"][15]["url"])
    assert first.status_code == 200 and first.headers["content-type"] == "image/png"
    a, b = decode_image_bytes(first.content), decode_image_bytes(last.content)
    assert a.shape == (940, 940) and (a > 0).any()
    assert (a > 0).sum() != 0 and not (a == b).all()  # the picture moves


def test_frame_urls_are_validated(client):
    key = client.get("/api/frames").json()["frames"][0]["url"].split("/")[3]
    assert client.get(f"/api/frames/{key}/999.png").status_code == 404
    assert client.get("/api/frames/190001010000/8.png").status_code == 404
    assert client.get(f"/api/frames/{key}/abc.png").status_code == 422


def test_radar_down_returns_503(app):
    app.state.store = make_store(handler=lambda request: httpx.Response(500))
    with TestClient(app) as c:
        assert c.get("/api/forecast", params={"lat": 32, "lon": 34.8}).status_code == 503
        assert c.get("/api/frames").status_code == 503


def test_stale_radar_returns_503(client, clock):
    assert client.get("/api/frames").status_code == 200
    clock.advance(120)
    assert client.get("/api/forecast", params={"lat": 32, "lon": 34.8}).status_code == 503


def test_listing_is_fetched_once_within_the_refresh_window(app, clock):
    calls = []

    def counting(request):
        calls.append(request.url.path)
        return ims_handler(request)

    app.state.store = make_store(handler=counting, clock=clock)
    with TestClient(app) as c:
        for _ in range(3):
            c.get("/api/forecast", params={"lat": 32, "lon": 34.8})
    assert calls.count("/he/radar_satellite") == 1
    assert len(calls) == 1 + 6  # listing + the six newest frames
