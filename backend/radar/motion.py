"""Estimate how the rain is moving from a short sequence of radar frames."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from .decode import MAX_RATE, MIN_RATE

_SCALE = 2  # optical flow runs at half resolution: faster and less noisy
_SMOOTH_SIGMA = 30.0  # px at half resolution (~37 km): storms nearby move together
_PRIOR_WEIGHT = 0.02  # pull towards the domain-wide motion where there are no echoes
MIN_SIGMA_PX_PER_MIN = 0.08  # ~3 km/h floor on motion uncertainty
REL_SIGMA = 0.2  # motion uncertainty is at least 20% of the speed


@dataclass(frozen=True)
class Motion:
    """Motion field in full-resolution pixels per minute.

    ``field[y, x] = (vx, vy)``: rain at (x, y) moves to (x + vx*t, y + vy*t)
    after t minutes. ``sigma`` is the 1-sigma uncertainty of that velocity.
    """

    field: np.ndarray
    sigma: float
    has_echoes: bool


def _flow_image(rate: np.ndarray) -> np.ndarray:
    """Log-scaled, blurred 8-bit image at reduced resolution for optical flow."""
    logr = np.log(np.clip(rate, MIN_RATE, MAX_RATE) / MIN_RATE) / np.log(MAX_RATE / MIN_RATE)
    img = np.where(rate >= MIN_RATE, 40 + 215 * logr, 0).astype(np.float32)
    h, w = rate.shape
    small = cv2.resize(img, (w // _SCALE, h // _SCALE), interpolation=cv2.INTER_AREA)
    return cv2.GaussianBlur(small, (0, 0), 1.5).clip(0, 255).astype(np.uint8)


def _pair_flow(prev: np.ndarray, nxt: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Raw flow (half-res px per frame) and a weight mask of where it is trustworthy."""
    flow = cv2.calcOpticalFlowFarneback(
        prev, nxt, None, pyr_scale=0.5, levels=4, winsize=25, iterations=4,
        poly_n=7, poly_sigma=1.5, flags=0,
    )
    weight = ((prev > 0) & (nxt > 0)).astype(np.float32)
    return flow, weight


def _weighted_mean(flow: np.ndarray, weight: np.ndarray) -> np.ndarray:
    total = float(weight.sum())
    if total <= 0:
        return np.zeros(2, dtype=np.float32)
    return (flow * weight[..., None]).sum(axis=(0, 1)) / total


def estimate_motion(frames: list[np.ndarray], minutes: list[float]) -> Motion:
    """Estimate motion from frames (oldest first) taken at the given minute marks."""
    if len(frames) != len(minutes):
        raise ValueError("frames and minutes must have the same length")
    h, w = frames[-1].shape
    zero = Motion(np.zeros((h, w, 2), dtype=np.float32), MIN_SIGMA_PX_PER_MIN, False)
    if len(frames) < 2:
        return zero

    images = [_flow_image(f) for f in frames]
    num = np.zeros((*images[0].shape, 2), dtype=np.float32)
    den = np.zeros(images[0].shape, dtype=np.float32)
    pair_means: list[np.ndarray] = []
    pair_weights: list[float] = []
    n_pairs = len(frames) - 1
    for i in range(n_pairs):
        dt = minutes[i + 1] - minutes[i]
        if dt <= 0:
            continue
        flow, weight = _pair_flow(images[i], images[i + 1])
        if weight.sum() < 20:
            continue
        flow = flow * (_SCALE / dt)  # -> full-res px per minute
        recency = 0.6 ** (n_pairs - 1 - i)  # newer pairs count more
        num += flow * weight[..., None] * recency
        den += weight * recency
        pair_means.append(_weighted_mean(flow, weight))
        pair_weights.append(recency)

    if not pair_means:
        return zero

    global_mean = np.average(np.array(pair_means), axis=0, weights=pair_weights)
    # Normalised convolution: a smooth field that follows local echoes and
    # relaxes to the domain-wide motion where there is nothing to track.
    num_s = cv2.GaussianBlur(num, (0, 0), _SMOOTH_SIGMA)
    den_s = cv2.GaussianBlur(den, (0, 0), _SMOOTH_SIGMA)
    field_small = (num_s + _PRIOR_WEIGHT * global_mean) / (den_s[..., None] + _PRIOR_WEIGHT)
    field = cv2.resize(field_small, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)

    speed = float(np.linalg.norm(global_mean))
    spread = 0.0
    if len(pair_means) > 1:
        spread = float(np.sqrt(np.mean(np.sum((np.array(pair_means) - global_mean) ** 2, axis=1))))
    sigma = max(spread, REL_SIGMA * speed, MIN_SIGMA_PX_PER_MIN)
    return Motion(field, sigma, True)
