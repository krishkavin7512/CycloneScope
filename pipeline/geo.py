"""Small, dependency-light geodesy + grid helpers (numpy only)."""
from __future__ import annotations

import numpy as np

from .config import LAT_MIN, LON_MIN, NX, NY, RES

R_EARTH_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km; broadcasts over numpy arrays."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(np.asarray(lon2) - np.asarray(lon1))
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * R_EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def bearing_deg(lat1, lon1, lat2, lon2):
    """Initial bearing from point 1 to point 2, degrees clockwise from north."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(np.asarray(lon2) - np.asarray(lon1))
    x = np.sin(dl) * np.cos(p2)
    y = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dl)
    return (np.degrees(np.arctan2(x, y)) + 360) % 360


def destination(lat, lon, bearing, dist_km):
    """Point reached travelling dist_km from (lat, lon) on a given bearing."""
    p1, l1, b = np.radians(lat), np.radians(lon), np.radians(bearing)
    d = np.asarray(dist_km) / R_EARTH_KM
    p2 = np.arcsin(np.sin(p1) * np.cos(d) + np.cos(p1) * np.sin(d) * np.cos(b))
    l2 = l1 + np.arctan2(np.sin(b) * np.sin(d) * np.cos(p1), np.cos(d) - np.sin(p1) * np.sin(p2))
    return np.degrees(p2), (np.degrees(l2) + 540) % 360 - 180


# ------------------------------------------------------------------ grid ----
def cell_id(lat, lon) -> str:
    return f"c_{int(round(lat * 10))}_{int(round(lon * 10))}"


def grid_axes():
    lats = LAT_MIN + RES * np.arange(NY)
    lons = LON_MIN + RES * np.arange(NX)
    return np.round(lats, 1), np.round(lons, 1)


def grid_index(lat, lon):
    """Row/col of the 0.1° cell containing (lat, lon). Cells are centred on multiples of 0.1."""
    iy = np.floor((np.asarray(lat) - LAT_MIN) / RES + 0.5).astype(int)
    ix = np.floor((np.asarray(lon) - LON_MIN) / RES + 0.5).astype(int)
    return iy, ix


def mercator_y(lat):
    return np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def inverse_mercator_y(y):
    return np.degrees(2 * np.arctan(np.exp(y)) - np.pi / 2)
