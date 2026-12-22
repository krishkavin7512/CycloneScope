"""Turn the raw downloads and the seed CSVs into the small JSON files the website reads.

    python -m pipeline.build_site --fetch   # download what's missing from data/raw/ (about 70 MB), then build
    python -m pipeline.build_site           # build from what's there

It reads the IBTrACS North Indian and last-three-years CSVs, geoBoundaries ADM2, Natural Earth land,
WorldPop 2020 (1 km) and the CPC RONI table.
Extra packages: shapely, tifffile, imagecodecs.
"""
from __future__ import annotations

import csv
import json
import math
import shutil
import sys
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta

import numpy as np
import tifffile
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import unary_union
from shapely import contains_xy

from .config import DATA, RAW, ROOT

IBTRACS = "https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/"
SOURCES = {
    "ibtracs_ni.csv": IBTRACS + "ibtracs.NI.list.v04r01.csv",
    "ibtracs_last3years.csv": IBTRACS + "ibtracs.last3years.list.v04r01.csv",
    "RONI.ascii.txt": "https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt",
    "ind_ppp_2020_1km_Aggregated.tif": "https://data.worldpop.org/GIS/Population/Global_2000_2020_1km/2020/IND/ind_ppp_2020_1km_Aggregated.tif",
    "geoBoundaries-IND-ADM2_simplified.geojson": "https://github.com/wmgeolab/geoBoundaries/raw/main/releaseData/gbOpen/IND/ADM2/geoBoundaries-IND-ADM2_simplified.geojson",
    "ne_50m_land.geojson": "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_land.geojson",
}


def fetch() -> None:
    """Download any missing raw file. A half-finished download never takes the real name."""
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        if (RAW / name).exists():
            continue
        print("  downloading", name)
        part = RAW / (name + ".part")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "CycloneScope"}), timeout=60) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        part.replace(RAW / name)
from .geo import destination, haversine_km

OUT = ROOT / "web" / "data"
NM, KT = 1.852, 1.852
# Map frame: Mercator, 1000 units wide
LON0, LON1, LAT0, LAT1, W = 75.5, 92.5, 9.5, 27.5, 1000.0
merc = lambda la: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(la) / 2)))
K = W / (LON1 - LON0)
H = (merc(LAT1) - merc(LAT0)) * K
px = lambda lo, la: (round((lo - LON0) * K, 1), round((merc(LAT1) - merc(la)) * K, 1))

CITY = {"Visakhapatnam": (17.69, 83.22), "Kakinada": (16.96, 82.24), "Bapatla": (15.90, 80.47), "Sri Vijaya Puram": (11.67, 92.74),
        "Yanam": (16.73, 82.21), "Narsapur": (16.43, 81.70)}
# Names in the warnings table -> names in the 2020-era boundary file. Four Andhra districts were created in 2022
# and are drawn as part of the district(s) they came from.
ALIAS = {"Nabarangpur": "Nabarangapur", "Balasore": "Baleshwar", "Deogarh": "Debagarh", "Koderma": "Kodarma", "Hazaribag": "Hazaribagh",
         "East Singhbhum": "Purbi Singhbhum", "South 24 Parganas": "South Twenty Four Parganas", "Purulia": "Puruliya",
         "Paschim Bardhaman": "Paschim Barddhaman", "Darjeeling": "Darjiling"}
SPLIT = {"Konaseema": ["East Godavari"], "Kakinada": ["East Godavari"], "Bapatla": ["Guntur", "Prakasam"], "Anakapalli": ["Visakhapatnam"]}
RANK = {"red": 5, "orange": 4, "yellow": 3, "alert": 2, "relief_fund_district": 1, "observed": 0}
SHOW = {"Nabarangapur": "Nabarangpur", "Baleshwar": "Balasore", "Debagarh": "Deogarh", "Kodarma": "Koderma", "Puruliya": "Purulia", "Darjiling": "Darjeeling",
        "Purbi Singhbhum": "East Singhbhum", "South Twenty Four Parganas": "South 24 Parganas", "Paschim Barddhaman": "Paschim Bardhaman"}


def dump(name, obj):
    p = OUT / name
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {name:<18} {p.stat().st_size / 1024:7.1f} KB")


def num(s):
    s = s.strip()
    return float(s) if s else None


