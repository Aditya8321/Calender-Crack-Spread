# 02 · Data Scaffolding Plan

Goal: one reproducible pipeline that goes **raw downloads → clean aligned panel → model-ready features**. Both the notebooks and the dashboard read the same processed files.

## Pipeline overview

```mermaid
flowchart LR
  subgraph Sources
    EIA[EIA API<br/>futures C1-C4, spot, inventories]
    FRED[FRED<br/>DGS3MO]
    YF[yfinance<br/>curve snapshot]
    CME[CME snapshot / CME access]
    CFTC[CFTC COT - optional]
  end
  Sources -->|ingest: download as-is| RAW[data/raw/&lt;source&gt;/]
  RAW -->|transform: tidy, units to $/bbl, align calendar| INT[data/interim/]
  INT -->|features: cracks, calendar spreads, conv. yield, returns| PROC[data/processed/]
  PROC -->|signals| SIG[strategies: S1 crack MR, S2 carry, S3 RBF]
  SIG -->|target positions| HEDGE[hedge overlay: beta-neutral legs]
  HEDGE --> BT[backtest engine: fills t+1, rolls, costs, risk limits]
  BT -->|pnl, positions, metrics| RES[data/processed/results/]
  PROC --> DASH[dashboard]
  RES --> DASH
```

> Framing: a **trading house spreads desk** (see `04_strategy_plan.md`). The pipeline now ends in a P&L backtest, not only hedge ratios.

> **Built (2026-11-23):** `python -m src.build_all`. The files actually produced are listed in the README. Implementation notes:
> - The master calendar is EIA CL_C1 dates minus NYMEX holidays. EIA repeats stale values on 11 exchange holidays in 2018–19, and those rows are dropped. EIA also skips ~15 open-exchange days (Columbus, Veterans, day after Thanksgiving); these are not filled, so the next day's Δ covers both days.
> - EIA C1 labels follow the exchange expiry rule. One CL switch (Feb 2016) was a day early, and `stitch.eia_c1_index` detects and corrects it.
> - QA: on EIA switch days the naive crack moves $1.50 on average vs $0.70 stitched ($0.66 on normal days). Daily std is $1.73 naive vs **$0.94 stitched**.

## Folder layout (created)

```
calenderCrackSpread/
├── config/
│   └── data_sources.yaml      # catalogue of every series: id, source, units, start
├── data/
│   ├── raw/                   # untouched downloads, never edited by hand
│   │   ├── eia/  fred/  yfinance/  cme_snapshot/  cftc/
│   ├── interim/               # tidy long-format, unit-converted, one file per source
│   ├── processed/             # analysis-ready panels the models and dashboard read
│   └── reference/             # contract calendar, expiry dates, holiday list
├── docs/                      # these planning docs
├── src/
│   ├── ingest/                # one downloader per source
│   ├── transform/             # cleaning, alignment, roll logic
│   ├── features/              # crack, calendar spread, conv. yield, roll yield
│   ├── models/                # carry, MV hedge ratios, forecasting (LR/RBF)
│   ├── strategies/            # S1 crack MR, S2 carry, S3 forecast, S4 seasonal → target positions
│   └── backtest/              # engine: t+1 fills, rolls, costs, sizing, risk limits, metrics
├── dashboard/                 # Streamlit app (pages/ = one file per tab)
├── notebooks/                 # exploration + final figures
└── reports/figures/
```

Raw data stays out of git (`.gitignore`). Processed files are small enough to commit if that helps the live demo run offline.

## Layer contracts (schemas)

### Raw (`data/raw/<source>/<series_id>_<YYYYMMDD>.csv|json`)
The file is exactly as downloaded. The filename stamps the pull date so a rerun never overwrites history.

### Interim: tidy long format (`data/interim/<source>.parquet`)
| column | type | example |
|---|---|---|
| `date` | date | 2026-11-20 |
| `series_key` | str | `CL_C1`, `RB_C2`, `SPOT_WTI`, `RATE_3M` |
| `value` | float | 58.31 |
| `unit` | str | `usd_bbl` (all prices converted), `pct` |
| `source` | str | `eia` |
| `contract` | str, nullable | `CLF27` (only when known: snapshots, CME) |

### Processed panels (`data/processed/`)

**`prices_daily.parquet`**: wide, one row per trading day, all in $/bbl
`date, CL_C1..CL_C4, RB_C1..RB_C4, HO_C1..HO_C4, SPOT_WTI, SPOT_RBOB_NYH, SPOT_ULSD_NYH, RATE_3M`

**`spreads_daily.parquet`**: derived
| column | definition |
|---|---|
| `crack_321` | (2·RB + 1·HO − 3·CL)/3 on C1 (RB and HO already ×42) |
| `crack_532`, `crack_211` | alternative ratios for the demo's "crack ratio" control |
| `cal_CL_1_2`, `cal_CL_1_4` | CL_C1 − CL_C2, CL_C1 − CL_C4 (positive = backwardation) |
| `net_conv_yield` | r − ln(F(T2)/F(T1))/(T2−T1), annualized, using C1 and C4 and the actual expiry dates |
| `regime` | `backwardation` / `contango` (sign of cal_CL_1_4) |
| `roll_yield_CL` | gain or loss from rolling C1→C2 on the roll date, $/bbl |

