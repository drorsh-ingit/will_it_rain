import pytest

from radar.geo import IMS_RADAR_BOUNDS, Grid

GRID = Grid(IMS_RADAR_BOUNDS, 940, 940)


def test_corners_map_to_image_corners():
    b = IMS_RADAR_BOUNDS
    assert GRID.to_pixel(b.north, b.west) == pytest.approx((0, 0), abs=1e-6)
    assert GRID.to_pixel(b.south, b.east) == pytest.approx((940, 940), abs=1e-6)


def test_round_trip():
    lat, lon = GRID.to_latlon(*GRID.to_pixel(32.0853, 34.7818))
    assert (lat, lon) == pytest.approx((32.0853, 34.7818), abs=1e-9)


def test_image_centre_is_the_bet_dagan_radar():
    # The radar sits at Bet Dagan (~32.007N, 34.815E); a Mercator-linear
    # mapping puts it at the image centre, a latitude-linear one would not.
    lat, lon = GRID.to_latlon(470, 470)
    assert lat == pytest.approx(32.007, abs=0.03)
    assert lon == pytest.approx(34.815, abs=0.01)


def test_north_is_up():
    _, y_north = GRID.to_pixel(33.0, 35.0)
    _, y_south = GRID.to_pixel(31.0, 35.0)
    assert y_north < y_south


def test_pixel_size_and_contains():
    assert GRID.km_per_pixel == pytest.approx(0.61, abs=0.03)
    assert IMS_RADAR_BOUNDS.contains(32.08, 34.78)
    assert not IMS_RADAR_BOUNDS.contains(40.7, -74.0)
