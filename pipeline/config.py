"""Shared constants and paths for the CycloneScope pipeline."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
CACHE = RAW / "cache"
MODELS = ROOT / "models"
WEB_DATA = ROOT / "web" / "public" / "data"

for _p in (RAW, PROCESSED, CACHE, MODELS):
    _p.mkdir(parents=True, exist_ok=True)

# Area of interest (free tier): Indian east coast + inland track corridor
LAT_MIN, LAT_MAX = 10.0, 27.0
LON_MIN, LON_MAX = 76.0, 90.0
RES = 0.1  # degrees; cell centres sit on multiples of 0.1
NY = int(round((LAT_MAX - LAT_MIN) / RES)) + 1  # 171
NX = int(round((LON_MAX - LON_MIN) / RES)) + 1  # 141
COASTAL_BUFFER_KM = 50.0

# Coarse grid used for training samples (keeps free Open-Meteo quota in budget)
TRAIN_STEP = 10  # every 10th 0.1° cell = 1.0° spacing

# IMD 24 h rainfall categories (mm)
THRESHOLDS = {"heavy": 64.5, "vheavy": 115.6, "xheavy": 204.5}
LEADS = (24, 48, 72)

# IMD mean official track forecast error, km, used for cone radius and training jitter.
# Order-of-magnitude values from IMD verification reports; verify for your period.
TRACK_ERR_KM = {0: 0.0, 12: 50.0, 24: 70.0, 36: 90.0, 48: 110.0, 60: 135.0, 72: 160.0}

# IMD intensity scale (3-min sustained wind, knots)
IMD_GRADES = [
    (0, "L", "Low"),
    (17, "D", "Depression"),
    (28, "DD", "Deep Depression"),
    (34, "CS", "Cyclonic Storm"),
    (48, "SCS", "Severe Cyclonic Storm"),
    (64, "VSCS", "Very Severe Cyclonic Storm"),
    (90, "ESCS", "Extremely Severe Cyclonic Storm"),
    (120, "SuCS", "Super Cyclonic Storm"),
]

KT_TO_KMPH = 1.852
KT_TO_MS = 0.514444

MODEL_VER = "v0.1"

DISCLAIMER = (
    "CycloneScope is a research & decision-support prototype. It is not an official warning. "
    "Follow IMD, NDMA and your State Disaster Management Authority."
)


def grade_for_wind(kt: float | None) -> tuple[str, str]:
    """Return (short, long) IMD grade for a 3-min sustained wind in knots."""
    if kt is None or kt != kt:  # NaN
        return ("?", "Unknown")
    short, long_ = "L", "Low"
    for lo, s, l in IMD_GRADES:
        if kt >= lo:
            short, long_ = s, l
    return short, long_


def track_err_km(lead_h: float) -> float:
    """Linear interpolation of mean track error (km) for any lead in hours."""
    keys = sorted(TRACK_ERR_KM)
    if lead_h <= 0:
        return 0.0
    if lead_h >= keys[-1]:
        return TRACK_ERR_KM[keys[-1]] + (lead_h - keys[-1]) * 2.0
    for a, b in zip(keys, keys[1:]):
        if a <= lead_h <= b:
            w = (lead_h - a) / (b - a)
            return TRACK_ERR_KM[a] * (1 - w) + TRACK_ERR_KM[b] * w
    return 0.0
