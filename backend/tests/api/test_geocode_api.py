from fastapi.testclient import TestClient

from geocode import GoogleGeocoder


def test_search_free_text(client):
    body = client.get("/api/geocode", params={"q": "דיזנגוף 50 תל אביב"}).json()
    assert body == {"name": "Dizengoff St 50, Tel Aviv-Yafo", "lat": 32.0775, "lon": 34.7741}


def test_lookup_by_place_id(client):
    body = client.get("/api/geocode", params={"place_id": "ChIJ_abc-123"}).json()
    assert body == {"name": "Dizengoff Street", "lat": 32.08, "lon": 34.774}


def test_autocomplete(client):
    assert client.get("/api/autocomplete", params={"q": "dizen"}).json() == [
        {"place_id": "ChIJ_abc-123", "description": "Dizengoff Street, Tel Aviv"}
    ]


def test_not_found(client):
    assert client.get("/api/geocode", params={"q": "nowhere at all"}).status_code == 404
    assert client.get("/api/geocode", params={"place_id": "../../etc"}).status_code == 404


def test_upstream_error_is_not_leaked(client):
    resp = client.get("/api/geocode", params={"q": "boom"})
    assert resp.status_code == 502
    assert "secret" not in resp.text and "test-key" not in resp.text


def test_validation(client):
    assert client.get("/api/geocode").status_code == 422
    assert client.get("/api/geocode", params={"q": "a"}).status_code == 422


def test_missing_key_gives_clear_503(app):
    app.state.geocoder = GoogleGeocoder("")
    with TestClient(app) as c:
        resp = c.get("/api/geocode", params={"q": "tel aviv"})
        assert resp.status_code == 503 and "not configured" in resp.json()["detail"]
        assert c.get("/api/autocomplete", params={"q": "tel"}).status_code == 503


def test_osm_fallback(app):
    import httpx

    from geocode import OsmGeocoder

    def handler(request):
        assert request.url.params["bbox"]
        return httpx.Response(200, json={"features": [{
            "properties": {"name": "הסתת", "district": "רמת בית הכרם", "city": "ירושלים"},
            "geometry": {"coordinates": [35.19, 31.775]},
        }, {"properties": {}, "geometry": {"coordinates": []}}]})

    app.state.geocoder = OsmGeocoder(httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    with TestClient(app) as c:
        s = c.get("/api/autocomplete", params={"q": "הסתת"}).json()
        assert s == [{"place_id": "osm:31.775000,35.190000", "description": "הסתת, רמת בית הכרם, ירושלים",
                      "lat": 31.775, "lon": 35.19}]
        assert c.get("/api/geocode", params={"q": "הסתת ירושלים"}).json()["lat"] == 31.775
