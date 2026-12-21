# ML IMPLEMENTATION & ALGORITHM SELECTION

## 0. TL;DR — final picks
| Module | Task | **Chosen** | Baseline to beat | Why not fancier |
|---|---|---|---|---|
| A1 | P(24 h rain ≥ IMD threshold) per cell | **LightGBM classifier** (one per threshold, monotone constraints) + isotonic calibration | Raw NWP (Open-Meteo) exceedance; distance-to-track rule | Tabular, ~10⁶ rows but only ~40 storms → GBM w/ strong regularisation; deep nets overfit |
| A2 | Wind gust p50/p90 | **Holland (1980) parametric wind** + **LightGBM quantile residual** | Holland alone | Physics gives shape; ML fixes land friction/terrain |
| A3 | P(flood) per cell | **LightGBM** on accumulated rain + terrain (HAND/elev/slope) + river distance; label = S1 flood fraction | Rain-only threshold | Labels only 2015+ |
| B | Flood extent from SAR | **S1 VV change-detection + Otsu** (masks: JRC perm water, slope) → later **U-Net (ResNet-34)** fine-tuned on Sen1Floods11 | — | Rule baseline is explainable; U-Net only after labels |
| C | Exposure | **Deterministic overlay** (GHSL pop × hazard band) | — | Not an ML problem |
| C+ | District damage class | **L2 logistic / ordinal logit** | Exposure rank | n ≈ 100s districts → GBM overfits |
| D | Seasonal cyclone risk vs ENSO | **Poisson / Negative-Binomial GLM** + bootstrap CI; **logistic** for P(≥1 VSCS) | Climatology mean | 75 seasons → GLM only; GAM if CV says so |

## 1. Dataset construction
### 1.1 Storm list
- IBTrACS NI, `SUBBASIN == BB`, seasons **2000–2025**, reached ≥ Deep Depression and came within 300 km of Indian coast → expect **~40–60 storms**.
- Hold-out: **Montha 2025** (analog to Arnab) + all 2024–2025 storms = test. **Arnab 2026** = prospective test (never trained on).

### 1.2 Grid & samples
- 0.1° cells inside AOI (10–27 °N, 76–90 °E), land + 50 km coastal buffer → ~15k cells.
- For each storm, issue times every 6 h from genesis to dissipation; leads 24/48/72 h; keep cells within **800 km** of track → sample row = (storm, issue, lead, cell).
- Expect ~1–3 M rows. Fine for LightGBM on Colab CPU.

### 1.3 Targets
| Target | Source | Definition |
|---|---|---|
| `y_heavy`, `y_vheavy`, `y_xheavy` | IMERG V07 (Final; Late for live) | 24 h sum ending at issue+lead ≥ 64.5 / 115.6 / 204.5 mm |
| `y_gust` | ERA5 `fg10` (instantaneous 10 m gust) | max in window. ⚠ ERA5 underestimates TC peak winds → also validate vs IMD reported landfall winds |
| `y_flood` | Model B mask (S1) | fraction of cell newly flooded within 5 days of landfall |

### 1.4 Features (only what exists at issue time)
| Group | Features |
|---|---|
| Storm | lat, lon, IMD grade/Vmax, ΔP, translation speed & direction, Δintensity last 12 h, hours to/since landfall |
| Geometry | distance cell→track (now, at lead), cross/along-track position (left/right of motion), bearing |
| Parametric | Holland wind at cell, Rmax (Knaff/Willoughby climatology), radial rain climatology (R-CLIPER-style) |
| NWP | forecast rain & gust at cell for the window (Open-Meteo live; ERA5 for perfect-prog training) |
| Antecedent | IMERG 3-day & 7-day sums before issue |
| Static | elevation, slope, HAND, distance to coast/river, land cover, JRC water occurrence |
| Season | day-of-year sin/cos, RONI, DMI (expected low importance for A) |

### 1.5 The perfect-prog problem (fix ChatGPT missed)
Historical *forecasts* are not freely archived for 2000–2021. Plan:
1. **Train perfect-prog**: storm features from best track at the *valid* time, NWP features from ERA5.
2. **Inject realistic error**: jitter track positions by IMD's published mean track error per lead (~70/110/160 km order at 24/48/72 h — verify against IMD verification reports) and intensity ±10 kt.
3. **Validate operationally** on 2022–2025 using Open-Meteo Historical Forecast API / ECMWF TIGGE ensembles.
4. Report both scores. If operational skill << perfect-prog skill, ship the operational-trained model only.

## 2. Algorithm comparison (A1 rain — the core model)
Scored with **GroupKFold by storm (k = 5)** on 2000–2023, metric = AUC-PR & Brier for `y_vheavy`. Run this table yourself in `notebooks/02_train_A.ipynb`; expected ordering from similar studies:

| Candidate | Pros | Cons | Expected |
|---|---|---|---|
| Distance-to-track rule | Zero training, explainable | No terrain, no asymmetry | Baseline |
| Raw NWP exceedance | Physics, free | Biased in TC cores, coarse | Strong baseline |
| Logistic regression | Calibrated, fast | Needs manual interactions | Good floor |
| Random Forest | Robust | Poor calibration, big model | ≈ LGBM, worse Brier |
| **LightGBM** | Fast, handles NaN, monotone constraints, quantile loss | Needs tuning, can overfit few storms | **Best trade-off** |
| XGBoost / CatBoost | Similar accuracy | Slower (XGB), CatBoost heavier | Tie — keep as ablation |
| MLP | Smooth | Needs more data, calibration | Worse |
| ConvLSTM / U-Net on fields | Spatial context | ~50 storms ≪ needed; GPU | Overfits — out of scope |

