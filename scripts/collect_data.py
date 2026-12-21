"""
CycloneScope — free data collector (no paid APIs).

Usage:
    pip install requests pandas pdfplumber beautifulsoup4
    python scripts/collect_data.py all            # everything below
    python scripts/collect_data.py ibtracs        # NI best tracks
    python scripts/collect_data.py climate        # RONI, ONI, DMI
    python scripts/collect_data.py forecast       # Open-Meteo live forecast for AOI points
    python scripts/collect_data.py bulletins URL  # scrape PDF links from an IMD/RSMC listing page

Outputs land in data/raw/ (never committed if large; see .gitignore).
URLs were valid as of Oct 2026 — if one 404s, check the provider's page and update URLS.
"""
from __future__ import annotations

import io
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "CycloneScope-research/0.1 (student project; contact via GitHub)"}

URLS = {
    "ibtracs_ni": "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv",
    "roni": "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt",
    "oni": "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt",
    "dmi": "https://psl.noaa.gov/gcos_wgsp/Timeseries/Data/dmi.had.long.data",
    "openmeteo": "https://api.open-meteo.com/v1/forecast",
}

# Area of interest: Indian east coast + inland track corridor
AOI = {"lat_min": 10.0, "lat_max": 27.0, "lon_min": 76.0, "lon_max": 90.0}

# Sample points for live forecast pulls (district HQs on Arnab's path)
FORECAST_POINTS = {
    "Kakinada": (16.99, 82.25), "Yanam": (16.73, 82.21), "Visakhapatnam": (17.69, 83.22),
    "Srikakulam": (18.30, 83.90), "Koraput": (18.81, 82.71), "Rayagada": (19.17, 83.42),
    "Gajapati": (18.80, 84.09), "Nabarangpur": (19.23, 82.55), "Jagdalpur": (19.07, 82.03),
    "Raipur": (21.25, 81.63), "Ranchi": (23.34, 85.31), "Bhubaneswar": (20.30, 85.82),
}


def _get(url: str, **kw) -> requests.Response:
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            print(f"  retry {attempt + 1}/3 {url}: {e}")
            time.sleep(2 ** attempt)
    raise RuntimeError(f"failed: {url}")


