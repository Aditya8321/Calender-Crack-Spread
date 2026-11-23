# 03 · Dashboard Plan: Spreads Desk (Interactive Live Demo)

The dashboard is the proposal's **group-specific element**, reframed for a **trading house spreads desk**. Changing strategy parameters, costs, or dates re-runs signals and the backtest on the fly.

## Tech choice
**Streamlit + Plotly** (recommended)
- Pure Python, so it calls `src/strategies` and `src/backtest` directly.
- Plotly gives hover, zoom, range sliders, and click-to-hide legends.
- `st.cache_data` on processed parquet. A single-sleeve backtest over ~4,300 days should rerun in about a second.
- Runs locally for the demo (`streamlit run dashboard/app.py`). Record a backup video.

## Global sidebar controls
| Control | Widget | Default |
|---|---|---|
| As-of date | date picker | latest data |
| Sample / test window | range sliders | fit 2007–2017, validate 2018–2020, test 2021–2024-04 |
| Crack definition | select: 3:2:1, 5:3:2, 2:1:1, gasoline 1:1, diesel 1:1 | 3:2:1 |
| Leg weights | select: fixed ratio / min-variance (hedge overlay) | min-variance |
| Costs | slider: ticks of slippage per leg + commission | 1 tick, $2.50 |
| Risk target | number: $ annual vol per sleeve | $1M |
| Refresh data | button | n/a |

## Pages

### 1 · Market Monitor
*What is the market doing today?*
- **KPI tiles**: 3:2:1 crack, its z-score, CL C1–C4 spread, convenience yield, regime (backwardation/contango), Cushing stocks vs 5y average.
- **Forward curves today**: CL, RB, HO out 24 months from the yfinance snapshot. A slider overlays the curve from N weeks ago.
- **Crack curve by month**: shows the Apr summer-grade jump.
- **Price history**: CL, RB, HO front month (log toggle), event markers (2008, 2014, 2020, 2022).

### 2 · Signals
*What would each sleeve trade today, and why?*
- **S1 crack mean reversion**: crack vs rolling mean ±k·σ bands, the z-score panel underneath, entry/exit thresholds as sliders.
- **S2 carry**: CL C1–C4 spread with regime shading, convenience yield vs the 3M rate.
- **S3 forecast**: RBF / linear / random-walk forecasts of the next 5d or 21d crack change, with a confidence band.
- **Today's call table**: sleeve · signal value · target position (lots per leg) · expected hold.

### 3 · Backtest Lab (core of the demo)
*Would this have made money, after costs and out of sample?*
- Controls: sleeves on/off, lookback N, entry and exit z, holding cap, forecast horizon, RBF centers k / width / ridge λ.
- **Equity curve**: cumulative net P&L per sleeve + combined portfolio, with the test period shaded.
- **Drawdown chart** underneath.
- **Metrics table**: Sharpe, Sortino, max DD, Calmar, hit rate, avg win/loss, turnover, cost drag. In-sample vs out-of-sample side by side.
- **Parameter heatmap**: Sharpe over lookback × entry z. Shows robustness and overfitting at a glance.
- **Regime breakdown**: P&L bars for backwardation vs contango, and by year.
- **Cost sensitivity**: Sharpe at 1×, 2×, 3× costs.

### 4 · Hedge & Risk
*Is the P&L coming from spreads or from an accidental crude bet?*
- **Leg weights**: fixed 3:2:1 vs rolling min-variance weights over time.
- **Residual crude beta**: rolling β of portfolio P&L to ΔCL, naive vs hedged.
- **Hedge effectiveness**: Var(unhedged) vs Var(hedged), % reduction (research Q1).
- **Current book**: positions by contract and month, gross/net lots, margin estimate, distance to risk limits.
- **Scenario shock**: sliders ±x% on CL, RB, HO → instant P&L on the current book.

### 5 · Forecast Diagnostics (research Q3)
- Predicted vs actual (line + scatter with 45° line).
- RMSE, MAE, directional accuracy vs random walk. Diebold–Mariano p-value.
- **Feature ablation**: with vs without the calendar spread, shown both statistically (RMSE) and economically (Sharpe).

### 6 · Data Health
- Per series: source, last update, rows, range, % missing, forward-filled count.
- EIA CL_C1 vs yfinance CL=F cross-check.
- Roll-day audit: same-contract return vs naive C1 diff on roll days. This confirms there are no fake P&L jumps.

## Data flow inside the app
```
processed/*.parquet ─(cached)─► sidebar params ─► strategies → hedge overlay → backtest
                                                            └► results/<run_hash> (cache; precomputed grids)
```
Heavy grids (parameter heatmaps, RBF tuning) are precomputed. Only the selected configuration reruns live.

## Planned file layout
```
dashboard/
├── app.py                 # landing page + global sidebar
├── state.py               # shared params, cached loaders
└── pages/
    ├── 1_Market_Monitor.py
    ├── 2_Signals.py
    ├── 3_Backtest_Lab.py
    ├── 4_Hedge_Risk.py
    ├── 5_Forecast_Diagnostics.py
    └── 6_Data_Health.py
```

## Demo script (≈5 min)
1. **Market Monitor**: CL is backwardated and the crack is ~$38, far above its ~$20 average.
2. **Signals**: S1 says the crack is stretched (high z), so the call is short crack. S2 says backwardation, so the call is long front spread.
3. **Backtest Lab**: show the out-of-sample equity curve. Drag the entry z and watch Sharpe move. Show the heatmap to argue it isn't overfit. Raise costs to 3× and show it survives.
4. **Hedge & Risk**: switch 3:2:1 → min-variance legs. Residual crude beta drops to ~0.
5. **Forecast**: remove the calendar-spread feature and show the Sharpe and directional accuracy fall (or not, which is still an honest answer).
