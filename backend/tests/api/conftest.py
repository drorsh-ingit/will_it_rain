import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from geocode import GoogleGeocoder
from main import create_app
from radar.cache import RadarStore

FIXTURES = Path(__file__).parent.parent / "fixtures"
# Newest fixture frame is 09:50 Israel time = 07:50 UTC; pretend it is 8 minutes later.
NOW = datetime(2026, 12, 7, 7, 58, tzinfo=timezone.utc)


def ims_handler(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/he/radar_satellite":
        payload = json.loads((FIXTURES / "radar_satellite.json").read_text())
        return httpx.Response(200, json=payload)
    file = FIXTURES / request.url.path.rsplit("/", 1)[-1]
    if file.exists():
        return httpx.Response(200, content=file.read_bytes())
    return httpx.Response(404)


class Clock:
    def __init__(self) -> None:
        self.value = NOW

    def __call__(self) -> datetime:
        return self.value

    def advance(self, minutes: float) -> None:
        self.value += timedelta(minutes=minutes)


def make_store(handler=ims_handler, clock=None) -> RadarStore:
    return RadarStore(
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        now=clock or Clock(),
    )


def google_handler(request: httpx.Request) -> httpx.Response:
    assert request.headers["X-Goog-Api-Key"] == "test-key"
    assert "key" not in request.url.params
    path = request.url.path
    if path == "/v1/places:searchText":
        query = json.loads(request.content)["textQuery"]
        if query == "nowhere at all":
            return httpx.Response(200, json={})
        if query == "boom":
            return httpx.Response(403, json={"error": {"message": "secret details"}})
        return httpx.Response(200, json={"places": [{
            "formattedAddress": "Dizengoff St 50, Tel Aviv-Yafo",
            "location": {"latitude": 32.0775, "longitude": 34.7741},
        }]})
    if path == "/v1/places:autocomplete":
        return httpx.Response(200, json={"suggestions": [
            {"placePrediction": {"placeId": "ChIJ_abc-123", "text": {"text": "Dizengoff Street, Tel Aviv"}}},
            {"queryPrediction": {"text": {"text": "ignored"}}},
        ]})
    if path == "/v1/places/ChIJ_abc-123":
        return httpx.Response(200, json={
            "displayName": {"text": "Dizengoff Street"},
            "location": {"latitude": 32.08, "longitude": 34.774},
        })
    return httpx.Response(404)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def app(clock):
    app = create_app()
    app.state.store = make_store(clock=clock)
    app.state.geocoder = GoogleGeocoder(
        "test-key", httpx.AsyncClient(transport=httpx.MockTransport(google_handler))
    )
    return app


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c
