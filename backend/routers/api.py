from __future__ import annotations

import asyncio
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from geocode import GeocodeError, GeocodeNotConfigured, GoogleGeocoder, PlaceNotFound
from radar.cache import RadarStore, RadarUnavailable
from radar.probability import point_forecast

router = APIRouter(prefix="/api")

MAP_LEAD_MINUTES = 15
_MAX_FRAME_MINUTES = 90


def get_store(request: Request) -> RadarStore:
    return request.app.state.store


def get_geocoder(request: Request) -> GoogleGeocoder:
    return request.app.state.geocoder


async def _state(store: RadarStore):
    try:
        return await store.get_state()
    except RadarUnavailable as exc:
        raise HTTPException(503, str(exc)) from None


def _intensity(rate: float) -> str:
    if rate < 0.2:
        return "none"
    if rate < 2.5:
        return "light"
    if rate < 10:
        return "moderate"
    return "heavy"


@router.get("/forecast")
async def forecast(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    store: RadarStore = Depends(get_store),
) -> dict:
    state = await _state(store)
    age = state.age_minutes(store.now())
    base = {
        "radar_time": state.radar_time.isoformat(),
        "radar_age_minutes": round(age),
        "source": state.source,
    }
    if not state.grid.bounds.contains(lat, lon):
        return {"status": "outside_coverage", **base}
    x, y = state.grid.to_pixel(lat, lon)
    result = await asyncio.to_thread(point_forecast, state.dilated, state.motion, x, y, age)
    return {"status": "ok", **result.to_dict(), "intensity": _intensity(result.peak_rate),
            "current_intensity": _intensity(result.current_rate), **base}


@router.get("/frames")
async def frames(store: RadarStore = Depends(get_store)) -> dict:
    state = await _state(store)
    now = store.now()
    age = round(state.age_minutes(now))
    return {
        "bounds": state.grid.bounds.as_leaflet(),
        "radar_time": state.radar_time.isoformat(),
        "radar_age_minutes": age,
        "source": state.source,
        "has_rain": state.has_rain,
        "frames": [
            {
                "lead": lead,
                "time": (state.radar_time + timedelta(minutes=age + lead)).isoformat(),
                "url": f"/api/frames/{state.key}/{age + lead}.png",
            }
            for lead in range(MAP_LEAD_MINUTES + 1)
        ],
    }


@router.get("/frames/{key}/{minutes}.png")
async def frame_png(key: str, minutes: int, store: RadarStore = Depends(get_store)) -> Response:
    state = await _state(store)
    if key != state.key or not 0 <= minutes <= _MAX_FRAME_MINUTES:
        raise HTTPException(404, "Frame not available")
    png = await asyncio.to_thread(store.frame_png, state, minutes)
    return Response(png, media_type="image/png", headers={"Cache-Control": "public, max-age=600"})


async def _geocode(call):
    try:
        return await call
    except GeocodeNotConfigured:
        raise HTTPException(503, "Place lookup is not configured (missing Google Maps API key)") from None
    except PlaceNotFound:
        raise HTTPException(404, "Could not find that place") from None
    except GeocodeError:
        raise HTTPException(502, "Place lookup failed") from None


@router.get("/geocode")
async def geocode(
    q: str | None = Query(None, min_length=2, max_length=200),
    place_id: str | None = Query(None, max_length=300),
    geocoder: GoogleGeocoder = Depends(get_geocoder),
) -> dict:
    if place_id:
        place = await _geocode(geocoder.details(place_id))
    elif q:
        place = await _geocode(geocoder.search(q.strip()))
    else:
        raise HTTPException(422, "Provide q or place_id")
    return place.to_dict()


@router.get("/autocomplete")
async def autocomplete(
    q: str = Query(min_length=2, max_length=200),
    geocoder: GoogleGeocoder = Depends(get_geocoder),
) -> list[dict]:
    return await _geocode(geocoder.autocomplete(q.strip()))
