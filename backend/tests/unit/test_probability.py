import numpy as np

from radar.motion import Motion, estimate_motion
from radar.probability import P_FLOOR, P_FLOOR_NEARBY, P_MAX, dilate, point_forecast
from tests.helpers import blob_frame, moving_blob


def _setup(start, velocity):
    frames, minutes = moving_blob(start, velocity)
    return dilate(frames[-1]), estimate_motion(frames, minutes)


def test_cell_heading_for_the_point_is_likely():
    # The newest frame has the cell at (130, 200), radius 18, moving +1.2 px/min
    # in x. Its edge reaches a point at x=160 in under 10 minutes.
    dil, motion = _setup((100, 200), (1.2, 0))
    f = point_forecast(dil, motion, 160, 200, age_minutes=0)
    assert f.probability > 0.8
    assert not f.raining_now
    assert f.eta_minutes is not None and 3 <= f.eta_minutes <= 15
    assert f.peak_rate > 1


def test_cell_moving_away_is_unlikely():
    dil, motion = _setup((100, 200), (1.2, 0))
    f = point_forecast(dil, motion, 60, 200, age_minutes=0)
    assert f.probability <= 0.1
    assert f.eta_minutes is None
    assert f.current_rate == 0


def test_cell_passing_far_to_the_side_is_unlikely():
    dil, motion = _setup((100, 200), (1.2, 0))
    assert point_forecast(dil, motion, 170, 300, age_minutes=0).probability <= 0.1


def test_raining_now():
    dil, motion = _setup((100, 200), (1.2, 0))
    f = point_forecast(dil, motion, 130, 200, age_minutes=0)
    assert f.raining_now and f.eta_minutes == 0
    assert f.current_rate >= 0.2
    assert f.probability == P_MAX


def test_frame_age_shifts_the_timeline():
    # With a 10-minute-old frame the cell is already 12 px further on.
    dil, motion = _setup((100, 200), (1.2, 0))
    fresh = point_forecast(dil, motion, 185, 200, age_minutes=0)
    aged = point_forecast(dil, motion, 185, 200, age_minutes=10)
    assert aged.eta_minutes < fresh.eta_minutes


def test_split_windows():
    dil, motion = _setup((100, 200), (1.2, 0))
    # ~40 px downstream of the cell edge: arrives in the second half
    f = point_forecast(dil, motion, 180, 200, age_minutes=0)
    assert f.p_15_30 > f.p_0_15
    assert f.probability >= max(f.p_0_15, f.p_15_30)


def test_dry_radar_gives_the_floor():
    dry = np.zeros((300, 300), dtype=np.float32)
    motion = Motion(np.zeros((300, 300, 2), dtype=np.float32), 0.08, False)
    assert point_forecast(dry, motion, 150, 150, 8).probability == P_FLOOR


def test_stationary_rain_nearby_gives_the_nearby_floor():
    frame = blob_frame(100, 100, size=300)
    motion = Motion(np.zeros((300, 300, 2), dtype=np.float32), 0.08, True)
    assert point_forecast(dilate(frame), motion, 150, 150, 0).probability == P_FLOOR_NEARBY


def test_point_at_image_edge_does_not_crash():
    dil, motion = _setup((100, 200), (1.2, 0))
    f = point_forecast(dil, motion, 0, 0, age_minutes=5)
    assert 0 < f.probability < 1
