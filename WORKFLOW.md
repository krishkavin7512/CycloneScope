# WORKFLOW — CycloneScope India (step by step)

## 0. One-time setup (Day 0, ~2 h)
```bash
git init cyclonescope && cd cyclonescope
python -m venv .venv && source .venv/bin/activate
pip install pandas pyarrow requests beautifulsoup4 pdfplumber geopandas rasterio \
            xarray lightgbm scikit-learn statsmodels optuna shap earthengine-api geemap duckdb
earthengine authenticate          # register free non-commercial Cloud project for EE
npx create-next-app@latest web --ts --tailwind --app
```
Accounts (all free): GitHub · Google Earth Engine · NASA Earthdata · Copernicus (CDS + Data Space) · Hugging Face · Vercel.
Parallel: email IMD nodal officer for API IP-whitelisting (see data/SOURCES.md S25).

`.gitignore`: `data/raw/ data/processed/ *.tif *.nc .venv/ web/node_modules/`

## 1. Pipeline at a glance
```mermaid
flowchart TD
  A[1 Collect] --> B[2 Clean & label]
  B --> C[3 Build grid features]
  C --> D[4 Train + CV]
  D --> E{Beats baseline?}
  E -- no --> C
  E -- yes --> F[5 Hold-out: Montha 2025]
  F --> G[6 Freeze model + card]
  G --> H[7 Live run: Arnab 2026]
  H --> I[8 Publish static files]
  I --> J[9 Frontend deploy]
  H --> K[10 Post-storm verify]
  K --> D
```

## 2. Phase plan (4 weeks)

### Week 1 — Data + Arnab dashboard (rules only)
| Day | Task | Output | Done when |
|---|---|---|---|
| 1 | `python scripts/collect_data.py all` | `data/raw/ibtracs_ni.parquet`, `roni.csv`, `dmi.csv`, Open-Meteo | Files load in pandas |
| 1 | Scrape RSMC bulletins for Arnab: `python scripts/collect_data.py bulletins <RSMC archive URL>` | `bulletins_parsed.csv` | Positions match `data/arnab_2026_timeline.csv` |
| 2 | `python scripts/gee_export.py static` | DEM, GHSL pop, JRC water (Drive) | GeoTIFFs open in QGIS |
| 2 | Download geoBoundaries ADM2 India; clip to AOI; simplify | `districts_aoi.geojson` | < 1 MB |
| 3 | `pipeline/features/grid.py` — 0.1° cells, static features | `cells.parquet` | ~15k rows |
| 3 | `gee_export.py rain 2026-10-26 2026-10-31` | IMERG daily for Arnab | |
| 4 | Rules baseline: p = f(distance to forecast track, Vmax) | `grid_rules.parquet` | |
| 5 | Exposure + district aggregation | `districts_arnab.geojson` | Pop sums check |
| 5–7 | Frontend MVP: map, track, district choropleth, table, banner | Vercel URL | Works on phone |

### Week 2 — Model A
| Task | Output |
|---|---|
| Storm list 2000–2025 (BB, ≥ DD, ≤ 300 km from coast) | `storms.csv` (~40–60) |
| IMERG targets per storm via EE (loop `rain`) → zonal to cells | `targets_rain.parquet` |
| ERA5 perfect-prog NWP features + Holland wind | `features_train.parquet` |
| Baselines (rule, raw NWP) + LightGBM GroupKFold | `notebooks/02_train_A.ipynb`, CV table |
| Track-error injection experiment | ablation row in CV table |
| Calibrate (isotonic) + SHAP review | `models/rain_vheavy_v1.txt`, card |

### Week 3 — Model B (flood) + verification
| Task | Output |
|---|---|
| S1 flood for Arnab: `gee_export.py flood 2026-10-14 2026-10-26 2026-10-28 2026-11-02` | `s1_flood_2026-10-28.tif` |
| Validate thresholds on Sen1Floods11 chips | IoU report |
| S1 flood labels for 2015–2025 storms → train A3 | `models/flood_v1.txt` |
| Montha 2025 hold-out: district rank vs reported damage | `verify_montha.json` |
| Arnab verify page (after IMERG Final / SDMA reports arrive) | `/storm/arnab-2026/verify` |

### Week 4 — Model D + polish
| Task | Output |
|---|---|
| OND counts 1951–2025 from IBTrACS + RONI/DMI | `seasons.csv` |
| Poisson/NegBin GLM + bootstrap CI | `notebooks/04_enso_D.ipynb`, `climate/now.json` |
| Update after CPC 12 Nov 2026 release | refreshed RONI |
| Hindi strings, accessibility pass, docs, demo video | release v0.1 |

## 3. Live-storm runbook (every 6 h)
`.github/workflows/ingest.yml`
```yaml
on:
  schedule: [{ cron: "15 */6 * * *" }]   # ~45 min after IMD 00/06/12/18 UTC cycles
  workflow_dispatch:
jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -r requirements.txt
      - run: python pipeline/ingest/imd_bulletins.py && python pipeline/ingest/openmeteo.py
      - run: python pipeline/features/build_grid.py --issue latest
      - run: python pipeline/models/predict.py --issue latest
      - run: python pipeline/publish/export.py --issue latest
      - run: |
          git config user.name bot && git config user.email bot@users.noreply.github.com
          git add web/public/data && git commit -m "data: $(date -u +%FT%H)" || echo "no change"
          git push
```
Checklist each run:
- [ ] Bulletin parsed? (grade, lat/lon present) — else keep last good, flag "stale"
- [ ] Track position jump < 150 km vs previous — else hold for manual check
- [ ] Probabilities in [0,1], no all-zero layer
- [ ] "Data as of" updated on site

## 4. Post-storm workflow (once, T+3 to T+14 days)
1. Pull IMERG **Final** (replaces Early/Late) → observed 24 h totals.
2. S1 post-event scenes → flood mask.
3. Collect SDMA damage reports → update `data/arnab_2026_impacts.csv` (tier A rows replace B).
4. Compute verification (Brier, AUC-PR, CSI, IoU, district hit-rate) with the **frozen** model.
5. Publish `/verify`; write lessons in model card.
6. Only now add Arnab to the *training* set for v2 (and pick a new prospective test storm).

## 5. Git & review workflow
- Branches: `main` (deployable) · `feat/*` · `data/*` (bot commits only).
- PR checklist: notebook re-runs top-to-bottom · CV table updated · model card updated · no files > 50 MB.
- Tag releases `v0.1-arnab`, `v0.2-flood`…

## 6. Definition of done (MVP)
- [ ] Arnab dashboard live on free hosting, mobile OK
- [ ] Model A beats raw NWP on hold-out (or documented that it doesn't)
- [ ] Montha 2025 hold-out report published
- [ ] Arnab S1 flood layer + verify page
- [ ] Climate panel with CI
- [ ] All sources + licences on `/data`; disclaimer on every page
