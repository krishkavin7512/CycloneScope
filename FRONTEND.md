# FRONTEND — CycloneScope India

## 1. Stack (all free)
| Need | Choice | Why |
|---|---|---|
| Framework | **Next.js 15 (App Router), `output: 'export'`** + TypeScript | Static build → Vercel/GitHub Pages |
| Map | **MapLibre GL JS** | Open source, vector + raster, no token |
| Basemap | **OpenFreeMap** (or Protomaps PMTiles self-hosted) | No API key; don't hammer tile.openstreetmap.org |
| Big layers | **PMTiles** via `pmtiles` protocol | Single static file, range requests |
| Charts | **Recharts** (or uPlot for time series) | Light |
| Styling | Tailwind CSS | |
| State | Zustand + URL query params (shareable views) | |
| Data | `fetch` static JSON/GeoJSON; DuckDB-WASM optional for Parquet | No backend |
| i18n | `next-intl` (EN / हिंदी) | |

## 2. Pages
| Route | Content |
|---|---|
| `/` | Active storm dashboard (default = latest storm) |
| `/storm/[id]` | Same dashboard for any storm (e.g. `arnab-2026`, `montha-2025`) |
| `/storm/[id]/verify` | Forecast vs observed: rain, flood, district hit/miss |
| `/climate` | RONI/DMI now, Model D seasonal risk + CI, historical seasons table |
| `/data` | Downloads + source list + licences |
| `/about` | Method, limitations, disclaimer |

## 3. Dashboard layout
```
┌──────────────────────────────────────────────────────────────┐
│ ⚠ Research tool — follow IMD & SDMA    [Arnab 2026 ▾] [EN|हि]│
├───────────────┬──────────────────────────────────────────────┤
│ Storm card    │                                              │
│ VSCS→DD       │              MAP (MapLibre)                  │
│ as of 05:30   │   track + cone · hazard raster · districts   │
│───────────────│                                              │
│ Layer toggles │                                              │
│ ◉ Rain ○ Wind │                                              │
│ ○ Flood ○ Pop │──────────────────────────────────────────────│
│ Lead: 24|48|72│  ◀ time slider (issue times) ▶               │
│───────────────├──────────────────────────────────────────────┤
│ Top districts │ District panel (on click): probs, exposure,  │
│ table (sort)  │ IMD warning, before/after S1 swipe, chart    │
└───────────────┴──────────────────────────────────────────────┘
```
Mobile (<768 px): map full-screen, bottom sheet with tabs **Storm · Layers · Districts**.

## 4. Components
| Component | Props / data | Notes |
|---|---|---|
| `<DisclaimerBanner/>` | — | Always visible, not dismissible |
| `<StormCard/>` | `track_latest.json` | Grade colour by IMD scale, "data as of" time |
| `<MapView/>` | layers[], storm | Owns MapLibre instance |
| `<TrackLayer/>` | obs + fcst points | Solid = observed, dashed = forecast, cone polygon |
| `<HazardLayer/>` | PMTiles url, variable, lead | Raster/vector fill, legend |
| `<DistrictLayer/>` | `districts_{issue}.geojson` | Choropleth on chosen metric, hover tooltip |
| `<LayerControl/>` | | Rain / Wind / Flood / Population / IMD warnings |
| `<TimeSlider/>` | issue_times[] | Keyboard accessible |
| `<DistrictTable/>` | districts | Sort by rank, p_vheavy, pop_exposed; CSV download |
| `<DistrictPanel/>` | adm2_id | Prob bars per threshold, exposure, warning, chart |
| `<BeforeAfter/>` | S1 tiles pre/post | Swipe compare (maplibre-gl-compare) |
| `<ReliabilityChart/>` | verify json | On `/verify` |
| `<ClimatePanel/>` | climate json | RONI line + current value, risk w/ CI |
| `<Legend/>` | variable | Colour-blind-safe scales |

## 5. Colour & encoding
- Rain probability: sequential (light→dark blue), bins 0–10–30–50–70–90 %.
- Flood: teal; permanent water shown grey (never as "flood").
- Wind: yellow→red; IMD grade colours for the track.
- District rank: 5-class quantile. Always show legend + units; probabilities shown as %, never as "risk score" alone.
- Uncertainty: hatch pattern where `p_flood` CI width > 0.3 or data missing.

## 6. Data loading
```
/public/data/index.json                    # storms[], latest issue per storm
/public/data/{storm}/track_latest.json
/public/data/{storm}/{issue}/districts.geojson   (< 1 MB, simplified ADM2)
/public/data/{storm}/{issue}/grid.pmtiles        (rain/wind/flood, all leads)
/public/data/{storm}/flood_s1.pmtiles
/public/data/{storm}/verify.json
/public/data/climate/now.json
```
- Load `index.json` → storm → districts first (fast first paint) → PMTiles lazily.
- Cache-bust with `issue` in path; SW not needed for MVP.

## 7. Performance & accessibility
- First load < 2 MB; simplify district geometry (mapshaper 5%).
- Lazy-load MapLibre & charts (`next/dynamic`, `ssr:false`).
- Table view mirrors map for screen readers; all controls keyboard-reachable; contrast AA.
- Works offline-ish on 3G: districts.geojson + table render without the map.

## 8. Folder
```
web/
├─ app/(routes)/page.tsx, storm/[id]/page.tsx, storm/[id]/verify/page.tsx, climate/page.tsx
├─ components/  (list above)
├─ lib/ data.ts (fetchers + types), scales.ts, i18n/
├─ public/data/ (written by pipeline)
└─ next.config.mjs  → output: 'export', images.unoptimized: true
```

## 9. Types (excerpt)
```ts
export type District = {
  adm2_id: string; name: string; state: string;
  p_heavy: number; p_vheavy: number; p_xheavy: number;
  p_flood_mean: number; pop_total: number; pop_exposed_vheavy: number;
  imd_warning?: "red" | "orange" | "yellow" | null; rank: number;
};
export type TrackPoint = { t: string; lat: number; lon: number; wind?: number; grade?: string; cone_km?: number };
```

## 10. Deploy
`npm run build` → `out/` → Vercel (auto on push) or `actions/deploy-pages`. Pipeline commits to `web/public/data/` → triggers redeploy.
