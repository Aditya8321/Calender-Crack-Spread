# 01 · Free Data Sources: Calendar & Crack Spreads

Status: **downloaded 2026-11-23** (`python -m src.ingest.run_all`). All series IDs below are verified. The ⚠ marks are kept for history only.

## Verified results of the first pull (2026-11-23)
| Source | What we got | Range |
|---|---|---|
| EIA futures CL/RB/HO C1–C4 | 12 daily series | CL 1983 / RB 2005-10 / HO 1980 → **2024-04-05 (EIA stopped publishing)** |
| EIA spot (WTI, Brent, NYH gasoline, NYH ULSD) | 4 daily series | → 2026-11-17 |
| EIA weekly stocks + refinery utilization | 5 weekly series | → 2026-11-13 |
| FRED DGS3MO, DTB3, DCOILWTICO | 3 daily series | → 2026-11-19 |
| yfinance CL=F / RB=F / HO=F | continuous front month | 2000 → 2026-11-23 |
| yfinance live contracts | CL 34, RB 24, HO 24 contracts, each with its own history | today's curve (Jan–Jun 2027 strip included) |

- **Futures history ends 2024-04-05.** The team agreed to accept this. The test window becomes 2021-01 → 2024-04 instead of 2023–2026.
- yfinance front month matches EIA contract 1 within 5¢/bbl on >99.4% of overlapping days, so it can extend C1 to today if needed. It cannot extend C2–C4, because Yahoo drops expired contracts.
- Far-dated yfinance contracts (2028–29) printed last on 2026-11-20 because they are illiquid. `CLZ26` has expired but still appears. The transform step must drop contracts whose last print is before the as-of date.
- No API keys are needed. EIA uses `hist_xls/{ID}{d|w}.xls`, FRED uses `fredgraph.csv`. FRED rejects requests with a custom User-Agent.

## TL;DR: what to use for what

| Need | Best free source | History | Notes |
|---|---|---|---|
| CL / RB / HO futures, **contracts 1–4**, daily | **EIA** (NYMEX settlement series) | CL since 1983, HO since 1980s, RBOB since ~2005 | This is the backbone. Gives the M1–M4 calendar spread (Research Q2) and front-month cracks. |
| Front-month continuous CL/RB/HO | **yfinance** `CL=F`, `RB=F`, `HO=F` | ~2000 onward | Cross-check for EIA; roll jumps are not adjusted. |
| **Full curve today** (Jan–Jun 2027 strip, out to ~24 months) | **yfinance** individual contracts `CLF27.NYM` … plus **CME delayed settlements page** (manual snapshot) | Snapshot / short history | Used for the valuation-date strip, not for long backtests. |
| Spot WTI Cushing, NYH gasoline, NYH ULSD | **EIA** spot series (also mirrored on **FRED**) | 1986+ (ULSD ~2006+) | Basis risk: spot vs futures. |
| Risk-free rate r | **FRED** `DGS3MO` (alt `DTB3`) | 1981+ | Used in the convenience-yield formula. |
| Inventories (optional explanatory features) | **EIA Weekly Petroleum Status Report** | 1982+ weekly | Cushing stocks explain backwardation and contango. Good forecasting features. |
| Positioning (optional) | **CFTC Commitments of Traders** | 1986+ weekly | Managed-money net length in CL, RB, HO. |

**The main gap is free history of the deep curve (contracts 5–24).** Free sources give only today's deep curve. The project is still covered:
- Research Q2 (M1 vs M4 convenience yield, roll cost) uses only **contracts 1–4**, which EIA provides for free daily since the 1980s.
- The **Jan–Jun 2027 strip** is needed only *as of the valuation date* (late Nov 2026), and a snapshot covers that.
- The proposal says CME access is confirmed (contracts 1–24). If that works, CME files go in `data/raw/cme/` with the same schema (see `02_data_scaffolding.md`). The free sources stay as the fallback and the cross-check.

---

## 1. EIA (U.S. Energy Information Administration): primary

- **Access:** API v2 at `https://api.eia.gov/v2/`. Needs a free key (register at eia.gov/opendata). Legacy series IDs work through `https://api.eia.gov/v2/seriesid/PET.<ID>.D?api_key=…`.
- **No-key fallback:** each series has an Excel download on the `dnav` pages.
  - Futures: https://www.eia.gov/dnav/pet/pet_pri_fut_s1_d.htm
  - Spot: https://www.eia.gov/dnav/pet/pet_pri_spt_s1_d.htm
- **Units:** CL in $/bbl; RB and HO in $/gal (multiply by 42 for $/bbl).
- **Licence:** public domain (U.S. government data).

### NYMEX futures (daily, contracts 1–4)
| Product | Contract 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| WTI crude (CL) | `RCLC1` | `RCLC2` | `RCLC3` | `RCLC4` |
| RBOB gasoline (RB) ⚠ | `EER_EPMRR_PE1_Y35NY_DPG` | `…PE2…` | `…PE3…` | `…PE4…` |
| No.2 heating oil / ULSD (HO) ⚠ | `EER_EPD2F_PE1_Y35NY_DPG` | `…PE2…` | `…PE3…` | `…PE4…` |

