"""Client for the Israel Meteorological Service radar feed."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from .geo import COMPOSITE_BOUNDS, IMS_RADAR_BOUNDS, Bounds

BASE_URL = "https://ims.gov.il"
LISTING_PATH = "/he/radar_satellite"
_IMAGE_PREFIX = "/sites/default/files/ims_data/map_images/"
_ISRAEL = ZoneInfo("Asia/Jerusalem")
_STATUS_RE = re.compile(r"_(\d)\.png$")
HEADERS = {"User-Agent": "will-it-rain/0.1"}

# Trailing digit of an IMSRadar file name.
STATUS_OK, STATUS_NO_ECHOES, STATUS_MAINTENANCE, STATUS_FAULT = 0, 1, 2, 3


@dataclass(frozen=True)
class FrameRef:
    time: datetime  # timezone-aware
    path: str
    status: int


@dataclass(frozen=True)
class Listing:
    source: str  # "ims" (5-minute radar) or "composite" (10-minute fallback)
    bounds: Bounds
    frames: list[FrameRef]  # oldest first


def _parse_frames(items: list[dict]) -> list[FrameRef]:
    frames = []
    for item in items or []:
        path = item.get("file_name", "")
        if not path.startswith(_IMAGE_PREFIX) or ".." in path:
            continue
        try:
            # forecast_time is Israel local time
            when = datetime.strptime(item["forecast_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=_ISRAEL)
        except (KeyError, ValueError):
            continue
        m = _STATUS_RE.search(path)
        frames.append(FrameRef(when, path, int(m.group(1)) if m else STATUS_OK))
    return sorted(frames, key=lambda f: f.time)


def parse_listing(payload: dict) -> Listing:
    """Pick the radar series to use; fall back to the composite if the radar is down."""
    types = (payload.get("data") or {}).get("types") or {}
    ims = _parse_frames(types.get("IMSRadar"))
    composite = _parse_frames(types.get("radar"))
    if ims and ims[-1].status in (STATUS_OK, STATUS_NO_ECHOES):
        usable = [f for f in ims if f.status in (STATUS_OK, STATUS_NO_ECHOES)]
        return Listing("ims", IMS_RADAR_BOUNDS, usable)
    return Listing("composite", COMPOSITE_BOUNDS, composite)


async def fetch_listing(client: httpx.AsyncClient) -> Listing:
    resp = await client.get(BASE_URL + LISTING_PATH, headers=HEADERS)
    resp.raise_for_status()
    return parse_listing(resp.json())


async def fetch_image(client: httpx.AsyncClient, frame: FrameRef) -> bytes:
    resp = await client.get(BASE_URL + frame.path, headers=HEADERS)
    resp.raise_for_status()
    return resp.content
