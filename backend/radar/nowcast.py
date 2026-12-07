"""Extrapolate a radar frame forward in time along the motion field."""

from __future__ import annotations

import cv2
import numpy as np


def advect(rate: np.ndarray, field: np.ndarray, minutes: float) -> np.ndarray:
    """Return the rain-rate grid expected ``minutes`` after ``rate`` was observed.

    Semi-Lagrangian: the value arriving at each pixel is looked up where it
    came from. Always computed in one step from the observed frame, so the
    picture does not blur as lead time grows.
    """
    if minutes == 0:
        return rate.copy()
    h, w = rate.shape
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    map_x = xs - field[..., 0] * minutes
    map_y = ys - field[..., 1] * minutes
    return cv2.remap(
        rate, map_x, map_y, interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT, borderValue=0,
    )
