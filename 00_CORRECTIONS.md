# 00 — ChatGPT Draft: Audit & Corrections

Verified on **29 Oct 2026** against IMD/RSMC-linked reporting, Reuters, and NOAA CPC. Every fix below is carried into the other docs.

## A. Factual errors

| # | ChatGPT said | Correct (verified) | Why it matters |
|---|---|---|---|
| 1 | Arnab weakened to a **deep depression by evening of 28 Oct** | IMD forecast: weaken to **Cyclonic Storm by evening 28 Oct → Deep Depression by morning 29 Oct** → depression / well-marked low while moving north | Wrong intensity timeline = wrong labels for post-landfall hours |
| 2 | Landfall winds implied 115–125 kmph | Early bulletins said 115–125 gusting 140; **final landfall bulletin revised to 125–135 gusting 150 kmph**. Storm surge also revised **1–1.5 m → 1.5–2.5 m** | Always store the *latest issued* value + issue time, never mix versions |
| 3 | (Not mentioned) | **The 23–24 Sep 2026 deep depression (landfall near Kalingapatnam) was NOT Arnab.** Media/social called it "Cyclone Arnab" but IMD never named it — it never reached CS intensity. Real Arnab = Bay of Bengal's **first cyclonic storm of 2026**, named ~26 Oct | Scraped news for "Cyclone Arnab" mixes two events → must filter by date (≥ 25 Oct) |
| 4 | "WMO outlook: below-normal Oct–Dec rain over central & southern peninsula" | Uncited. **IMD's official OND 2026 outlook: south peninsular rainfall most likely *normal* (88–112% of LPA; LPA ≈ 334.1 mm).** NE monsoon onset 15 Oct 2026 | Use the national agency's outlook as the primary source |
| 5 | NOAA ENSO numbers | ✅ Correct (8 Oct 2026: Niño-3.4 +2.1 °C; >83% strong-to-very-strong through JFM 2027). **Missing:** CPC now uses **RONI** as its primary index; 83% chance of a *historic* event (RONI ≥ +2.5 °C) in OND. Next update **12 Nov 2026** | Use RONI, not ONI, as the main feature |
| 6 | NASA Earth Observatory "arnab-strikes-india" link | Could not be verified — treat as **possibly fabricated**. Removed | |
| 7 | Links with `?utm_source=chatgpt.com`, "Mausam +1", "Reuters" with no URL | Tracking junk / dangling citations. Replaced with real source list in `data/SOURCES.md` | |
| 8 | Embedded images from `images.openai.com` (EL PAÍS, Fani etc.) | Third-party copyrighted images on a temporary CDN — will break & can't be reused. Removed | |
| 9 | "IMD district warnings API" as a plain data source | IMD APIs need **IP whitelisting / approval from IMD nodal officer**. Not freely open → free version scrapes public bulletin pages/PDFs instead, and applies for API access in parallel | |
| 10 | ERA5 used at "~10 km grid" | ERA5 is **0.25° (~28 km)**. 0.1° needs **ERA5-Land** (land only) or IMERG (0.1°). Grid must match the coarsest honest input | |
| 11 | "Several decades" of training data for rain model | **IMERG starts June 2000; Sentinel-1 from 2014** (1B lost Dec 2021, 1C since 2025). Rain model = 2000+, flood labels = 2015+ | Realistic dataset size |

## B. Design errors

| # | Problem in draft | Fix |
|---|---|---|
| D1 | Says "use only features available at forecast issue time" but gives **no free source of historical forecasts** | Two-mode training: **perfect-prog** (train on best-track + reanalysis), infer on IMD forecast track + NWP. Optional upgrade: ECMWF **TIGGE** archive (free research access, 2006+) or Open-Meteo Historical Forecast API (recent years only) |
| D2 | India-wide 10 km grid | **Free-tier AOI only:** east coast box 10–27 °N, 76–90 °E (AP, Odisha, Telangana, Chhattisgarh, Jharkhand, WB, TN) at 0.1° |
| D3 | Missed the best test case | **Cyclone Montha (Oct 2025)** crossed the same coast (near Narsapur/Kakinada) on the same date one year earlier, with published damage numbers → ideal held-out analog |
| D4 | ENSO model with GAMs | Only ~75 seasons (1951–2025) and ~1 Bay severe cyclone/season → GAMs overfit. Use **Poisson/NegBin GLM + bootstrap CIs**; GAM only if it wins in CV |
| D5 | Implies El Niño explains Arnab | Media line "season turbocharged by El Niño" is a claim, not evidence. Single-storm attribution is out of scope; Model D answers *seasonal* risk only |
| D6 | Next.js + FastAPI + PostGIS + object storage for an MVP | Free version is **static-first**: pipeline writes GeoJSON/Parquet/PMTiles → static site. API is optional |
| D7 | Damage model on "verified reports" | Labels exist at **district level only, n ≈ tens–hundreds** → regularised logistic/ordinal models, not GBMs |
| D8 | No mention of IMD rain categories | Targets aligned to IMD 24 h thresholds: heavy 64.5–115.5 mm, very heavy 115.6–204.4 mm, extremely heavy ≥ 204.5 mm |

## C. What ChatGPT got right (kept)
- 4-module split (hazard / change detection / exposure / climate) ✅
- Don't build your own track model; use IMD track as input ✅
- Storm-wise splits, no grid-cell leakage ✅
- Sentinel-1 SAR for flood under cloud; night lights as weak proxy ✅
- Decision-support only, not a replacement for IMD/SDMA ✅
