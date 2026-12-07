import numpy as np
import pytest

from radar.motion import MIN_SIGMA_PX_PER_MIN, estimate_motion
from radar.nowcast import advect
from tests.helpers import blob_frame, moving_blob


def test_recovers_known_velocity():
    frames, minutes = moving_blob((150, 200), (1.2, -0.6))
    motion = estimate_motion(frames, minutes)
    assert motion.has_echoes
    x, y = 150 + 1.2 * 25, 200 - 0.6 * 25
    assert motion.field[int(y), int(x)] == pytest.approx([1.2, -0.6], abs=0.2)


def test_field_is_defined_far_from_echoes():
    frames, minutes = moving_blob((150, 200), (1.2, -0.6))
    motion = estimate_motion(frames, minutes)
    assert motion.field[380, 380] == pytest.approx([1.2, -0.6], abs=0.3)


def test_no_echoes_gives_zero_motion():
    empty = [np.zeros((200, 200), dtype=np.float32)] * 3
    motion = estimate_motion(empty, [0, 5, 10])
    assert not motion.has_echoes
    assert not motion.field.any()
    assert motion.sigma == MIN_SIGMA_PX_PER_MIN


def test_single_frame_gives_zero_motion():
    assert not estimate_motion([blob_frame(100, 100)], [0]).has_echoes


def test_advect_moves_the_cell():
    frame = blob_frame(100, 100)
    field = np.zeros((*frame.shape, 2), dtype=np.float32)
    field[..., 0], field[..., 1] = 2.0, 1.0
    moved = advect(frame, field, 10)
    cy, cx = np.unravel_index(moved.argmax(), moved.shape)
    assert (cx, cy) == (120, 110)
    assert moved.max() == pytest.approx(frame.max(), rel=0.01)


def test_advect_zero_minutes_is_identity():
    frame = blob_frame(100, 100)
    assert np.array_equal(advect(frame, np.ones((*frame.shape, 2), dtype=np.float32), 0), frame)
