"""Back-test the nowcast on a folder of saved IMS radar frames.

Usage (from backend/):  python -m scripts.backtest /path/to/frames

For every start time T with enough history and 30 minutes of later frames it:
  * extrapolates the frame at T and scores it against what the radar really
    showed at T+15 and T+30 (CSI), next to a "nothing moves" baseline;
  * computes the point probability on a grid and compares the forecast
    percentages with how often it actually rained (reliability table).
"""

from __future__ import annotations

import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

from radar.decode import decode_image_bytes
from radar.motion import estimate_motion
from radar.nowcast import advect
from radar.probability import RAIN_THRESHOLD, dilate, point_forecast

HISTORY = 6
STEP_PX = 12


def load(folder: Path) -> tuple[list[datetime], list[np.ndarray]]:
    items = []
    for p in sorted(folder.glob("IMSRadar4GIS_*_0.png")):
        m = re.search(r"_(\d{12})_", p.name)
        if m:
            items.append((datetime.strptime(m.group(1), "%Y%m%d%H%M"), decode_image_bytes(p.read_bytes())))
    return [t for t, _ in items], [f for _, f in items]


def csi(forecast: np.ndarray, observed: np.ndarray) -> float:
    f, o = forecast >= RAIN_THRESHOLD, observed >= RAIN_THRESHOLD
    hits = (f & o).sum()
    union = (f | o).sum()
    return float(hits / union) if union else float("nan")


def main(folder: str) -> None:
    times, frames = load(Path(folder))
    minutes = [(t - times[0]).total_seconds() / 60 for t in times]
    print(f"{len(frames)} frames, {times[0]:%H:%M} to {times[-1]:%H:%M}")
    rows, probs, outcomes = [], [], []
    for i in range(HISTORY - 1, len(frames)):
        future = [j for j in range(i + 1, len(frames)) if minutes[j] - minutes[i] <= 30]
        if not future or minutes[future[-1]] - minutes[i] < 30:
            continue
        motion = estimate_motion(frames[i - HISTORY + 1 : i + 1], minutes[i - HISTORY + 1 : i + 1])
        row = [f"{times[i]:%H:%M}"]
        for lead in (15, 30):
            j = next(k for k in future if minutes[k] - minutes[i] == lead)
            row += [csi(advect(frames[i], motion.field, lead), frames[j]), csi(frames[i], frames[j])]
        speed = np.linalg.norm(motion.field[frames[i] >= RAIN_THRESHOLD].mean(axis=0)) * 60 * 0.61
        rows.append(row + [speed])

        dil = dilate(frames[i])
        rained = np.max([dilate(frames[j]) for j in future], axis=0) >= RAIN_THRESHOLD
        h, w = dil.shape
        for y in range(150, h - 150, STEP_PX):
            for x in range(150, w - 150, STEP_PX):
                probs.append(point_forecast(dil, motion, x, y, 0).probability)
                outcomes.append(bool(rained[y, x]))

    print("\nstart  CSI+15 (base)   CSI+30 (base)   speed km/h")
    for r in rows:
        print(f"{r[0]}  {r[1]:.2f}  ({r[2]:.2f})    {r[3]:.2f}  ({r[4]:.2f})    {r[5]:.0f}")
    if rows:
        a = np.array([r[1:5] for r in rows])
        print(f"mean   {a[:,0].mean():.2f}  ({a[:,1].mean():.2f})    {a[:,2].mean():.2f}  ({a[:,3].mean():.2f})")

    p, o = np.array(probs), np.array(outcomes)
    print("\nforecast %   points   actually rained %")
    for lo, hi in [(0, 0.05), (0.05, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]:
        sel = (p >= lo) & (p < hi)
        if sel.any():
            print(f"{lo*100:3.0f}-{min(hi,1)*100:3.0f}     {sel.sum():6d}   {o[sel].mean()*100:5.1f}")
    print(f"Brier score: {np.mean((p - o) ** 2):.4f}  (always-climatology: {np.mean((o.mean() - o) ** 2):.4f})")


if __name__ == "__main__":
    main(sys.argv[1])