**`returns_daily.parquet`**: same-contract price changes (ΔF_t computed on one contract, never across a roll). Feeds the OLS hedge regression **and every backtest P&L**.
`date, product, slot (C1..C4), contract (e.g. CLF27), settle, d_settle_same_contract, is_roll_day`
EIA's C-series switch contracts at expiry, so on a switch day, ΔC1 mixes two contracts. Using the contract calendar, we take that day's change from the C2 series of the previous day (the same physical contract). Without this fix, backtest P&L is wrong on every roll day.

**`tradable_spreads.parquet`**: the instruments the strategies trade, held in a "holding" contract that rolls 5 bd before expiry.
`date, crack_321_px, crack_321_ret, crack_gas_px/ret, crack_ulsd_px/ret, cal_CL_1_2_px/ret, cal_CL_1_4_px/ret, held_contract_*`

**`signals_daily.parquet`**: one column per signal, computed with data up to day *t* only.
`date, s1_crack_z_{20,60,120}, s2_conv_yield, s2_regime, s3_forecast_{5d,21d}, s4_seasonal_flag`

**`curve_snapshot_<date>.parquet`**: the full curve on a given date
`asof, product, contract, expiry, months_to_expiry, settle_usd_bbl`. Gives the Jan–Jun 2027 strip.

**`features_monthly.parquet`**: forecasting set
`month, crack_321, d_crack_next (target), cal_CL_1_4, crack_level, month_dummies…, [cushing_stocks, cot_net]`

**`results/`**: backtest and model outputs. The dashboard reads these as-is when it does not recompute.
| file | contents |
|---|---|
| `positions_<run>.parquet` | date, sleeve, contract, lots (signed) |
| `pnl_<run>.parquet` | date, sleeve, gross_pnl, costs, net_pnl, crude_beta |
| `metrics_<run>.json` | Sharpe, drawdown, hit rate, turnover, hedge effectiveness, forecast RMSE / DA |
| `hedge_ratios.parquet` | rolling MV leg weights, residual β |

`<run>` = a hash of the strategy config, so runs with different parameters never overwrite each other.

### Reference (`data/reference/`)
- `contract_calendar.csv`: `product, contract, first_notice, last_trade, roll_date (= last_trade − 5 bd)`. CL stops trading ~3 business days before the 25th of the prior month. RB and HO stop on the last business day of the prior month. **This is the key to correct roll logic**, because EIA's "Contract 1" rolls at expiry, not 5 days before.
- `holidays.csv`: NYMEX holiday list.

## Transform rules (from the proposal)
1. **Master calendar** = trading days of EIA `CL_C1`. Forward-fill other series for at most 3 days and flag every filled cell (`*_ffill` bool).
2. **Units**: RB and HO × 42 → $/bbl. Rates in % → decimal.
3. **Roll**: hedge positions roll 5 business days before CL expiry. Returns are computed within a single contract, so roll jumps never become fake P&L.
4. **Breaks**: flag 2013-05 (HO→ULSD) and 2020-04-20 (negative WTI). Decide per model whether to drop or winsorize them. Do not silently delete.
5. **Train/test split**: fit 2007–2017, validate 2018–2020, **test 2021 → 2024-04-05** (EIA futures end there). Stored in config.
6. **No look-ahead**: signals at day *t* use data ≤ *t*. Trades fill at the *t+1* settle. Rolling statistics use only past windows.

## Data-quality checks (run after every refresh)
- No duplicate dates; date range covers 2007-01 → latest.
- Missing-value % per series below a threshold. List the gaps.
- Price sanity: CL > −50, RB and HO in $/gal between 0.2 and 6 before conversion.
- Curve monotonic check is reported, not enforced (contango and backwardation can mix along a curve).
- Cross-source check: EIA `CL_C1` vs yfinance `CL=F`. The difference should be ~0 except on roll days.
- The output feeds the dashboard's **Data Health** tab.

## Refresh workflow (for the live demo)
1. `ingest` pulls new rows since the last raw file (incremental).
2. `transform` + `features` rebuild interim and processed (fast: a few MB).
3. Dashboard caches processed files. A "Refresh data" button reruns steps 1–2.
4. Offline backup: commit the last good `data/processed/` so the demo works without the internet.

## Ownership (from the proposal's task matrix)
| Piece | Owner |
|---|---|
| ingest, transform, contract calendar, same-contract returns, backtest engine | Aditya |
| `net_conv_yield`, roll yield, curve snapshot, S2 carry sleeve | Dev |
| hedge overlay, S1 mean-reversion sleeve, risk limits | Ajitesh |
| forecasting features, S3 RBF sleeve, walk-forward | Millicent |
