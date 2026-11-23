# 04 · Dashboard Plan: Interactive Live Demo (proposal group-specific element)

The live demo **reloads data and recomputes hedge ratios and forecasts on the fly when the valuation date, hedge horizon, or crack ratio changes** (proposal §2).

## Tech
**Streamlit + Plotly.** Pure Python, so it calls `src/models/*` directly. Results are cached with `st.cache_data` and the app runs locally (`streamlit run dashboard/app.py`). Record a backup run.

## Sidebar controls
| Control | Widget | Default |
|---|---|---|
| Valuation date | date picker | latest data (Nov 2026) |
| Hedge horizon | month range | Jan–Jun 2027 |
| Crack ratio | 3:2:1 / 5:3:2 / 2:1:1 | 3:2:1 |
| Estimation window | date range | 2007 → 2020 (test 2021 → Apr 2024) |
| Refinery throughput | number (bbl/day) | 100,000 |
| Refresh data | button (runs `python -m src.build_all`) | n/a |

## Pages
### 1 · Market Overview
- CL, RB, HO front-month prices in $/bbl; 3:2:1 crack history with event markers (2008, 2014, 2020, 2022).
- Crack seasonality by month.
- KPI tiles: current crack, its historical percentile, C1−C4 spread, convenience yield.

### 2 · Term Structure & Carry (Q2)
- Today's CL/RB/HO forward curves (`curve_snapshot`), with the Jan–Jun 2027 strip highlighted.
- Net convenience yield history with backwardation/contango shading.
- Roll gain/loss by regime (bar), plus a roll-cost simulator for the chosen horizon (strip vs stack-and-roll, in $/bbl and total $).

### 3 · Hedging Lab (Q1)
- Hedge-ratio table: naive vs minimum-variance (and rolling) betas.
- Effectiveness bars: Var unhedged / naive / MV, in-sample vs out-of-sample.
- Rolling hedge-ratio chart; hedged vs unhedged margin P&L; basis-risk histogram.
- **Hedge ticket** for the chosen horizon: contracts per leg per month for 100k bbl/day.
- Scenario sliders: shock CL/RB/HO by ±x% and see the margin change unhedged vs hedged.

### 4 · Forecasting (Q3)
- Next-month crack change: random walk vs linear vs neural network (predicted vs actual).
- Metrics table: RMSE, MAE, directional accuracy, Diebold–Mariano p-value.
- Ablation: with vs without the calendar-spread feature.
- Next-month forecast card for the valuation date.

### 5 · Data Health
- `data_health.json`: coverage, forward-filled cells, roll audit (naive vs stitched), EIA vs Yahoo cross-check, last update per source.

## Layout
```
dashboard/
├── app.py              # sidebar + landing
├── state.py            # cached loaders for data/processed
└── pages/
    ├── 1_Market_Overview.py
    ├── 2_Term_Structure.py
    ├── 3_Hedging_Lab.py
    ├── 4_Forecasting.py
    └── 5_Data_Health.py
```

## Demo script (~5 min)
1. Market Overview: the margin is volatile and seasonal, and today's crack (~$38) is high.
2. Term Structure: the curve is backwardated (CY ≈ +21%), so rolling a long-crude hedge earns roll yield.
3. Hedging Lab: naive vs MV effectiveness; change the valuation date and watch the ratios and hedge ticket update.
4. Forecasting: neural net vs random walk; toggle the calendar-spread feature off and on.
5. Recommendation for the Jan–Jun 2027 hedge.
