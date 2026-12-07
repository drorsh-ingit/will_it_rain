"""Mapping between lat/lon and radar image pixels.

IMS displays its radar PNGs with Leaflet's ``L.imageOverlay``, which stretches
the image linearly in Web Mercator. So x is linear in longitude and y is linear
in the Mercator projection of latitude (not in latitude itself).
"""

from __future__ import annotations

import math
from dataclasses import dataclass


def _merc(lat: float) -> float:
    return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _inv_merc(y: float) -> float:
    return math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)


@dataclass(frozen=True)
class Bounds:
    south: float
    west: float
    north: float
    east: float

    def contains(self, lat: float, lon: float) -> bool:
        return self.south <= lat <= self.north and self.west <= lon <= self.east

    def as_leaflet(self) -> list[list[float]]:
        return [[self.south, self.west], [self.north, self.east]]


# Taken from the IMS radar page's Leaflet overlay configuration.
IMS_RADAR_BOUNDS = Bounds(
    south=29.4468656950938161,
    west=31.7662931774178858,
    north=34.5318966003582659,
    east=37.864813247553009,
)
COMPOSITE_BOUNDS = Bounds(
    south=29.4373462909,
    west=31.9347389087,
    north=34.5078463729,
    east=37.8574239563,
)


@dataclass(frozen=True)
class Grid:
    """A radar image grid: its geographic bounds and pixel size."""

    bounds: Bounds
    width: int
    height: int

    def to_pixel(self, lat: float, lon: float) -> tuple[float, float]:
        """Return (x, y) in pixel coordinates; y grows southwards."""
        b = self.bounds
        x = (lon - b.west) / (b.east - b.west) * self.width
        y = (_merc(b.north) - _merc(lat)) / (_merc(b.north) - _merc(b.south)) * self.height
        return x, y

    def to_latlon(self, x: float, y: float) -> tuple[float, float]:
        b = self.bounds
        lon = b.west + x / self.width * (b.east - b.west)
        m = _merc(b.north) - y / self.height * (_merc(b.north) - _merc(b.south))
        return _inv_merc(m), lon

    @property
    def km_per_pixel(self) -> float:
        """Approximate ground size of a pixel at the centre of the image."""
        b = self.bounds
        mid_lat = (b.south + b.north) / 2
        km_per_deg_lon = 111.32 * math.cos(math.radians(mid_lat))
        return (b.east - b.west) * km_per_deg_lon / self.width
