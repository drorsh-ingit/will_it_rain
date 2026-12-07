"""Place lookup through Google's Places API (New).

The API key is sent in a header (never in a URL) and stays on the server.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

import httpx

from radar.geo import IMS_RADAR_BOUNDS

_BASE = "https://places.googleapis.com/v1"
_PLACE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{5,300}$")
_HEBREW_RE = re.compile(r"[֐-׿]")
_BIAS = {
    "rectangle": {
        "low": {"latitude": IMS_RADAR_BOUNDS.south, "longitude": IMS_RADAR_BOUNDS.west},
        "high": {"latitude": IMS_RADAR_BOUNDS.north, "longitude": IMS_RADAR_BOUNDS.east},
    }
}


class GeocodeNotConfigured(Exception):
    pass


class GeocodeError(Exception):
    pass


class PlaceNotFound(Exception):
    pass


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float

    def to_dict(self) -> dict:
        return asdict(self)


def _language(text: str) -> str:
    return "he" if _HEBREW_RE.search(text) else "en"


def _to_place(raw: dict) -> Place:
    loc = raw.get("location") or {}
    if "latitude" not in loc or "longitude" not in loc:
        raise PlaceNotFound()
    name = raw.get("formattedAddress") or (raw.get("displayName") or {}).get("text") or ""
    return Place(name, float(loc["latitude"]), float(loc["longitude"]))


class GoogleGeocoder:
    def __init__(self, api_key: str, client: httpx.AsyncClient | None = None) -> None:
        self._api_key = api_key
        self._client = client

    async def _request(self, method: str, path: str, field_mask: str | None, json: dict | None = None) -> dict:
        if not self._api_key:
            raise GeocodeNotConfigured()
        headers = {"X-Goog-Api-Key": self._api_key}
        if field_mask:
            headers["X-Goog-FieldMask"] = field_mask
        client = self._client or httpx.AsyncClient(timeout=10)
        try:
            resp = await client.request(method, _BASE + path, headers=headers, json=json)
        except httpx.HTTPError as exc:
            raise GeocodeError(f"place lookup failed: {type(exc).__name__}") from None
        finally:
            if self._client is None:
                await client.aclose()
        if resp.status_code == 404:
            raise PlaceNotFound()
        if resp.status_code >= 400:
            # Do not surface Google's response body or our headers.
            raise GeocodeError(f"place lookup failed with HTTP {resp.status_code}")
        return resp.json()

    async def search(self, query: str) -> Place:
        """Resolve free text (address, landmark, business...) to a location."""
        data = await self._request(
            "POST", "/places:searchText",
            "places.displayName,places.formattedAddress,places.location",
            {"textQuery": query, "languageCode": _language(query), "regionCode": "IL",
             "locationBias": _BIAS, "pageSize": 1},
        )
        places = data.get("places") or []
        if not places:
            raise PlaceNotFound()
        return _to_place(places[0])

    async def details(self, place_id: str) -> Place:
        if not _PLACE_ID_RE.match(place_id):
            raise PlaceNotFound()
        data = await self._request("GET", f"/places/{place_id}", "displayName,formattedAddress,location")
        return _to_place(data)

    async def autocomplete(self, text: str) -> list[dict]:
        data = await self._request(
            "POST", "/places:autocomplete", None,
            {"input": text, "languageCode": _language(text), "regionCode": "IL", "locationBias": _BIAS},
        )
        out = []
        for s in data.get("suggestions") or []:
            p = s.get("placePrediction") or {}
            if p.get("placeId") and (p.get("text") or {}).get("text"):
                out.append({"place_id": p["placeId"], "description": p["text"]["text"]})
        return out[:5]


_PHOTON = "https://photon.komoot.io/api/"
_ISRAEL_BBOX = "34.2,29.4,35.9,33.5"  # minLon,minLat,maxLon,maxLat


def _photon_places(data: dict) -> list[dict]:
    out = []
    for f in data.get("features") or []:
        props = f.get("properties") or {}
        coords = (f.get("geometry") or {}).get("coordinates") or []
        if len(coords) < 2:
            continue
        street = " ".join(p for p in (props.get("street") or props.get("name"), props.get("housenumber")) if p)
        parts = [street, props.get("district"), props.get("city") or props.get("county")]
        desc = ", ".join(dict.fromkeys(p for p in parts if p))
        if desc:
            out.append({"description": desc, "lat": float(coords[1]), "lon": float(coords[0])})
    return out


class OsmGeocoder:
    """Free fallback (OpenStreetMap data via Photon) used when no Google key is set."""

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self._client = client

    async def _query(self, text: str, limit: int) -> list[dict]:
        client = self._client or httpx.AsyncClient(timeout=10)
        try:
            resp = await client.get(
                _PHOTON,
                params={"q": text, "limit": limit, "bbox": _ISRAEL_BBOX},
                headers={"User-Agent": "will-it-rain/0.1"},
            )
        except httpx.HTTPError as exc:
            raise GeocodeError(f"place lookup failed: {type(exc).__name__}") from None
        finally:
            if self._client is None:
                await client.aclose()
        if resp.status_code >= 400:
            raise GeocodeError(f"place lookup failed with HTTP {resp.status_code}")
        return _photon_places(resp.json())

    async def search(self, query: str) -> Place:
        places = await self._query(query, 1)
        if not places:
            raise PlaceNotFound()
        p = places[0]
        return Place(p["description"], p["lat"], p["lon"])

    async def details(self, place_id: str) -> Place:
        raise PlaceNotFound()

    async def autocomplete(self, text: str) -> list[dict]:
        return [
            {"place_id": f"osm:{p['lat']:.6f},{p['lon']:.6f}", **p}
            for p in await self._query(text, 5)
        ]
