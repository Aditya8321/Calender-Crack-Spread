# 02 · Data Scaffolding

One reproducible pipeline: **raw downloads → tidy interim → processed panels → models → dashboard**. Notebooks, models and the live demo all read the same processed files.

Build everything: `python -m src.build_all` (or `--skip-ingest` to rebuild from data on disk).

## Pipeline
```mermaid
flowchart LR
  subgraph Sources
    EIA[EIA<br/>futures C1-C4, spot, weekly stocks]
    FRED[FRED<br/>DGS3MO]
    YF[Yahoo Finance<br/>live contracts]
  end
  Sources -->|src/ingest| RAW[data/raw/&lt;source&gt;/]
  RAW -->|tidy, $/bbl| INT[data/interim/]
  INT -->|src/transform/panels| PANELS[futures / spot / fundamentals panels]
  REF[data/reference/<br/>contract calendar] --> STITCH
  PANELS -->|src/transform/stitch| STITCH[held contracts, same-contract legs, crack + calendar]
  INT -->|src/transform/curve| CURVE[curve snapshot + live state]
  STITCH --> MODELS[src/models: Q1 hedge, Q2 carry, Q3 neural-net forecast]
  CURVE --> MODELS
  MODELS --> DASH[dashboard / report figures]
```

## Folder layout
```
calenderCrackSpread/
├── config/data_sources.yaml   # series catalogue, splits, course settings
├── data/
│   ├── raw/                   # untouched downloads (date-stamped), not in git
│   ├── interim/               # tidy long format, $/bbl, not in git
│   ├── processed/             # analysis-ready panels (small; can be committed for an offline demo)
│   └── reference/             # contract_calendar.csv, holidays.csv
├── docs/                      # these docs
├── src/
│   ├── ingest/                # eia.py, fred.py, yf_futures.py, run_all.py
│   ├── reference/             # contract_calendar.py
│   ├── transform/             # panels.py, stitch.py, curve.py, qa.py
│   ├── models/                # (to write) hedge.py, carry.py, forecast.py
│   └── build_all.py
├── dashboard/                 # (to write) Streamlit live demo
├── notebooks/
└── reports/                   # proposal, data_health.md, figures/
```

## Processed files (`data/processed/`)
| File | Columns (key) | Used by |
|---|---|---|
| `futures_daily` | `CL_C1..C4, RB_C1..C4, HO_C1..C4` ($/bbl), `RATE_3M` (decimal), `*_ffill` flags | everything |
| `held_contracts` | `held_code`, `is_roll_day`, `next_roll_date`, `CL/RB/HO_slot`, `CL_far_slot` | Q1, Q2 |
| `legs_daily` | `CL/RB/HO_held`, `d_*_held` (same-contract Δ), `CL_far`, `d_CL_far` | Q1 hedge regression, Q2 roll |
| `spreads_daily` | `crack_321_held / d_crack_321 / crack_321_stitched`, `crack_321_naive_c1` (audit), `cal_CL_held / d_cal_CL / cal_CL_stitched`, `cal_CL_c1_c2`, `cal_CL_c1_c4`, `conv_yield_c1_c4`, `regime` | Q2, Q3 |
| `spot_daily` | NYH gasoline, NYH ULSD, WTI, Brent spot ($/bbl), rate | Q1 (physical margin) |
| `fundamentals_daily` | weekly stocks + refinery utilization, **release-lagged +5 days** | Q3 optional features |
| `curve_snapshot`, `curve_history`, `live_state` | today's curve (expiry, days, slot), contract histories (appended daily), held crack / C1−C4 / CY today | valuation date, demo |
| `eia_switch_adjustments` | EIA label switches that differ from the exchange rule | audit |
| `data_health.json` | coverage, roll audit, jump scan, EIA vs Yahoo check | Data Health page |

## Rules implemented
1. **Master calendar** = EIA CL_C1 dates minus NYMEX holidays. EIA repeats stale values on 11 exchange holidays (2018–19), and those rows are dropped. ~15 open-exchange days missing in EIA are left as gaps.
2. **Units:** RB/HO × 42 → $/bbl; rates % → decimal.
3. **Contract calendar:** CL expires 3 business days before the 25th of the prior month (4 if the 25th is not a business day). RB/HO expire on the last business day of the prior month.
4. **Roll:** all legs move to the next month **5 business days before CL expiry**. A roll day's Δ is measured on the contract being closed.
5. **Same-contract Δ:** each leg is read from whichever EIA column (C1/C2/C3) holds the held contract that day. CL and RB/HO columns shift on different days.
6. **EIA label check:** `stitch.eia_c1_index` tests ±1-day label shifts (one correction: CL, Feb 2016).
7. **Gaps:** ≤3 days forward-filled and flagged.
8. **Weekly data** is usable only from its Wednesday publication date.

## QA results (2026-11-23)
- On EIA switch days, |Δcrack| averages $1.50 naive vs **$0.70 stitched** ($0.66 on normal days).
- Daily crack std is $1.73 naive vs **$0.94 stitched**.
- Large stitched crack moves near switch days are real events only (Harvey 2017, COVID 2020, Ukraine 2022).
- EIA CL_C1 matches Yahoo CL=F within 5¢ on 99.95% of days.

## Ownership (proposal §10)
| Piece | Owner |
|---|---|
| Ingest, contract calendar, transform, QA | Aditya |
| Convenience yield, roll analysis, curve snapshot (Q2) | Dev |
| Hedge ratios, effectiveness, scenarios (Q1) | Ajitesh |
| Monthly features, neural-net forecasting, live demo (Q3) | Millicent |