**Decision rule:** pick the simplest model within 1 SE of best AUC-PR, then require Brier skill > 0 vs NWP baseline on hold-out. If LightGBM doesn't beat raw NWP, ship NWP + calibration (isotonic) — honest result.

### LightGBM settings (start)
```python
params = dict(objective="binary", learning_rate=0.03, num_leaves=31,
              min_data_in_leaf=500, feature_fraction=0.7, bagging_fraction=0.7,
              bagging_freq=1, lambda_l2=5.0, max_bin=127,
              monotone_constraints=mono)  # +1 for NWP rain, Vmax, antecedent; -1 for distance
# class imbalance: use scale_pos_weight ≈ neg/pos, then recalibrate with isotonic on OOF preds
```
Tune 30 trials with Optuna inside GroupKFold; early stopping on the inner fold.

## 3. Module details
### A2 — Holland wind
$$ V(r)=\sqrt{\tfrac{B}{\rho}\left(\tfrac{R_{max}}{r}\right)^{B}\Delta P\,e^{-(R_{max}/r)^{B}}+\left(\tfrac{rf}{2}\right)^2}-\tfrac{rf}{2} $$
- ΔP from IMD/IBTrACS pressure; B ∈ [1, 2.5] from Vmax–ΔP fit; ρ = 1.15 kg m⁻³; add 0.5× translation speed on right side of motion; land reduction factor via roughness.
- LightGBM `objective="quantile"`, α = 0.5 and 0.9 on residual (target − Holland).

### A3 — Flood
- Label from Model B for storms 2015+ (~20 storms). Positive cells rare → focal weighting / `scale_pos_weight`.
- Key features: 72 h IMERG sum, HAND, slope, upstream rain (sum over catchment proxy = 50 km upslope buffer), JRC occurrence.

### B — SAR change detection
1. Pre: median VV of 12 days before; Post: min VV in 5 days after landfall.
2. Δ = post − pre (dB); flood if Δ < τ₁ **and** post < τ₂; τ by **Otsu** on bimodal tiles (fallback −3 dB / −16 dB).
3. Mask: JRC seasonality ≥ 10 months (permanent water), slope > 5°, HAND > 15 m, urban (SAR double-bounce false negatives — flag).
4. Accuracy: IoU on **Sen1Floods11** hand-labelled chips; target ≥ 0.5.
5. U-Net upgrade (Phase 3+): ResNet-34 encoder, inputs VV, VH, Δ, DEM; Dice + BCE; Kaggle GPU.

### C — Exposure & damage
- `pop_exposed_k = Σ_cells pop × 1[p_k ≥ 0.5]` and expected value `Σ pop × p_k`.
- Damage class (0 none / 1 minor / 2 major) per district-storm from SDMA/news (tier-tagged); ordinal logit with features: max p_vheavy, max gust p90, flood fraction, pop density, coastal flag. Report coefficients — interpretability matters more than accuracy here.

### D — ENSO / seasonal risk
- Unit = OND season, 1951–2025 (n = 75). y = # Bay of Bengal cyclonic storms (≥ CS), # VSCS+, # landfalls on Indian east coast.
- X = RONI (OND), DMI (SON), Bay SST anomaly; optional MJO-active-days.
- `statsmodels` Poisson GLM → check overdispersion → NegBin. 2000-sample bootstrap → 90% CI for rate ratio per +1 °C RONI.
- Leave-one-season-out deviance vs climatology. **If CI includes 1, say "no detectable effect"** — don't force a story.
- Output for 2026: predicted λ with CI given RONI ≈ +2.1–2.5 (update after 12 Nov CPC release).

## 4. Validation protocol
| Check | How |
|---|---|
| Leakage | GroupKFold by storm; IMERG target windows never overlap features; static layers only |
| Lead-specific | Separate metrics for 24/48/72 h |
| Calibration | Reliability diagram (10 bins) + Brier decomposition |
| Rare events | AUC-PR, CSI/ETS at p = 0.3/0.5, not accuracy |
| Hold-out | Montha 2025 district hit-rate vs reported damage (data/analog_montha_2025.csv) |
| Prospective | Arnab 2026: freeze model before computing scores; publish on `/verify` |
| Spatial | Error maps; coastal vs inland split |
| Feature sanity | SHAP: distance & NWP rain should dominate; if RONI dominates A → bug |

## 5. Model cards & versioning
Each trained model → `models/card_{name}_{ver}.md`: data window, storms used, CV scores, hold-out scores, known failure modes (e.g. "underestimates orographic rain over Eastern Ghats"), date.

## 6. Minimal code skeleton
```python
# pipeline/models/train_rain.py
import lightgbm as lgb, pandas as pd, numpy as np
from sklearn.model_selection import GroupKFold
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import average_precision_score, brier_score_loss

df = pd.read_parquet("data/processed/features_train.parquet")
y, groups = df.pop("y_vheavy"), df.pop("storm_id")
X = df.drop(columns=[c for c in df if c.startswith("y_")] + ["cell_id", "issue_time"])
oof = np.zeros(len(X))
for tr, va in GroupKFold(5).split(X, y, groups):
    m = lgb.train(params, lgb.Dataset(X.iloc[tr], y.iloc[tr]), 2000,
                  valid_sets=[lgb.Dataset(X.iloc[va], y.iloc[va])],
                  callbacks=[lgb.early_stopping(100, verbose=False)])
    oof[va] = m.predict(X.iloc[va])
iso = IsotonicRegression(out_of_bounds="clip").fit(oof, y)
print("AUC-PR", average_precision_score(y, oof), "Brier", brier_score_loss(y, iso.predict(oof)))
```
