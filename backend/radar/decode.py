"""Convert IMS radar image colours to rain rate (mm/h) and back.

IMS radar PNGs use a continuous colour ramp: blue (weakest) -> cyan -> teal ->
green -> yellow -> orange -> red -> purple (strongest). IMS does not publish
the exact colour->rate table, so the rates on the stops below are approximate,
based on the legend shown on the IMS radar page. What matters for the forecast
is the ordering and the rain / no-rain threshold, not the exact mm/h.
"""

from __future__ import annotations

import io

import numpy as np
from PIL import Image

# (R, G, B) -> approximate rain rate in mm/h, ordered weakest to strongest.
COLOR_STOPS: list[tuple[tuple[int, int, int], float]] = [
    ((0, 64, 253), 0.1),
    ((0, 160, 215), 0.3),
    ((0, 198, 198), 0.7),
    ((0, 131, 96), 2.0),
    ((0, 231, 11), 6.0),
    ((43, 255, 36), 8.0),
    ((255, 254, 29), 13.0),
    ((255, 143, 0), 30.0),
    ((240, 15, 2), 80.0),
    ((202, 4, 42), 150.0),
    ((150, 0, 150), 200.0),
]
MIN_RATE = COLOR_STOPS[0][1]
MAX_RATE = COLOR_STOPS[-1][1]
_ALPHA_MIN = 128  # composite images are anti-aliased; ignore faint pixels


def _color_to_rate(colors: np.ndarray) -> np.ndarray:
    """Map Nx3 RGB colours to rain rates via the nearest point on the ramp."""
    c = colors.astype(np.float64)
    best_d = np.full(len(c), np.inf)
    best_rate = np.zeros(len(c))
    for (c0, r0), (c1, r1) in zip(COLOR_STOPS, COLOR_STOPS[1:]):
        a = np.array(c0, dtype=np.float64)
        ab = np.array(c1, dtype=np.float64) - a
        t = np.clip(((c - a) @ ab) / (ab @ ab), 0.0, 1.0)
        d = np.linalg.norm(c - (a + t[:, None] * ab), axis=1)
        # interpolate in log space: the scale is roughly logarithmic
        rate = np.exp(np.log(r0) + t * (np.log(r1) - np.log(r0)))
        better = d < best_d
        best_d[better] = d[better]
        best_rate[better] = rate[better]
    return best_rate


def decode_rgba(rgba: np.ndarray) -> np.ndarray:
    """HxWx4 uint8 image -> HxW float32 rain rate in mm/h (0 = no echo)."""
    h, w, _ = rgba.shape
    flat = rgba.reshape(-1, 4)
    packed = flat.view(np.uint32).ravel()
    uniq, inverse = np.unique(packed, return_inverse=True)
    uniq_rgba = uniq.view(np.uint8).reshape(-1, 4)
    rates = _color_to_rate(uniq_rgba[:, :3])
    rates[uniq_rgba[:, 3] < _ALPHA_MIN] = 0.0
    return rates[inverse].reshape(h, w).astype(np.float32)


def decode_image_bytes(data: bytes) -> np.ndarray:
    with Image.open(io.BytesIO(data)) as im:
        rgba = np.ascontiguousarray(np.array(im.convert("RGBA")))
    return decode_rgba(rgba)


def _build_render_lut(levels: int = 256) -> tuple[np.ndarray, float, float]:
    lo, hi = np.log(MIN_RATE), np.log(MAX_RATE)
    stop_pos = np.array([np.log(r) for _, r in COLOR_STOPS])
    stop_rgb = np.array([c for c, _ in COLOR_STOPS], dtype=np.float64)
    pos = np.linspace(lo, hi, levels)
    lut = np.stack([np.interp(pos, stop_pos, stop_rgb[:, ch]) for ch in range(3)], axis=1)
    return lut.round().astype(np.uint8), lo, hi


_RENDER_LUT, _LOG_LO, _LOG_HI = _build_render_lut()


def render_png(rate: np.ndarray, threshold: float = MIN_RATE) -> bytes:
    """Rain-rate grid -> transparent RGBA PNG using the IMS-like colour ramp."""
    wet = rate >= threshold
    logr = np.log(np.clip(rate, MIN_RATE, MAX_RATE))
    idx = ((logr - _LOG_LO) / (_LOG_HI - _LOG_LO) * (len(_RENDER_LUT) - 1)).astype(np.intp)
    rgba = np.zeros((*rate.shape, 4), dtype=np.uint8)
    rgba[..., :3] = _RENDER_LUT[idx]
    rgba[..., 3] = np.where(wet, 255, 0)
    rgba[~wet, :3] = 0
    buf = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(buf, format="PNG", optimize=False)
    return buf.getvalue()
