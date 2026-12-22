<div align="center">

# 🌀 CycloneScope India

### The warning says *where* it lands. *This asks what happens next.*

**A free-tier cyclone impact model for India's east coast: rain, wind, flood and exposure, district by district, then checked against what really happened.**<br>
Case study: Very Severe Cyclonic Storm **Arnab**, which made landfall near Yanam on 28 October 2026.

### 🌐 **[cyclonescope.vercel.app](https://cyclonescope.vercel.app)**

[![Website](https://img.shields.io/badge/Website-live-9adfff?style=for-the-badge&logo=vercel&logoColor=black)](https://cyclonescope.vercel.app)
![Status](https://img.shields.io/badge/Models-not_trained_yet-f59e0b?style=for-the-badge)
![Python](https://img.shields.io/badge/Pipeline-Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![LightGBM](https://img.shields.io/badge/Planned-LightGBM_+_GLMs-2563eb?style=for-the-badge)
![Cost](https://img.shields.io/badge/Budget-₹0_a_month-22c55e?style=for-the-badge)

<a href="https://cyclonescope.vercel.app"><img src="docs/screenshots/hero.jpg" alt="The CycloneScope website, with every storm track in the Bay of Bengal since 1842" width="92%"></a>

[The idea](#idea) · [The website](#website) · [Where it stands](#status) · [The four models](#models) · [What was corrected](#corrections) · [Seed data](#data) · [Documents](#docs) · [Run it](#run)

</div>

> ⚠️ **A research prototype, not a warning service.** Follow IMD, NDMA and your State Disaster Management Authority.

---

## 📌 At a glance

| 🗺️ Area | 📐 Grid | 🌧️ Rain levels | ⏱️ Lead times | 🧮 Models planned | 📄 Seed tables |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **10–27 °N, 76–90 °E** | **0.1°** (~11 km) | **64.5 / 115.6 / 204.5 mm** | **24, 48, 72 h** | **4** | **5** |

---

<a id="idea"></a>
## 💡 The idea

When a Bay of Bengal cyclone comes ashore, IMD says where it crosses and which districts are warned. What is missing is one place that shows, per district, **how bad the rain, wind and flooding are likely to be, who is exposed, what changed on the ground, and how good the forecast turned out to be**.

The project does not forecast the track. That is IMD's job, and this uses it as an input.

---

<a id="website"></a>
## 🌐 The website

**[cyclonescope.vercel.app](https://cyclonescope.vercel.app)** follows Arnab hour by hour and shows what each district was told, who lived there and what was reported afterwards. It looks back at what happened. **It makes no predictions.**

<div align="center">
<img src="docs/screenshots/map.jpg" alt="Map of Arnab's track over the warned districts, with a time slider" width="92%">
</div>

| Section | What you can do there |
|---|---|
| **The storm** | Play the three days or drag the slider. Switch the map between warnings, population and distance. Tap a district for its details |
| **Who was there** | Sort and filter all 48 warned districts, and download the table |
| **The damage** | See how the reported figures changed as the counts came in |
| **A year apart** | Compare Arnab with Montha, which crossed the same coast in October 2025 |
| **Checking the bulletins** | IMD's published distances next to the ones measured from the recorded track |
| **Every cyclone since 1990** | Year by year, month by month, and the ones that passed near Yanam |
| **El Niño** | What 36 seasons say about it, and how little that proves |

### What the data shows

| Finding | Figure |
|---|---|
| People living where winds reached gale force (63 km/h) | **20.7 million**, 2020 population on the US track data |
| People in the 7 districts found under an IMD red warning | **9.5 million** |
| Crop damage reported in Andhra Pradesh | **70,900 ha** on 28 October, then 224,000, then **351,055 ha** by 10 November |
| Deaths reported in Andhra Pradesh | **0** before dawn on landfall day, **7** by the next night. No final toll was found |
| Cyclones in the Bay, 1990 to 2025 | **100**, with 33 in November and 20 in October |
| Cyclones per extra degree of El Niño, October to December | About **14% fewer**, but the likely range (30% fewer to 3% more) includes no effect |

| How the damage count grew | The same coast, a year apart |
|:---:|:---:|
| <img src="docs/screenshots/damage.jpg" alt="Damaged crops by report date and by district" width="420"> | <img src="docs/screenshots/montha.jpg" alt="Montha and Arnab tracks near Narsapur" width="420"> |
| **100 cyclones in 36 years** | **On a phone** |
| <img src="docs/screenshots/history.jpg" alt="Cyclones per year by strength" width="420"> | <img src="docs/screenshots/phone.jpg" alt="The website on a phone" width="190"> |

<details>
<summary><b>How it's built</b></summary>

<br>

It is plain HTML, CSS and JavaScript in [`web/`](web), with no framework, map service or build step. [`pipeline/build_site.py`](pipeline/build_site.py) turns the raw downloads and the seed tables into small JSON files, and the page draws the map and charts itself. Vercel publishes `web/` on every push.

[`FRONTEND.md`](FRONTEND.md) plans a Next.js and MapLibre app. That suits live forecasts. For one past storm, a static page loads faster and costs nothing to run.

</details>

---

<a id="status"></a>
## 🚧 Where it stands

| Part | State |
|---|---|
| Product, architecture, model and frontend specs | ✅ Written |
| Seed data for Arnab 2026, Montha 2025 and the season's climate | ✅ Collected, with sources |
| Fetchers for storm tracks, climate indices and weather | ✅ Written, in [`pipeline/ingest/`](pipeline/ingest) |
| Feature grid, training, validation | ⬜ Not started |
| Website for Arnab | ✅ [Live](https://cyclonescope.vercel.app). It shows recorded data only |
| Forecast layers on the map | ⬜ Waiting for the models |

**No model has been trained yet**, so there are no results to report. The targets in the PRD are goals, not measurements.

---

<a id="models"></a>
## 🧮 The four models

```mermaid
flowchart LR
    T["IMD track + IBTrACS"] --> A
    W["Open-Meteo, ERA5, IMERG"] --> A["A · Hazard<br/>rain, wind, flood"]
    S["Sentinel-1 radar"] --> B["B · Observed flood"]
    P["Population"] --> C["C · Exposure"]
    A --> C
    N["RONI, Indian Ocean Dipole"] --> D["D · Seasonal risk"]
    A & B & C & D --> O["Static files → map"]
```

| | Question | Planned method | Why not something fancier |
|:---:|---|---|---|
| **A** | How likely is heavy, very heavy or extremely heavy rain? | LightGBM, one per threshold, then calibrated | About 40 storms: deep networks would overfit |
| **B** | Where did it actually flood? | Radar change detection with an Otsu threshold | An explainable baseline first; U-Net only once there are labels |
| **C** | Who was in the way? | Population overlaid on hazard bands | It isn't a machine-learning problem |
| **D** | Does El Niño change the season's risk? | Poisson or negative-binomial GLM with bootstrap intervals | Only about 75 seasons |

Validation is split **by storm**, so cells from one storm never sit on both sides. **Montha (2025)**, which hit the same coast a year earlier, is held out, and Arnab is never trained on. If LightGBM can't beat the raw weather forecast, the plan is to ship the calibrated forecast and say so.

---

<a id="corrections"></a>
## 🔎 What was corrected first

The project began from an AI-written draft, so step one was checking it. [`00_CORRECTIONS.md`](00_CORRECTIONS.md) lists every fix. Some that matter:

- **Two storms were being mixed up.** The deep depression of 23–24 September 2026 was widely called "Cyclone Arnab", but IMD never named it. Only reports from 25 October onwards are used.
- **The landfall numbers had changed.** The final bulletin said 125–135 km/h gusting to 150, with a surge of 1.5–2.5 m, higher than the early figures.
- **ERA5 is about 28 km, not 10 km**, and free satellite rain starts in 2000, not "several decades" ago.

---

<a id="data"></a>
## 🗂️ Seed data

| File | What's in it |
|---|---|
| [`arnab_2026_timeline.csv`](data/arnab_2026_timeline.csv) | Stage, intensity, position, wind and surge, with a confidence note |
| [`arnab_2026_district_warnings.csv`](data/arnab_2026_district_warnings.csv) | Warnings by state, district and date |
| [`arnab_2026_impacts.csv`](data/arnab_2026_impacts.csv) | Evacuations, camps and reported damage |
| [`analog_montha_2025.csv`](data/analog_montha_2025.csv) | The storm that hit the same coast a year before |
| [`climate_context_2026.csv`](data/climate_context_2026.csv) | El Niño and seasonal outlook |

Every row has a source ID explained in [`SOURCES.md`](data/SOURCES.md), graded A (official), B (major outlet) or C (secondary). **B and C rows are provisional** until IMD's best track and the state damage reports are out.

The damage tables were last updated on 22 December 2026. The first version recorded no deaths, which was true only for the first hours. That row is kept and marked as superseded.

---

<a id="docs"></a>
## 📚 Documents

| Read | For |
|---|---|
| [`PRD.md`](PRD.md) | Who it is for, features and success targets |
| [`ARCHITECTURE.md`](ARCHITECTURE.md) | Static-first design, free services and data contracts |
| [`ML_IMPLEMENTATION.md`](ML_IMPLEMENTATION.md) | Datasets, features, algorithm choices and validation |
| [`FRONTEND.md`](FRONTEND.md) | The Next.js and MapLibre interface |
| [`WORKFLOW.md`](WORKFLOW.md) | The four-week plan and the live-storm runbook. **Start here** |

---

<a id="run"></a>
## ▶️ Run it

```bash
git clone https://github.com/krishkavin7512/CycloneScope.git
cd CycloneScope
python -m venv .venv
.venv/Scripts/activate          # on macOS or Linux: source .venv/bin/activate
pip install pandas pyarrow requests beautifulsoup4 pdfplumber geopandas rasterio
python scripts/collect_data.py  # downloads storm tracks, climate indices and forecasts
```

### Rebuild the website's data

```bash
pip install numpy shapely tifffile imagecodecs
python -X utf8 -m pipeline.build_site --fetch   # downloads what's missing, then writes web/data/ (about 2 minutes)
python -m http.server 8011 --directory web      # open http://localhost:8011
```

`data/raw/` (about 70 MB of tracks, population and boundaries) is downloaded, not committed.
