from pathlib import Path

import numpy as np
import pytest

from radar.decode import COLOR_STOPS, decode_image_bytes, decode_rgba, render_png

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _img(*pixels):
    return np.array([list(pixels)], dtype=np.uint8)


def test_transparent_is_dry():
    assert decode_rgba(_img((0, 0, 0, 0)))[0, 0] == 0


def test_stops_decode_to_their_rates():
    rgba = _img(*[(*c, 255) for c, _ in COLOR_STOPS])
    assert decode_rgba(rgba)[0].tolist() == pytest.approx([r for _, r in COLOR_STOPS], rel=1e-5)


def test_ramp_is_monotonic_for_real_palette_colours():
    # colours seen in real frames, weakest to strongest
    colours = [(0, 90, 243), (0, 186, 188), (0, 141, 118), (0, 191, 40), (152, 255, 33), (255, 200, 0), (246, 42, 0)]
    rates = decode_rgba(_img(*[(*c, 255) for c in colours]))[0]
    assert np.all(np.diff(rates) > 0)


def test_faint_antialiased_pixels_are_ignored():
    assert decode_rgba(_img((0, 127, 127, 2)))[0, 0] == 0


def test_real_frame_decodes():
    data = sorted(FIXTURES.glob("IMSRadar4GIS_*.png"))[-1].read_bytes()
    rate = decode_image_bytes(data)
    assert rate.shape == (940, 940)
    wet = (rate > 0).mean()
    assert 0.001 < wet < 0.5
    assert rate.max() <= 200


def test_render_round_trips_through_decode():
    rate = np.zeros((4, 4), dtype=np.float32)
    rate[1, 1], rate[2, 2] = 1.0, 25.0
    back = decode_image_bytes(render_png(rate))
    assert back[0, 0] == 0
    assert back[1, 1] == pytest.approx(1.0, rel=0.15)
    assert back[2, 2] == pytest.approx(25.0, rel=0.15)
