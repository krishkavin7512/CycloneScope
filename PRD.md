# PRD — CycloneScope India (Free Version)

**Owner:** Kavin Krish · **Version:** 0.1 · **Date:** 29 Oct 2026 · **Status:** Draft

## 1. Problem
When a Bay of Bengal cyclone lands (e.g. **Arnab, 28 Oct 2026, near Yanam**), IMD tells *where* it crosses and *which districts* are warned. What is missing for students, researchers and NGOs is one place that shows, per district: **how bad the rain/wind/flood will be (probability), who is exposed, what actually changed on the ground (satellite), and how good the forecast was afterwards.**

## 2. Users
| User | Need |
|---|---|
| Researcher / student | Reproducible dataset + models for cyclone impact |
| NGO / volunteer coordinator | District list ranked by expected impact + exposed population |
| Journalist / public | Clear map, before/after flood view, plain-language summary |

## 3. Goals (MVP)
1. District-level **probability of heavy / very heavy / extremely heavy rain** (IMD thresholds) for next 24/48/72 h.
2. **Wind hazard** and **flood probability** layers on a 0.1° grid over the east-coast AOI.
3. **Exposure**: population inside each hazard band, per district.
4. **Observed change**: Sentinel-1 flood extent before vs after landfall.
5. **Verification page**: forecast vs observed (IMERG rain, S1 flood) after each storm.
6. **Climate context**: current RONI/IOD + historical seasonal-risk stats (Model D).

## 4. Non-goals
- ❌ Own cyclone track/intensity forecast (IMD's job — we consume it)
- ❌ Official warnings, evacuation advice, building-level damage claims
- ❌ All-India coverage, real-time (<1 h) updates, mobile app
- ❌ Attributing a single storm to El Niño

## 5. Scope — free tier constraints
| Constraint | Decision |
|---|---|
| ₹0 budget | Only free/open data + free hosting (see ARCHITECTURE.md) |
| Compute | Colab/Kaggle notebooks + GitHub Actions; Earth Engine does raster heavy lifting |
| Area | AOI 10–27 °N, 76–90 °E |
| Resolution | 0.1° grid (~11 km); district (ADM2) summaries |
| Update cadence | Every 6 h during an active storm, daily otherwise |
| IMD API | Not available without whitelisting → scrape public bulletins, apply in parallel |

## 6. Features & priority
| ID | Feature | P | Acceptance |
|---|---|---|---|
| F1 | Storm track (obs + forecast cone) on map | P0 | Matches latest IMD bulletin position within 0.1° |
| F2 | District rain-exceedance probabilities | P0 | Calibrated: reliability curve within ±10% on held-out storms |
| F3 | Hazard layers (rain, wind, flood) w/ time slider | P0 | 24/48/72 h toggles |
| F4 | Exposure table per district | P0 | Pop counts sum to GHSL total ±1% |
| F5 | Sentinel-1 before/after flood view | P1 | IoU ≥ 0.5 vs reference maps on Sen1Floods11 test |
| F6 | Verification page | P1 | Auto-built within 72 h after storm dissipates |
| F7 | Climate context panel | P2 | Shows RONI, DMI, model D risk with 90% CI |
| F8 | Downloadable data (CSV/GeoJSON) | P1 | Every map layer downloadable |
| F9 | Hindi + English UI | P2 | |

## 7. Success metrics
| Metric | Target (MVP) |
|---|---|
| Rain ≥115.6 mm/24 h: AUC-PR | Beat raw NWP baseline by ≥ 10% relative |
| Brier skill score vs climatology | > 0.15 at 24 h lead |
| Flood IoU (S1 baseline) | ≥ 0.5 |
| Held-out storm (Montha 2025) district hit-rate | ≥ 70% of districts with reported damage ranked top-third |
| Page load (4G mobile) | < 3 s, < 2 MB first load |
| Cost | ₹0 / month |

## 8. Data (see data/SOURCES.md)
IBTrACS (NI), IMD/RSMC bulletins, GPM IMERG, ERA5/ERA5-Land, Sentinel-1/2, JRC water, Copernicus DEM, GHSL, VIIRS Black Marble, CPC RONI, IOD DMI, Open-Meteo, geoBoundaries ADM2.
Seed data already collected for **Arnab 2026**, analog **Montha 2025**, and climate context (`data/*.csv`).

## 9. Risks
| Risk | Mitigation |
|---|---|
| Few storms → overfitting | Storm-grouped CV, simple models, report CIs |
| Perfect-prog gap (trained on analyses, run on forecasts) | Add forecast-error noise in training; test with TIGGE/Open-Meteo historical forecasts |
| Mislabelled news data (Sept "Arnab" confusion) | Date filter, source tier, manual review |
| Users mistake it for official warning | Persistent banner: "Research tool — follow IMD & SDMA" |
| Free-tier limits change | Static-first design; every service swappable |

## 10. Milestones
| Week | Deliverable |
|---|---|
| 1 | Data pipeline + Arnab dashboard (F1, F4, rules baseline) |
| 2 | Model A rain + wind trained, CV report |
| 3 | Model B flood (S1) + verification for Arnab |
| 4 | Model D + climate panel, docs, demo |

## 11. Disclaimer (shown in-app)
"CycloneScope is a research & decision-support prototype. It is **not** an official warning. Follow IMD, NDMA and your State Disaster Management Authority."
