import numpy as np


def blob_frame(cx: float, cy: float, size: int = 400, radius: float = 18, peak: float = 20.0) -> np.ndarray:
    """A textured rain cell centred at (cx, cy) on an otherwise dry grid."""
    ys, xs = np.mgrid[0:size, 0:size].astype(np.float32)
    d2 = (xs - cx) ** 2 + (ys - cy) ** 2
    rate = peak * np.exp(-d2 / (2 * (radius / 2) ** 2))
    rate[d2 > radius**2] = 0
    return rate.astype(np.float32)


def moving_blob(start: tuple[float, float], velocity: tuple[float, float], n: int = 6, step_min: float = 5):
    """Frames (oldest first) of a cell moving at ``velocity`` px/min, plus minute marks."""
    minutes = [i * step_min for i in range(n)]
    frames = [blob_frame(start[0] + velocity[0] * m, start[1] + velocity[1] * m) for m in minutes]
    return frames, minutes
