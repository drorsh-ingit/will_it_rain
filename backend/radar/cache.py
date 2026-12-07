"""Keeps the latest radar frames and the motion estimate in memory."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

import httpx
import numpy as np

from . import ims_client
from .decode import decode_image_bytes, render_png
from .geo import Grid
from .motion import Motion, estimate_motion
from .nowcast import advect
from .probability import dilate

log = logging.getLogger(__name__)

HISTORY_FRAMES = 6
HISTORY_MINUTES = 40  # ignore frames older than this relative to the newest
REFRESH_SECONDS = 60
MAX_AGE_MINUTES = 45  # beyond this the radar picture is too old to forecast from
_PNG_CACHE_SIZE = 64


class RadarUnavailable(Exception):
    pass


@dataclass(frozen=True)
class RadarState:
    source: str
    grid: Grid
    radar_time: datetime
    latest: np.ndarray  # rain rate, mm/h
    dilated: np.ndarray
    motion: Motion
    has_rain: bool

    @property
    def key(self) -> str:
        return self.radar_time.astimezone(timezone.utc).strftime("%Y%m%d%H%M")

    def age_minutes(self, now: datetime) -> float:
        return max((now - self.radar_time).total_seconds() / 60, 0.0)


def build_state(source: str, bounds, times: list[datetime], rates: list[np.ndarray]) -> RadarState:
    """Pure: turn decoded frames (oldest first) into a ready-to-query state."""
    latest = rates[-1]
    h, w = latest.shape
    usable = [(t, r) for t, r in zip(times, rates) if r.shape == latest.shape]
    minutes = [(t - times[-1]).total_seconds() / 60 for t, _ in usable]
    motion = estimate_motion([r for _, r in usable], minutes)
    return RadarState(
        source=source,
        grid=Grid(bounds, w, h),
        radar_time=times[-1],
        latest=latest,
        dilated=dilate(latest),
        motion=motion,
        has_rain=motion.has_echoes or bool((latest > 0).any()),
    )


class RadarStore:
    def __init__(
        self,
        client_factory: Callable[[], httpx.AsyncClient] = lambda: httpx.AsyncClient(timeout=20),
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        self._client_factory = client_factory
        self.now = now
        self._state: RadarState | None = None
        self._checked_at = 0.0
        self._lock = asyncio.Lock()
        self._decoded: dict[str, np.ndarray] = {}
        self._png: OrderedDict[tuple[str, int], bytes] = OrderedDict()

    async def get_state(self) -> RadarState:
        async with self._lock:
            if self._state is None or time.monotonic() - self._checked_at > REFRESH_SECONDS:
                try:
                    await self._refresh()
                except (httpx.HTTPError, ValueError) as exc:
                    log.warning("radar refresh failed: %s", type(exc).__name__)
                self._checked_at = time.monotonic()
            state = self._state
        if state is None:
            raise RadarUnavailable("Could not reach the radar service")
        if state.age_minutes(self.now()) > MAX_AGE_MINUTES:
            raise RadarUnavailable("The radar has not published a recent image")
        return state

    async def _refresh(self) -> None:
        async with self._client_factory() as client:
            listing = await ims_client.fetch_listing(client)
            if not listing.frames:
                raise ValueError("empty radar listing")
            newest = listing.frames[-1]
            if self._state and self._state.radar_time == newest.time and self._state.source == listing.source:
                return
            recent = [
                f for f in listing.frames[-HISTORY_FRAMES:]
                if (newest.time - f.time).total_seconds() <= HISTORY_MINUTES * 60
            ]
            missing = [f for f in recent if f.path not in self._decoded]
            images = await asyncio.gather(*(ims_client.fetch_image(client, f) for f in missing))
        for frame, data in zip(missing, images):
            self._decoded[frame.path] = await asyncio.to_thread(decode_image_bytes, data)
        self._decoded = {f.path: self._decoded[f.path] for f in recent}
        self._state = await asyncio.to_thread(
            build_state, listing.source, listing.bounds,
            [f.time for f in recent], [self._decoded[f.path] for f in recent],
        )
        self._png.clear()

    def frame_png(self, state: RadarState, minutes: int) -> bytes:
        """PNG of the radar picture expected ``minutes`` after the newest frame."""
        key = (state.key, minutes)
        if key in self._png:
            self._png.move_to_end(key)
            return self._png[key]
        png = render_png(advect(state.latest, state.motion.field, minutes))
        self._png[key] = png
        while len(self._png) > _PNG_CACHE_SIZE:
            self._png.popitem(last=False)
        return png