# ---------------------------------------------------------------- best tracks
def fetch_ibtracs() -> Path:
    print("IBTrACS North Indian ...")
    r = _get(URLS["ibtracs_ni"])
    # row 2 of the file is a units row -> skip it
    df = pd.read_csv(io.StringIO(r.text), skiprows=[1], low_memory=False)
    keep = ["SID", "SEASON", "NAME", "ISO_TIME", "NATURE", "LAT", "LON",
            "WMO_WIND", "WMO_PRES", "NEWDELHI_WIND", "NEWDELHI_PRES", "NEWDELHI_GRADE",
            "DIST2LAND", "LANDFALL", "STORM_SPEED", "STORM_DIR", "BASIN", "SUBBASIN"]
    df = df[[c for c in keep if c in df.columns]]
    df["ISO_TIME"] = pd.to_datetime(df["ISO_TIME"], errors="coerce")
    for c in ["LAT", "LON", "WMO_WIND", "NEWDELHI_WIND", "NEWDELHI_PRES", "DIST2LAND"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    out = RAW / "ibtracs_ni.parquet"
    df.to_parquet(out, index=False)
    bob = df[df.get("SUBBASIN", "") == "BB"]
    print(f"  saved {len(df):,} rows ({bob['SID'].nunique()} Bay of Bengal storms) -> {out}")
    return out


# ------------------------------------------------------------ climate indices
def _parse_cpc_seasonal(text: str, name: str) -> pd.DataFrame:
    """CPC ONI/RONI ascii: columns SEAS YR TOTAL ANOM (whitespace)."""
    df = pd.read_csv(io.StringIO(text), sep=r"\s+")
    df.columns = [c.upper() for c in df.columns]
    df = df.rename(columns={"ANOM": name})
    return df[["SEAS", "YR", name]]


def _parse_psl_long(text: str, name: str) -> pd.DataFrame:
    """PSL 'long' format: first line = years, then YEAR + 12 monthly values, ends with missing flag."""
    lines = [ln.split() for ln in text.strip().splitlines()]
    rows = []
    for parts in lines[1:]:
        if len(parts) == 13 and re.fullmatch(r"\d{4}", parts[0]):
            yr = int(parts[0])
            for m, v in enumerate(parts[1:], start=1):
                rows.append({"year": yr, "month": m, name: float(v)})
    df = pd.DataFrame(rows)
    return df[df[name] > -90]  # drop missing (-99.99 etc.)


def fetch_climate() -> None:
    print("Climate indices ...")
    for key in ["roni", "oni"]:
        try:
            df = _parse_cpc_seasonal(_get(URLS[key]).text, key.upper())
            df.to_csv(RAW / f"{key}.csv", index=False)
            print(f"  {key}: {len(df)} rows")
        except Exception as e:  # keep going if one index moves
            print(f"  {key} FAILED: {e}")
    try:
        dmi = _parse_psl_long(_get(URLS["dmi"]).text, "DMI")
        dmi.to_csv(RAW / "dmi.csv", index=False)
        print(f"  dmi: {len(dmi)} rows")
    except Exception as e:
        print(f"  dmi FAILED: {e}")


# ------------------------------------------------------------- live forecast
def fetch_forecast() -> Path:
    print("Open-Meteo forecast (non-commercial use) ...")
    frames = []
    for place, (lat, lon) in FORECAST_POINTS.items():
        params = {
            "latitude": lat, "longitude": lon, "timezone": "Asia/Kolkata",
            "hourly": "precipitation,wind_speed_10m,wind_gusts_10m,pressure_msl",
            "forecast_days": 3, "models": "best_match",
        }
        j = _get(URLS["openmeteo"], params=params).json()
        df = pd.DataFrame(j["hourly"])
        df["place"], df["lat"], df["lon"] = place, lat, lon
        frames.append(df)
        time.sleep(0.5)  # be polite
    out = RAW / f"openmeteo_{pd.Timestamp.now(tz='Asia/Kolkata'):%Y%m%d_%H}.parquet"
    pd.concat(frames).to_parquet(out, index=False)
    print(f"  saved -> {out}")
    return out


# ----------------------------------------------------- IMD / RSMC bulletins
def scrape_bulletins(listing_url: str, pattern: str = r"\.pdf$", limit: int = 50) -> Path:
    """Download PDFs linked from an IMD/RSMC listing page and extract text.
    Respect robots.txt and keep `limit` small; these are public warning products."""
    from bs4 import BeautifulSoup
    import pdfplumber

    print(f"Bulletins from {listing_url} ...")
    soup = BeautifulSoup(_get(listing_url).text, "html.parser")
    links = [urljoin(listing_url, a["href"]) for a in soup.find_all("a", href=True)
             if re.search(pattern, a["href"], re.I)][:limit]
    outdir = RAW / "bulletins"
    outdir.mkdir(exist_ok=True)
    rows = []
    for url in links:
        name = url.rsplit("/", 1)[-1]
        pdf_path = outdir / name
        if not pdf_path.exists():
            pdf_path.write_bytes(_get(url).content)
            time.sleep(1)
        with pdfplumber.open(pdf_path) as pdf:
            text = "\n".join(p.extract_text() or "" for p in pdf.pages)
        rows.append({"url": url, "file": name, **parse_bulletin(text)})
    out = RAW / "bulletins_parsed.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"  {len(rows)} bulletins -> {out}")
    return out


_LATLON = re.compile(r"latitude\s*([\d.]+)\s*°?\s*N.*?longitude\s*([\d.]+)\s*°?\s*E", re.I | re.S)
_WIND = re.compile(r"(\d{2,3})\s*-\s*(\d{2,3})\s*kmph\s*gusting\s*to\s*(\d{2,3})", re.I)
_TIME = re.compile(r"(\d{4})\s*hrs?\s*IST.*?(\d{1,2})(?:st|nd|rd|th)?\s+(\w+)\s*,?\s*(\d{4})", re.I | re.S)
_GRADE = re.compile(r"(Super Cyclonic Storm|Extremely Severe Cyclonic Storm|Very Severe Cyclonic Storm|"
                    r"Severe Cyclonic Storm|Cyclonic Storm|Deep Depression|Depression|Well Marked Low)", re.I)


def parse_bulletin(text: str) -> dict:
    """Best-effort field extraction. Always eyeball a sample — bulletin wording varies."""
    d: dict = {}
    if m := _LATLON.search(text):
        d["lat"], d["lon"] = float(m.group(1)), float(m.group(2))
    if m := _WIND.search(text):
        d["wind_min"], d["wind_max"], d["gust"] = map(int, m.groups())
    if m := _TIME.search(text):
        d["time_text"] = " ".join(m.groups())
    if m := _GRADE.search(text):
        d["grade"] = m.group(1).title()
    return d


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("ibtracs", "all"):
        fetch_ibtracs()
    if cmd in ("climate", "all"):
        fetch_climate()
    if cmd in ("forecast", "all"):
        fetch_forecast()
    if cmd == "bulletins":
        scrape_bulletins(sys.argv[2])