def storms():
    """{sid: [row dict]} for the North Indian basin, newest file winning."""
    out = {}
    for f in ("ibtracs_ni.csv", "ibtracs_last3years.csv"):
        S = defaultdict(list)
        with open(RAW / f, encoding="utf-8", errors="replace") as fh:
            rd = csv.DictReader(fh)
            next(rd)
            for r in rd:
                if r["BASIN"] == "NI" and r["TRACK_TYPE"] in ("main", "PROVISIONAL", "US-PROVISIONAL"):
                    S[r["SID"]].append(r)
        out.update(S)
    return out


def lines(geom):
    if geom.is_empty:
        return []
    gs = geom.geoms if hasattr(geom, "geoms") else [geom]
    return [g for g in gs if g.geom_type == "Polygon"]


def path(geom, tol=0.012, min_area=0.0004):
    d = []
    for g in lines(geom.simplify(tol)):
        if g.area < min_area:
            continue
        P = []
        for lo, la in g.exterior.coords[:-1]:
            q = px(lo, la)
            if not P or P[-1] != q:
                P.append(q)
        if len(P) > 2:
            d.append("M" + "L".join(f"{x:g} {y:g}" for x, y in P) + "Z")
    return "".join(d)


def coast():
    """Coastlines for the opening animation (lon, lat in tenths of a degree) and copies of the seed tables."""
    fr = box(74, 4, 100, 28)
    out = []
    for f in json.load(open(RAW / "ne_50m_land.geojson", encoding="utf-8"))["features"]:
        for g in lines(shape(f["geometry"]).buffer(0).intersection(fr).simplify(.025)):
            if g.area > .02:
                out.append([round(c * 10) for lo, la in g.exterior.coords for c in (lo, la)])
    dump("coast.json", out)
    (OUT / "csv").mkdir(exist_ok=True)
    for f in DATA.glob("*.csv"):
        shutil.copy(f, OUT / "csv" / f.name)


