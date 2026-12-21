"""IBTrACS v04r01 North Indian best tracks -> tidy parquet + storm helpers.

Wind priority: IMD (NEWDELHI_WIND, 3-min kt) > WMO_WIND > JTWC USA_WIND x 0.88 (1-min -> 3-min).
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ..config import PROCESSED, RAW
from .http import get

URL = ("https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-"
       "ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv")
CSV = RAW / "ibtracs_ni.csv"
OUT = PROCESSED / "ibtracs_tracks.parquet"

NUM = ["LAT", "LON", "WMO_WIND", "WMO_PRES", "USA_WIND", "USA_PRES", "USA_RMW", "USA_ROCI", "USA_POCI",
       "NEWDELHI_WIND", "NEWDELHI_PRES", "NEWDELHI_LAT", "NEWDELHI_LON", "NEWDELHI_POCI", "NEWDELHI_DP",
       "DIST2LAND", "LANDFALL", "STORM_SPEED", "STORM_DIR"]


def download() -> None:
    print("IBTrACS NI download ...")
    CSV.write_bytes(get(URL, timeout=1800).content)


def build() -> pd.DataFrame:
    if not CSV.exists():
        download()
    df = pd.read_csv(CSV, skiprows=[1], low_memory=False, keep_default_na=False, na_values=["", " "])
    keep = ["SID", "SEASON", "NAME", "ISO_TIME", "NATURE", "SUBBASIN", "TRACK_TYPE", "NEWDELHI_GRADE"] + \
        [c for c in NUM if c in df.columns]
    df = df[[c for c in keep if c in df.columns]].copy()
    for c in NUM:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    df["time"] = pd.to_datetime(df["ISO_TIME"], errors="coerce").dt.tz_localize("UTC")
    df["wind_kt"] = df["NEWDELHI_WIND"].fillna(df["WMO_WIND"]).fillna(df["USA_WIND"] * 0.88)
    df["pres_hpa"] = df["NEWDELHI_PRES"].fillna(df["WMO_PRES"]).fillna(df["USA_PRES"])
    df["poci_hpa"] = df.get("NEWDELHI_POCI", pd.Series(np.nan, index=df.index)).fillna(
        df.get("USA_POCI", pd.Series(np.nan, index=df.index)))
    df["rmw_km"] = df.get("USA_RMW", pd.Series(np.nan, index=df.index)) * 1.852
    df["NAME"] = df["NAME"].astype(str).str.strip().str.upper()
    df["SEASON"] = pd.to_numeric(df["SEASON"], errors="coerce").astype("Int64")
    df = df.dropna(subset=["time", "LAT", "LON"]).rename(columns={"LAT": "lat", "LON": "lon"})
    df = df.sort_values(["SID", "time"]).drop_duplicates(["SID", "time"])
    cols = ["SID", "SEASON", "NAME", "time", "NATURE", "SUBBASIN", "TRACK_TYPE", "lat", "lon", "wind_kt",
            "pres_hpa", "poci_hpa", "rmw_km", "DIST2LAND", "LANDFALL", "STORM_SPEED", "STORM_DIR",
            "NEWDELHI_GRADE"]
    df = df[[c for c in cols if c in df.columns]].reset_index(drop=True)
    df.to_parquet(OUT, index=False)
    print(f"  {len(df):,} track points, {df.SID.nunique()} storms, seasons "
          f"{df.SEASON.min()}-{df.SEASON.max()} -> {OUT}")
    return df


def load() -> pd.DataFrame:
    if not OUT.exists():
        return build()
    return pd.read_parquet(OUT)


def storm_summary(df: pd.DataFrame | None = None) -> pd.DataFrame:
    df = load() if df is None else df
    g = df.groupby("SID")
    s = pd.DataFrame({
        "season": g.SEASON.first(), "name": g.NAME.first(),
        "subbasin": g.SUBBASIN.agg(lambda x: x.mode().iat[0] if len(x.mode()) else ""),
        "t0": g.time.min(), "t1": g.time.max(), "vmax_kt": g.wind_kt.max(),
        "pmin_hpa": g.pres_hpa.min(), "n": g.size(),
    })
    return s.reset_index()


def find(name: str, season: int, df: pd.DataFrame | None = None) -> pd.DataFrame | None:
    df = load() if df is None else df
    m = (df.NAME == name.upper()) & (df.SEASON == season)
    return df[m].copy() if m.any() else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    a = ap.parse_args()
    if a.download:
        download()
    d = build()
    s = storm_summary(d)
    print(s.tail(12).to_string())
