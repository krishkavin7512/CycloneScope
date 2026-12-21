"""Climate indices: CPC RONI (primary ENSO index), ONI, and IOD DMI (HadISST, NOAA PSL)."""
from __future__ import annotations

import io
import re

import pandas as pd

from ..config import PROCESSED
from .http import get

URLS = {
    "roni": "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt",
    "oni": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
    "dmi": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data",
}
SEASONS = ["DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ"]


def parse_cpc(text: str, name: str) -> pd.DataFrame:
    """CPC seasonal ascii (SEAS YR TOTAL ANOM). Returns season, year, value, centre month."""
    df = pd.read_csv(io.StringIO(text), sep=r"\s+")
    df.columns = [c.upper() for c in df.columns]
    val = "ANOM" if "ANOM" in df.columns else df.columns[-1]
    df = df.rename(columns={"SEAS": "season", "YR": "year", val: name})[["season", "year", name]]
    df["month"] = df["season"].map({s: i + 1 for i, s in enumerate(SEASONS)})  # centre month
    df[name] = pd.to_numeric(df[name], errors="coerce")
    return df.dropna(subset=[name])


def parse_psl_long(text: str, name: str) -> pd.DataFrame:
    rows = []
    for parts in (ln.split() for ln in text.strip().splitlines()[1:]):
        if len(parts) == 13 and re.fullmatch(r"\d{4}", parts[0]):
            for m, v in enumerate(parts[1:], start=1):
                rows.append({"year": int(parts[0]), "month": m, name: float(v)})
    df = pd.DataFrame(rows)
    return df[df[name] > -90].reset_index(drop=True)


def fetch() -> dict[str, pd.DataFrame]:
    out = {}
    for key in ("roni", "oni"):
        try:
            df = parse_cpc(get(URLS[key]).text, key.upper())
            df.to_csv(PROCESSED / f"{key}.csv", index=False)
            out[key] = df
            print(f"  {key}: {len(df)} rows, last {df.iloc[-1].season} {df.iloc[-1].year} = {df.iloc[-1][key.upper()]}")
        except Exception as e:
            print(f"  {key} FAILED: {e}")
    try:
        dmi = parse_psl_long(get(URLS["dmi"]).text, "DMI")
        dmi.to_csv(PROCESSED / "dmi.csv", index=False)
        out["dmi"] = dmi
        print(f"  dmi: {len(dmi)} rows, last {dmi.iloc[-1].year}-{dmi.iloc[-1].month:02d}")
    except Exception as e:
        print(f"  dmi FAILED: {e}")
    return out


def load(name: str) -> pd.DataFrame:
    p = PROCESSED / f"{name}.csv"
    if not p.exists():
        fetch()
    return pd.read_csv(p)


if __name__ == "__main__":
    fetch()
