"""Chance of rain at one point over the next half hour.

The latest radar frame is extrapolated along many slightly different motion
vectors (an ensemble). The probability is the weighted share of ensemble
members in which rain reaches the point, discounted for the chance that the
rain weakens before it arrives. It is a heuristic, not a calibrated forecast.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import cv2
import numpy as np

from .motion import Motion

RAIN_THRESHOLD = 0.2  # mm/h: weaker echoes are mostly noise or drizzle that never lands
NEIGHBOURHOOD_PX = 5  # ~3 km box: "rain at the point" means rain within ~1.5 km
PERSISTENCE_TAU_MIN = 90.0  # e-folding time for rain cells surviving
NEARBY_PX = 80  # ~50 km
P_MAX = 0.97
P_FLOOR_NEARBY = 0.03  # showers can form in place; never say 0
P_FLOOR = 0.01
_NODES = np.linspace(-2.0, 2.0, 9)  # ensemble grid, in sigmas, per velocity axis


@dataclass(frozen=True)
class PointForecast:
    probability: float  # rain at some point in the next 30 min
    p_0_15: float
    p_15_30: float
    raining_now: bool
    eta_minutes: int | None  # most likely minutes until rain starts (None if not expected)
    peak_rate: float  # mm/h, strongest rain expected on the most likely track
    current_rate: float = 0.0  # mm/h at the point right now

    def to_dict(self) -> dict:
        return asdict(self)


def dilate(rate: np.ndarray) -> np.ndarray:
    """Max-filter so a point 'sees' rain anywhere in its neighbourhood."""
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (NEIGHBOURHOOD_PX, NEIGHBOURHOOD_PX))
    return cv2.dilate(rate, kernel)


def _clamp(p: float, floor: float) -> float:
    return float(min(max(p, floor), P_MAX))


def point_forecast(
    dilated: np.ndarray, motion: Motion, x: float, y: float, age_minutes: float
) -> PointForecast:
    """Forecast for pixel (x, y).

    ``dilated`` is the newest frame after :func:`dilate`. ``age_minutes`` is
    how old that frame is, so "now" is ``age_minutes`` after it.
    """
    h, w = dilated.shape
    xi, yi = int(round(x)), int(round(y))
    v = motion.field[min(max(yi, 0), h - 1), min(max(xi, 0), w - 1)]

    dx, dy = np.meshgrid(_NODES, _NODES)
    weights = np.exp(-0.5 * (dx**2 + dy**2)).ravel()
    weights /= weights.sum()
    vx = v[0] + motion.sigma * dx.ravel()  # (members,)
    vy = v[1] + motion.sigma * dy.ravel()
    centre = len(weights) // 2

    leads = np.arange(0, 31)  # minutes from now
    t = age_minutes + leads  # minutes since the frame was observed
    qx = np.rint(x - np.outer(vx, t)).astype(np.intp)  # (members, leads)
    qy = np.rint(y - np.outer(vy, t)).astype(np.intp)
    inside = (qx >= 0) & (qx < w) & (qy >= 0) & (qy < h)
    rate = np.where(inside, dilated[qy.clip(0, h - 1), qx.clip(0, w - 1)], 0.0)
    wet = rate >= RAIN_THRESHOLD
    survive = np.exp(-leads / PERSISTENCE_TAU_MIN)
    score = wet * survive  # (members, leads)

    def window(lo: int, hi: int) -> float:
        return float(weights @ score[:, lo : hi + 1].max(axis=1))

    nearby = dilated[
        max(yi - NEARBY_PX, 0) : yi + NEARBY_PX + 1, max(xi - NEARBY_PX, 0) : xi + NEARBY_PX + 1
    ]
    floor = P_FLOOR_NEARBY if nearby.size and nearby.max() >= RAIN_THRESHOLD else P_FLOOR

    central_wet = wet[centre]
    eta = int(np.argmax(central_wet)) if central_wet.any() else None
    return PointForecast(
        probability=_clamp(window(0, 30), floor),
        p_0_15=_clamp(window(0, 15), floor),
        p_15_30=_clamp(window(15, 30), floor),
        raining_now=bool(central_wet[0]),
        eta_minutes=eta,
        peak_rate=float(rate[centre].max()),
        current_rate=float(rate[centre][0]),
    )
