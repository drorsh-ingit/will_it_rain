import json
from pathlib import Path

from radar.geo import COMPOSITE_BOUNDS, IMS_RADAR_BOUNDS
from radar.ims_client import parse_listing

FIXTURES = Path(__file__).parent.parent / "fixtures"
PREFIX = "/sites/default/files/ims_data/map_images/"


def _item(time, name):
    return {"forecast_time": time, "file_name": PREFIX + name}


def test_parses_real_listing():
    listing = parse_listing(json.loads((FIXTURES / "radar_satellite.json").read_text()))
    assert listing.source == "ims" and listing.bounds == IMS_RADAR_BOUNDS
    assert len(listing.frames) == 22
    newest = listing.frames[-1]
    # forecast_time "2026-12-07 09:50:00" is Israel time (UTC+2 in winter)
    assert newest.time.utcoffset().total_seconds() == 7200
    assert (newest.time.hour, newest.time.minute) == (9, 50)
    assert listing.frames == sorted(listing.frames, key=lambda f: f.time)


def test_falls_back_to_composite_when_radar_is_down():
    payload = {"data": {"types": {
        "IMSRadar": [_item("2026-01-01 10:00:00", "IMSRadar4GIS/IMSRadar4GIS_202601011000_3.png")],
        "radar": [_item("2026-01-01 09:50:00", "radarComposite/radarComposite_202601010950.gif")],
    }}}
    listing = parse_listing(payload)
    assert listing.source == "composite" and listing.bounds == COMPOSITE_BOUNDS
    assert len(listing.frames) == 1


def test_drops_faulty_frames_from_history():
    payload = {"data": {"types": {"IMSRadar": [
        _item("2026-01-01 09:55:00", "IMSRadar4GIS/IMSRadar4GIS_202601010955_2.png"),
        _item("2026-01-01 10:00:00", "IMSRadar4GIS/IMSRadar4GIS_202601011000_1.png"),
    ]}}}
    assert [f.status for f in parse_listing(payload).frames] == [1]


def test_rejects_unexpected_paths():
    payload = {"data": {"types": {"IMSRadar": [
        {"forecast_time": "2026-01-01 10:00:00", "file_name": "//evil.example/x_0.png"},
        {"forecast_time": "2026-01-01 10:00:00", "file_name": PREFIX + "../../secret_0.png"},
        {"forecast_time": "garbage", "file_name": PREFIX + "IMSRadar4GIS/a_0.png"},
    ]}}}
    assert parse_listing(payload).frames == []


def test_empty_payload():
    assert parse_listing({}).frames == []
