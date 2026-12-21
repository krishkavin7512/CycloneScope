"""Open-Meteo client (free, non-commercial). Batches many points per request and caches.

APIs used
- archive      : ERA5 / ERA5-Land reanalysis (training targets, observed proxy for verification)
- previous_runs: archived NWP forecasts by lead day (operational NWP baseline, 2024+)
- forecast     : live NWP forecast (active storm runs)
- elevation    : Copernicus DEM 90 m point elevation

Free-tier limits (check current docs): ~600 calls/min, 5 000/h, 10 000/day, where a request for
N locations counts as N calls. `min_interval` below keeps a 100-point batch at ~500 calls/min.
"""
from __future__ import annotations

import argparse
from datetime import date

import numpy as np
import pandas as pd

from .http import get_json_cached

API = {
    "archive": "https://archive-api.open-meteo.com/v1/archive",
    "previous_runs": "https://previous-runs-api.open-meteo.com/v1/forecast",
    "forecast": "https://api.open-meteo.com/v1/forecast",
    "historical_forecast": "https://historical-forecast-api.open-meteo.com/v1/forecast",
    "elevation": "https://api.open-meteo.com/v1/elevation",
}
BATCH = 100


def fetch_hourly(api: str, lats, lons, variables: list[str], start: str | None = None,
                 end: str | None = None, extra: dict | None = None) -> tuple[pd.DatetimeIndex, dict]:
    """Return (times_utc, {var: array[n_points, n_times]}). NaN where missing."""
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    out: dict[str, list[np.ndarray]] = {v: [] for v in variables}
    times = None
    for i in range(0, len(lats), BATCH):
        la, lo = lats[i:i + BATCH], lons[i:i + BATCH]
        params = {
            "latitude": ",".join(f"{x:.2f}" for x in la),
            "longitude": ",".join(f"{x:.2f}" for x in lo),
            "hourly": ",".join(variables),
            "timezone": "GMT",
        }
        if start:
            params["start_date"], params["end_date"] = start, end
        params.update(extra or {})
        js = get_json_cached(API[api], params, namespace=f"om_{api}",
                             min_interval=12.0 if len(la) > 20 else 1.0)
        if isinstance(js, dict):
            js = [js]
        for j in js:
            h = j["hourly"]
            t = pd.to_datetime(h["time"]).tz_localize("UTC")
            if times is None:
                times = t
            for v in variables:
                arr = np.array([np.nan if x is None else x for x in h.get(v, [None] * len(t))], float)
                out[v].append(arr[: len(times)])
    return times, {v: np.vstack(a) for v, a in out.items()}


def elevation(lats, lons) -> np.ndarray:
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    res = []
    for i in range(0, len(lats), BATCH):
        params = {"latitude": ",".join(f"{x:.2f}" for x in lats[i:i + BATCH]),
                  "longitude": ",".join(f"{x:.2f}" for x in lons[i:i + BATCH])}
        js = get_json_cached(API["elevation"], params, namespace="om_elevation", min_interval=0.5)
        res.extend(js["elevation"])
    return np.array(res, float)


def window_sum(times: pd.DatetimeIndex, arr: np.ndarray, end: pd.Timestamp, hours: int = 24) -> np.ndarray:
    """Sum hourly values over (end-hours, end]. Hourly precip at time t is the preceding hour."""
    m = (times > end - pd.Timedelta(hours=hours)) & (times <= end)
    if m.sum() < hours * 0.9:
        return np.full(arr.shape[0], np.nan)
    return np.nansum(arr[:, m], axis=1)


def window_max(times: pd.DatetimeIndex, arr: np.ndarray, end: pd.Timestamp, hours: int = 24) -> np.ndarray:
    m = (times > end - pd.Timedelta(hours=hours)) & (times <= end)
    if m.sum() < hours * 0.9:
        return np.full(arr.shape[0], np.nan)
    return np.nanmax(arr[:, m], axis=1)


def main() -> None:
    """Live pull: latest forecast at the coarse NWP grid (used by build_grid --issue latest)."""
    from ..features.grid import load_cells
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=4)
    a = ap.parse_args()
    cells = load_cells()
    nwp = cells[cells.nwp_node]
    times, d = fetch_hourly("forecast", nwp.lat, nwp.lon, ["precipitation", "wind_gusts_10m"],
                            extra={"forecast_days": a.days, "past_days": 3})
    print(f"forecast {date.today()}: {d['precipitation'].shape} for {len(nwp)} nodes, {times[0]}..{times[-1]}")


if __name__ == "__main__":
    main()
