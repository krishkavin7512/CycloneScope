# ARCHITECTURE — CycloneScope India (Free Tier)

## 1. Principle: static-first
Heavy work runs **offline in batch** (GitHub Actions + Earth Engine + Colab). Output = small static files (GeoJSON, Parquet, PMTiles, JSON). Frontend is a static site that reads them. No always-on server needed → ₹0 and nothing to crash during a storm.

```mermaid
flowchart LR
  subgraph Sources[Free sources]
    IMD[IMD/RSMC bulletins<br/>scraped]:::s
    IBT[IBTrACS NI]:::s
    OM[Open-Meteo NWP]:::s
    EE[Earth Engine:<br/>IMERG, ERA5, S1, S2,<br/>DEM, GHSL, JRC, VIIRS]:::s
    CPC[CPC RONI / PSL DMI]:::s
  end
  subgraph Batch[GitHub Actions cron + Colab]
    ING[ingest/*.py] --> FEAT[features/build_grid.py]
    FEAT --> A[Model A<br/>rain·wind·flood]
    EE --> B[Model B<br/>S1 change]
    FEAT --> C[Model C<br/>exposure]
    CPC --> D[Model D<br/>ENSO risk]
    A & B & C & D --> PUB[publish/export.py]
  end
  Sources --> ING
  PUB --> STORE[(GitHub repo /public/data<br/>+ HF Datasets for big files)]
  STORE --> WEB[Next.js static export<br/>Vercel / GitHub Pages]
  WEB --> U[Browser: MapLibre]
  STORE -. optional .-> API[FastAPI on HF Spaces<br/>/district /grid]
  classDef s fill:#eef,stroke:#88a
```

## 2. Components
| Layer | Tool (free) | Job |
|---|---|---|
| Ingestion | Python + `requests`, `pdfplumber`, `bs4` | Pull IBTrACS, RONI/DMI, Open-Meteo, scrape RSMC bulletins |
| Raster processing | **Google Earth Engine** (non-commercial) | IMERG sums, S1 flood masks, zonal stats → export small tables |
| Feature store | Parquet files (`data/processed/`) | One row = (storm_id, issue_time, lead_h, cell_id) |
| Training | Colab / Kaggle notebooks | LightGBM, sklearn, statsmodels; PyTorch only for U-Net |
| Model registry | `models/*.txt` (LightGBM) + `models/card_*.md` | Versioned in Git (small) |
| Scheduler | **GitHub Actions** cron | `0 */6 * * *` during active storm, daily otherwise |
| Storage | Git repo (≤ 50 MB/file) + **Hugging Face Datasets** for large Parquet/GeoTIFF | Free, versioned |
| Frontend | **Next.js (static export) + MapLibre GL + OpenFreeMap tiles** | Map, panels, charts |
| Hosting | **Vercel Hobby** or **GitHub Pages** | Static |
| Optional API | **FastAPI on Hugging Face Spaces** (CPU basic) | Ad-hoc queries; not required for MVP |
| Optional DB | **Supabase free** (Postgres + PostGIS) | Only if API needs spatial queries |

> Free-tier quotas change — check each provider's current limits before relying on them.

## 3. Data flow per run (every 6 h during storm)
1. `ingest/imd_bulletins.py` → latest position, grade, forecast track points → `track_latest.json`
2. `ingest/openmeteo.py` → hourly rain/gust for every AOI cell centroid (batched) → `nwp_{issue}.parquet`
3. `features/build_grid.py` → join track + NWP + static layers → `features_{issue}.parquet`
4. `models/predict.py` → Model A probabilities per cell × lead → `grid_{issue}.parquet`
5. `models/exposure.py` → aggregate to ADM2 with population weights → `districts_{issue}.geojson`
6. `publish/export.py` → PMTiles for grid layers + small JSON index → commit to `public/data/`
7. Vercel redeploys on push (or Pages action).

Post-storm (once): Earth Engine S1 flood export → `flood_{storm}.pmtiles`; IMERG observed totals → `verify_{storm}.json`.

## 4. Repo layout
```
cyclonescope/
├─ data/                 # seed CSVs (committed) + raw/ processed/ (gitignored)
├─ scripts/              # collect_data.py, gee_export.py
├─ pipeline/
│  ├─ ingest/            # imd_bulletins.py, openmeteo.py, ibtracs.py, climate.py
│  ├─ features/          # grid.py, holland_wind.py, build_grid.py
│  ├─ models/            # train_rain.py, train_flood.py, enso_glm.py, predict.py, exposure.py
│  └─ publish/           # export.py (GeoJSON, PMTiles, JSON index)
├─ notebooks/            # 01_eda, 02_train_A, 03_flood_B, 04_enso_D
├─ web/                  # Next.js app (see FRONTEND.md)
├─ api/                  # optional FastAPI
├─ .github/workflows/    # ingest.yml, train.yml (manual), deploy.yml
└─ docs/                 # PRD, ARCHITECTURE, FRONTEND, ML, WORKFLOW
```

## 5. Data contracts
**Grid cell id:** `c_{lat*10:int}_{lon*10:int}` e.g. `c_167_822` = 16.7 °N, 82.2 °E (0.1° centre).

`grid_{issue}.parquet`
| col | type | note |
|---|---|---|
| cell_id | str | |
| issue_time | ts (UTC) | |
| lead_h | int | 24/48/72 |
| p_heavy / p_vheavy / p_xheavy | float | P(24 h rain ≥ 64.5 / 115.6 / 204.5 mm) |
| gust_kmph_p50 / p90 | float | |
| p_flood | float | |
| model_ver | str | |

`districts_{issue}.geojson` properties: `adm2_id, name, state, p_vheavy_max, p_flood_mean, pop_exposed_vheavy, pop_total, imd_warning, rank`.

`track_latest.json`: `{storm, grade, issue_time, obs:[{t,lat,lon,wind}], fcst:[{t,lat,lon,wind,cone_km}]}`.

## 6. Optional API (FastAPI)
| Method | Path | Returns |
|---|---|---|
| GET | `/v1/storms` | list of storms with data |
| GET | `/v1/storms/{id}/districts?lead=24` | district table |
| GET | `/v1/storms/{id}/cell/{cell_id}` | full time series for a cell |
| GET | `/v1/climate/now` | RONI, DMI, model D risk |
Read-only, cached; reads the same Parquet files via DuckDB.

## 7. Non-functional
- **Reliability:** each ingest step writes atomically; failure keeps last good publish; dashboard shows "data as of".
- **Provenance:** every published file carries `sources[]`, `issue_time`, `model_ver`.
- **Ethics/licensing:** IMD attribution; Copernicus/NASA/NOAA attribution in footer; Open-Meteo non-commercial only; no third-party news images.
- **Security:** no secrets in repo; EE service-account key as GitHub Actions secret.