def main():
    if "--fetch" in sys.argv:
        fetch()
    OUT.mkdir(parents=True, exist_ok=True)
    coast()
    if "--coast" in sys.argv:
        return
    S = storms()

    # ---------------------------------------------------------------- Arnab
    A = next(v for v in S.values() if v[0]["NAME"] == "ARNAB")
    T = [datetime.strptime(r["ISO_TIME"], "%Y-%m-%d %H:%M:%S") for r in A]
    hrs = np.array([(t - T[0]).total_seconds() / 3600 for t in T])
    lat, lon = np.array([float(r["LAT"]) for r in A]), np.array([float(r["LON"]) for r in A])
    at = lambda h: (float(np.interp(h, hrs, lat)), float(np.interp(h, hrs, lon)))
    quad = lambda r: [num(r[f"USA_R34_{q}"]) for q in ("NE", "SE", "SW", "NW")]

    # Population grid, cut to the map frame
    pg = tifffile.TiffFile(RAW / "ind_ppp_2020_1km_Aggregated.tif").pages[0]
    sx, sy = pg.tags["ModelPixelScaleTag"].value[:2]
    ox, oy = pg.tags["ModelTiepointTag"].value[3:5]
    pop = pg.asarray()
    pop = np.where(pop > 0, pop, 0).astype("f8")
    r0, r1, c0, c1 = int((oy - LAT1) / sy), int((oy - LAT0) / sy), int((LON0 - ox) / sx), int((LON1 - ox) / sx)
    pop = pop[max(r0, 0):r1, max(c0, 0):c1]
    glat = oy - (np.arange(pop.shape[0]) + max(r0, 0) + .5) * sy
    glon = ox + (np.arange(pop.shape[1]) + max(c0, 0) + .5) * sx
    GLO, GLA = np.meshgrid(glon, glat)
    live = pop > 0

    def in_gale(h):
        """Cells inside the 34-kt wind radii at hour h (radii interpolated in time)."""
        have = [(hh, quad(r)) for hh, r in zip(hrs, A) if quad(r)[0]]
        if not have or h < have[0][0] or h > have[-1][0]:
            return None, None
        hh = np.array([x[0] for x in have])
        R = [float(np.interp(h, hh, [x[1][k] for x in have])) * NM for k in range(4)]
        la, lo = at(h)
        d = haversine_km(la, lo, GLA, GLO)
        b = (np.degrees(np.arctan2((GLO - lo) * np.cos(np.radians(la)), GLA - la)) + 360) % 360
        return d <= np.choose((b // 90).astype(int) % 4, R), R

    swath = np.zeros_like(live)
    near = np.full(pop.shape, np.inf)
    for h in np.arange(0, hrs[-1] + .01, .5):
        m, _ = in_gale(h)
        if m is not None:
            swath |= m
        la, lo = at(h)
        near = np.minimum(near, haversine_km(la, lo, GLA, GLO))
    expo = {"gale": float(pop[swath].sum()), **{f"km{k}": float(pop[near <= k].sum()) for k in (25, 50, 100)}}

    pts = []
    for i, r in enumerate(A):
        ist = T[i] + timedelta(hours=5, minutes=30)
        q = quad(r)
        ring = None
        peak = None
        if q[0]:
            ring = []
            for b in range(0, 360, 6):
                # quadrant radii, eased near the quadrant edges so the outline has no steps
                c = (b - 45) / 90
                k = math.floor(c) % 4
                f = c - math.floor(c)
                f = f * f * (3 - 2 * f)
                rad = (q[k] * (1 - f) + q[(k + 1) % 4] * f) * NM
                y, x = destination(lat[i], lon[i], b, rad)
                ring.append(px(float(x), float(y)))
            m, _ = in_gale(hrs[i])
            peak = round(float(pop[m].sum()))
        w = num(r["USA_WIND"])
        pts.append({"t": ist.strftime("%Y-%m-%dT%H:%M"), "lat": float(lat[i]), "lon": float(lon[i]), "xy": px(lon[i], lat[i]),
                    "kt": w, "kmh": w and round(w * KT), "hpa": num(r["USA_PRES"]), "land": num(r["DIST2LAND"]),
                    "yanam": round(float(haversine_km(lat[i], lon[i], *CITY["Yanam"]))), "ring": ring, "gale": peak})

    # IMD bulletin distances against the recorded track
    checks = []
    for when, claims in (("2026-10-26 05:30", {"Visakhapatnam": 650, "Kakinada": 730, "Sri Vijaya Puram": 590}),
                         ("2026-10-27 03:30", {"Visakhapatnam": 300, "Kakinada": 360, "Bapatla": 530}),
                         ("2026-10-27 05:30", {"Visakhapatnam": 260})):
        h = (datetime.strptime(when, "%Y-%m-%d %H:%M") - timedelta(hours=5, minutes=30) - T[0]).total_seconds() / 3600
        la, lo = at(h)
        checks += [{"t": when, "city": c, "imd": k, "track": round(float(haversine_km(la, lo, *CITY[c])))} for c, k in claims.items()]
    imd_ll = (16.45, 81.90)
    h_ll = (datetime(2026, 10, 27, 21, 30) - T[0]).total_seconds() / 3600   # 03:00 IST, middle of IMD's 02:00-04:00
    la, lo = at(h_ll)
    fine = [(h, float(haversine_km(*at(h), *imd_ll))) for h in np.arange(24, 60, .1)]
    hb, db = min(fine, key=lambda x: x[1])
    landfall = {"imd": {"lat": imd_ll[0], "lon": imd_ll[1], "xy": px(imd_ll[1], imd_ll[0]), "window": "02:00–04:00 IST, 28 Oct"},
                "gap_km": round(float(haversine_km(la, lo, *imd_ll))), "nearest_km": round(db),
                "nearest_t": (T[0] + timedelta(hours=float(hb), minutes=330)).strftime("%Y-%m-%dT%H:%M"),
                "yanam_km": round(float(haversine_km(*imd_ll, *CITY["Yanam"])))}

    # ---------------------------------------------------------------- districts
    warn = defaultdict(list)
    for r in csv.DictReader(open(DATA / "arnab_2026_district_warnings.csv", encoding="utf-8")):
        if "state-level" in r["district"]:
            continue
        for n in SPLIT.get(r["district"], [ALIAS.get(r["district"], r["district"])]):
            warn[n].append(r)
    track = LineString([(lo * math.cos(math.radians(18)), la) for lo, la in zip(lon, lat)])
    frame = box(LON0, LAT0, LON1, LAT1)
    D, used, polys = [], set(), []
    for f in json.load(open(RAW / "geoBoundaries-IND-ADM2_simplified.geojson", encoding="utf-8"))["features"]:
        n, g = f["properties"]["shapeName"], shape(f["geometry"]).buffer(0)
        if not g.intersects(frame):
            continue
        polys.append(g)
        x0, y0, x1, y1 = g.bounds
        ii = np.where((glat >= y0) & (glat <= y1))[0]
        jj = np.where((glon >= x0) & (glon <= x1))[0]
        p = gale = None
        if len(ii) and len(jj):
            sl = np.s_[ii[0]:ii[-1] + 1, jj[0]:jj[-1] + 1]
            m = contains_xy(g, GLO[sl], GLA[sl])
            p, gale = float(pop[sl][m].sum()), float((pop[sl] * swath[sl])[m].sum())
        d = path(g.intersection(frame))
        if not d:
            d = path(g.intersection(frame), tol=0.001, min_area=0)     # Yanam is tiny
        c = g.representative_point()
        o = {"n": SHOW.get(n, n), "d": d, "c": px(c.x, c.y), "p": p and round(p), "km": round(float(np.min(near[sl][m]))) if p and m.any() else None}
        if gale and gale > 500:
            o["g"] = round(gale)
        ws = warn.get(n)
        if ws and not (n == "Balrampur"):
            used.add(n)
            top = max(ws, key=lambda r: RANK[r["level"]])
            o |= {"w": top["level"], "s": top["state"], "h": top["hazard"], "dt": top["date"], "src": top["source_id"]}
            new = [r["district"] for r in ws if r["district"] in SPLIT]
            if new:
                o["now"] = new
        D.append(o)
    missing = set(warn) - used
    assert not missing, missing
    lands = unary_union([shape(f["geometry"]).buffer(0).intersection(frame.buffer(1)) for f in json.load(open(RAW / "ne_50m_land.geojson", encoding="utf-8"))["features"]])
    india = unary_union([g.buffer(.02) for g in polys])
    other = lands.difference(india).intersection(frame)
    dump("map.json", {"w": W, "h": round(H, 1), "frame": [LON0, LAT0, LON1, LAT1], "other": path(other, .02, .002), "districts": D,
                      "cities": [{"n": n, "xy": px(lo, la)} for n, (la, lo) in {**CITY, "Bhubaneswar": (20.30, 85.82), "Hyderabad": (17.39, 78.49), "Chennai": (13.08, 80.27), "Kolkata": (22.57, 88.36), "Raipur": (21.25, 81.63)}.items() if LON0 < lo < LON1 and n not in ("Bapatla", "Sri Vijaya Puram")]})

    levels = defaultdict(lambda: [0, 0])
    for o in D:
        if "w" in o:
            levels[o["w"]][0] += 1
            levels[o["w"]][1] += o["p"] or 0

    # ---------------------------------------------------------------- Montha, on IMD's own best track
    M = next(v for v in S.values() if v[0]["NAME"] == "MONTHA")
    montha = [{"t": (datetime.strptime(r["ISO_TIME"], "%Y-%m-%d %H:%M:%S") + timedelta(minutes=330)).strftime("%Y-%m-%dT%H:%M"),
               "xy": px(float(r["LON"]), float(r["LAT"])), "lat": float(r["LAT"]), "lon": float(r["LON"]), "kt": num(r["NEWDELHI_WIND"]), "grade": r["NEWDELHI_GRADE"].strip()} for r in M]
    dump("arnab.json", {"points": pts, "exposure": expo, "checks": checks, "landfall": landfall, "levels": levels, "montha": montha})

    # ---------------------------------------------------------------- every Bay storm
    bay, faint = [], []
    for sid, v in S.items():
        P = [(float(r["LAT"]), float(r["LON"]), r) for r in v]
        if not any(r["SUBBASIN"] == "BB" for *_, r in P):
            continue
        nd = max((num(r["NEWDELHI_WIND"]) or 0) for *_, r in P if r["SUBBASIN"] == "BB")
        us = max((num(r["USA_WIND"]) or 0) for *_, r in P if r["SUBBASIN"] == "BB")
        t0 = datetime.strptime(v[0]["ISO_TIME"], "%Y-%m-%d %H:%M:%S")
        line = LineString([(b * math.cos(math.radians(16.7)), a) for a, b, _ in P]) if len(P) > 1 else None
        dy = line.distance(Point(CITY["Yanam"][1] * math.cos(math.radians(16.7)), CITY["Yanam"][0])) * 111.2 if line else 9999
        bay.append({"sid": sid, "name": v[0]["NAME"].title(), "y": t0.year, "m": t0.month, "nd": nd, "us": us, "d": dy, "n": len(P)})
        if len(P) >= 4:
            step = [p for i, p in enumerate(P) if i % 4 == 0 or i == len(P) - 1]
            faint.append([t0.year, [c for a, b, _ in step for c in (round(b * 10), round(a * 10))], v[0]["NAME"].title() if v[0]["NAME"] in ("ARNAB", "MONTHA", "FANI", "PHAILIN", "HUDHUD") else ""])
    faint.sort(key=lambda x: x[0])
    dump("tracks.json", faint)

    cyc = [b for b in bay if b["nd"] >= 34]
    years = list(range(1990, 2026))
    per = {y: [0, 0, 0] for y in years}
    month = [0] * 12
    for b in cyc:
        if b["y"] in per:
            per[b["y"]][0 if b["nd"] < 48 else 1 if b["nd"] < 64 else 2] += 1
            month[b["m"] - 1] += 1
    close = sorted([b for b in cyc if b["y"] >= 1990 and b["d"] <= 100], key=lambda b: b["y"])
    # ---------------------------------------------------------------- El Nino against the season
    roni = defaultdict(dict)
    for ln in (RAW / "RONI.ascii.txt").read_text().splitlines():
        a = ln.split()
        if len(a) == 3 and a[1].isdigit():
            roni[a[0]][int(a[1])] = float(a[2])
    ond = {y: sum(1 for b in cyc if b["y"] == y and b["m"] in (10, 11, 12)) for y in years}
    x, k = np.array([roni["OND"][y] for y in years]), np.array([ond[y] for y in years], float)

    def pois(x, k):
        X = np.c_[np.ones_like(x), x]
        b = np.array([math.log(max(k.mean(), .1)), 0.])
        for _ in range(60):
            mu = np.exp(np.clip(X @ b, -8, 8))
            s = np.linalg.solve(X.T @ (mu[:, None] * X) + 1e-9 * np.eye(2), X.T @ (k - mu))
            b = b + s
            if abs(s).max() < 1e-9:
                break
        return b
    b = pois(x, k)
    rng = np.random.default_rng(7)
    bs = np.array([pois(x[i], k[i]) for i in rng.integers(0, len(x), (4000, len(x)))])
    ratio = [float(np.exp(v)) for v in (b[1], *np.percentile(bs[:, 1], [2.5, 97.5]))]
    recent = [[s, int(y), v] for y in (2025, 2026) for s, v in ((s, roni[s].get(y)) for s in ("DJF", "JFM", "FMA", "MAM", "AMJ", "MJJ", "JJA", "JAS", "ASO", "SON", "OND", "NDJ")) if v is not None]
    dump("history.json", {"n_all": len(bay), "first": min(b["y"] for b in bay), "last": max(b["y"] for b in bay), "years": years, "per": [per[y] for y in years], "month": month, "n_cyc": sum(map(sum, per.values())),
                          "close": [{"name": b["name"], "y": b["y"], "m": b["m"], "kmh": round(b["nd"] * KT), "d": round(b["d"])} for b in close],
                          "roni": recent, "enso": {"x": [float(v) for v in x], "k": [int(v) for v in k], "b": [float(v) for v in b], "ratio": ratio},
                          "s2026": [{"name": b["name"], "us": b["us"], "m": b["m"]} for b in bay if b["y"] == 2026 and b["us"] >= 34]})

    print("\nexposure (2020 residents):", {k: f"{v / 1e6:.2f} M" for k, v in expo.items()})
    print("levels:", {k: (v[0], f"{v[1] / 1e6:.1f} M") for k, v in levels.items()})
    print("landfall:", landfall)
    for c in checks:
        print("  check", c)
    print("Bay systems", len(bay), "| cyclones 1990-2025", sum(map(sum, per.values())), "| by month", month)
    print("within 100 km of Yanam:", [(b["name"], b["y"], b["nd"], round(b["d"])) for b in close])
    print("OND storms per +1 RONI: x%.2f (95%% %.2f-%.2f), mean %.2f a season, r=%.2f" % (*ratio, k.mean(), np.corrcoef(x, k)[0, 1]))
    print("strongest El Nino seasons:", sorted([(float(a), y, int(c)) for a, y, c in zip(x, years, k)])[-6:])


if __name__ == "__main__":
    main()
