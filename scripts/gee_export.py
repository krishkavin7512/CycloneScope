"""
CycloneScope — Earth Engine exports (free for non-commercial / research use).

Setup once:
    pip install earthengine-api geemap
    earthengine authenticate          # needs a Google Cloud project registered for EE
    export EE_PROJECT=<your-project-id>

Run:
    python scripts/gee_export.py rain   2026-10-26 2026-10-31   # IMERG daily totals on 0.1° grid
    python scripts/gee_export.py flood  2026-10-15 2026-10-26 2026-10-28 2026-11-03  # S1 before/after
    python scripts/gee_export.py static                          # DEM, GHSL pop, JRC water

Exports go to Google Drive folder 'cyclonescope' as GeoTIFF (free 15 GB Drive).
"""
import os
import sys

import ee

ee.Initialize(project=os.environ.get("EE_PROJECT"))

AOI = ee.Geometry.Rectangle([76.0, 10.0, 90.0, 27.0])  # lon_min, lat_min, lon_max, lat_max
FOLDER = "cyclonescope"


def _export(img: ee.Image, name: str, scale: int) -> None:
    task = ee.batch.Export.image.toDrive(
        image=img.clip(AOI), description=name, folder=FOLDER,
        region=AOI, scale=scale, crs="EPSG:4326", maxPixels=1e10)
    task.start()
    print("started", name)


def rain(start: str, end: str) -> None:
    """Daily IMERG totals (mm/day). IMERG V07 'precipitation' is mm/hr per 30-min step."""
    col = ee.ImageCollection("NASA/GPM_L3/IMERG_V07").filterDate(start, end).select("precipitation")
    days = ee.List.sequence(0, ee.Date(end).difference(ee.Date(start), "day").subtract(1))

    def daily(n):
        d0 = ee.Date(start).advance(n, "day")
        return col.filterDate(d0, d0.advance(1, "day")).sum().multiply(0.5).rename("rain_mm") \
                  .set("date", d0.format("YYYY-MM-dd"))

    stack = ee.ImageCollection(days.map(daily)).toBands()
    _export(stack, f"imerg_daily_{start}_{end}", 11132)  # ~0.1°


def flood(pre_s: str, pre_e: str, post_s: str, post_e: str) -> None:
    """Sentinel-1 VV log-ratio change -> candidate new water, masked by JRC permanent water + slope."""
    s1 = (ee.ImageCollection("COPERNICUS/S1_GRD")
          .filterBounds(AOI)
          .filter(ee.Filter.eq("instrumentMode", "IW"))
          .filter(ee.Filter.listContains("transmitterReceiverPolarisation", "VV"))
          .select("VV"))
    pre = s1.filterDate(pre_s, pre_e).median().focal_median(30, "circle", "meters")
    post = s1.filterDate(post_s, post_e).min().focal_median(30, "circle", "meters")
    diff = post.subtract(pre)                          # dB difference (S1 GRD in EE is dB)
    candidate = diff.lt(-3).And(post.lt(-16))          # tune thresholds per scene / Otsu
    perm = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select("seasonality").gte(10)
    slope = ee.Terrain.slope(ee.ImageCollection("COPERNICUS/DEM/GLO30").select("DEM").mosaic())
    flood_mask = candidate.And(perm.Not()).And(slope.lt(5)).rename("flood").uint8()
    _export(flood_mask, f"s1_flood_{post_s}", 30)
    _export(diff.rename("vv_diff_db").toFloat(), f"s1_diff_{post_s}", 30)


def static() -> None:
    dem = ee.ImageCollection("COPERNICUS/DEM/GLO30").select("DEM").mosaic().rename("elev")
    _export(dem.toInt16(), "dem_glo30_1km", 1000)
    pop = ee.ImageCollection("JRC/GHSL/P2023A/GHS_POP").filterDate("2020-01-01", "2021-01-01").first()
    _export(pop.rename("pop").toFloat(), "ghsl_pop_2020_1km", 1000)
    water = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").select("occurrence").unmask(0)
    _export(water.toUint8(), "jrc_water_occurrence_1km", 1000)


if __name__ == "__main__":
    fn, args = sys.argv[1], sys.argv[2:]
    {"rain": rain, "flood": flood, "static": static}[fn](*args)