> Caveats: (a) The HO contract changed from heating oil to ULSD in May 2013, so treat that date as a structural break. (b) RBOB replaced unleaded gasoline (HU) in 2006, so RB-based cracks start in **2006**, not 2007. (c) EIA has dropped some futures series before. Confirm RB and HO are still updated through Nov 2026.

### Spot prices (daily)
| Series | ID |
|---|---|
| WTI Cushing | `RWTC` |
| Brent (context only) | `RBRTE` |
| NYH conventional regular gasoline ⚠ | `EER_EPMRU_PF4_Y35NY_DPG` |
| NYH ULSD ⚠ | `EER_EPD2DXL0_PF4_Y35NY_DPG` |
| NYH No.2 heating oil ⚠ | `EER_EPD2F_PF4_Y35NY_DPG` |

### Weekly fundamentals (optional features)
| Series | ID ⚠ |
|---|---|
| U.S. commercial crude stocks | `WCESTUS1` |
| Cushing crude stocks | `W_EPC0_SAX_YCUOK_MBBL` |
| Total gasoline stocks | `WGTSTUS1` |
| Distillate stocks | `WDISTUS1` |
| Refinery utilization % | `WPULEUS3` |

## 2. FRED (St. Louis Fed)
- **Access:** API with a free key, or no-key CSV: `https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS3MO`
- Series: `DGS3MO` (3M CMT, used in the proposal), `DTB3` (3M T-bill, alternative), `DCOILWTICO` (WTI spot, mirrors EIA), `DGASNYH`, `DHOILNYH`, `DDFUELNYH` (NYH product spots).
- FRED rates are in **percent per year**. Divide by 100 and use the ACT/365 convention, the same as the maturity gap `T2 − T1`.

## 3. yfinance (Yahoo Finance): curve snapshots and cross-checks
- Continuous front month: `CL=F`, `RB=F`, `HO=F`.
- Individual contracts: `{ROOT}{MonthCode}{YY}.NYM`, e.g. `CLF27.NYM`, `RBG27.NYM`, `HOM27.NYM`.
  Month codes: F Jan, G Feb, H Mar, J Apr, K May, M Jun, N Jul, Q Aug, U Sep, V Oct, X Nov, Z Dec.
- **Limitations:** unofficial API with no SLA. History for expired contracts is often missing. Far-dated contracts are illiquid and may return empty frames. Use it for the **current curve** (pull CL, RB, HO out ~24 months daily from now until the demo, building our own small curve history). Do not use it for 2007–2022 backtests.

## 4. CME Group: settlement snapshot
- Delayed daily settlements per product, all listed months, are on the public product pages (e.g. *Crude Oil Futures → Settlements*). Save a CSV/screenshot snapshot by hand on the valuation date into `data/raw/cme_snapshot/`.
- Historical settlement files (DataMine) are **paid**. If the team's CME access works, it goes in `data/raw/cme/`.
- Check the website terms before automating any scraping. Manual snapshots are safest.

## 5. Other optional / backup sources
| Source | Use | Cost |
|---|---|---|
| CFTC COT (publicreporting.cftc.gov Socrata API) | Positioning feature | Free |
| Barchart (free account) | Spot-check individual expired contracts (e.g. `CLQ13`) | Free tier with a daily download cap |
| Nasdaq Data Link | Was the old free source of continuous futures (CHRIS). Check whether anything free is still there. | Mostly paid now |
| Kaggle datasets | Sanity-check older history | Free, unverified quality |

## 6. Mapping data → research questions

Framing: **trading house spreads desk** (see `04_strategy_plan.md`).

| Use | Required series |
|---|---|
| Backtest P&L (all sleeves) | EIA CL/RB/HO C1–C4, 2007 → 2024-04, plus the contract calendar for same-contract returns |
| S1 crack mean reversion | EIA RB/HO/CL C1 |
| S2 carry / calendar spread | EIA CL C1–C4, FRED DGS3MO, EIA Cushing stocks |
| S3 forecast (RBF) | All of the above + weekly stocks and refinery utilization |
| Hedge overlay (research Q1) | EIA CL/RB/HO C1 daily changes |
| Forward paper trading / demo | yfinance live curve + front month (rerun daily) |
| Spot prices | Optional cash-and-carry module; basis context only |

## 7. Open questions for the team
1. Does the CME access actually give contracts 1–24 history? If yes, who owns the download (Aditya)?
2. Start the sample in 2006 (RBOB launch) or 2007 as the proposal says? The proposal says spot data starts in 2007. Keep 2007 for consistency.
3. Trading-day calendar: use the CME holiday calendar or the union of EIA dates? Proposed: EIA CL contract-1 dates are the master index.
