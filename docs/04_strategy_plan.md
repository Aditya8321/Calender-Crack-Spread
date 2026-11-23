# 04 · Trading Strategy Plan (Trading-House Framing)

**Decision-maker:** a commodity trading house's energy spreads desk. It has no physical refinery and no natural position. Every position is chosen to earn P&L, and hedging removes the risks the desk does not want.

> Hedging alone (selling a 3:2:1 strip against a refinery) can be done in Excel. This project's core is a **systematic, backtested spread-trading program**. Hedging is a risk-control layer *inside* it.

## 1. The two books

| Book | Purpose | Instruments |
|---|---|---|
| **Trading book** | Generate P&L from crack and calendar spread moves | CL, RB, HO futures (C1–C4) |
| **Hedge overlay** | Strip outright crude-price (beta) exposure from each spread trade so P&L comes from the *spread*, not from oil going up or down | Same futures, ratio-adjusted legs |

## 2. Strategies (each one is a separate sleeve, then combined)

### S1 · Crack spread mean reversion (core)
- **Instrument:** 3:2:1 crack on C1 (also test the 1:1 gasoline crack RB−CL and the 1:1 diesel crack HO−CL).
- **Signal:** `z = (crack − mean) / σ_level`, computed on the **deseasonalized, same-contract (back-adjusted) crack**. The mean and σ_level are EWMA (default half-life 60d; test 20 / 60 / 120 and plain rolling windows). σ_level is the std of the crack *level*, so z scales with volatility on its own: in May 2022 the crack was $57 but z was only 1.46, because σ_level was $8.82.
- **Rule:** z < −entry → long crack (buy RB+HO, sell CL). z > +entry → short crack. Exit when |z| < exit or at a max holding period.
- **Theory:** petroleum spreads are stationary (Girma & Paulson, 1999). Check with ADF/KPSS and the half-life of mean reversion (Ornstein–Uhlenbeck fit).
- **Seasonal adjustment:** subtract the calendar-month average crack first, otherwise the strategy just fights the summer-gasoline seasonality.

### S2 · Calendar spread / carry (term structure)
- **Instrument:** CL C1−C2 and C1−C4 spreads (also RB and HO C1−C2).
- **Signal:** net convenience yield `y − u = r − ln(F2/F1)/(T2−T1)` (Model 1).
  - Strong backwardation (high CY) → long front / short deferred. This collects roll yield.
  - Deep contango beyond full carry → short front / long deferred, betting on reversion.
- **Extra feature:** Cushing stocks vs their 5-year seasonal average (low stocks support backwardation).

### S3 · Forecast-driven crack (ML)
- **Target:** crack change over the next h days (h = 5, 21).
- **Features:** calendar spread (C1−C4), crack level and z-score, convenience yield, seasonality dummies, inventory surprises, recent momentum.
- **Models:** random walk (benchmark) → linear/ridge → **RBF network** (k-means centers, Gaussian basis, ridge output weights).
- **Rule:** position = sign(forecast) × size, traded only if |forecast| > cost threshold.
- **Answers research Q3:** does the calendar spread add predictive and *economic* value?
- Full ML design (features, validation, leakage rules): see **§3b**.

### S4 · Seasonal gasoline crack (optional)
- Long the RB crack (or the RB Apr−Mar spread) from February into the April summer-grade switch. Fixed calendar rule as a sanity benchmark.

## 3. Hedge overlay (Model 2, repurposed)
A naive 3:2:1 crack still carries some exposure to the crude price level. For each sleeve:
1. Regress daily crack changes on ΔCL (rolling window).
2. Adjust the CL leg so the position's β to crude ≈ 0. Alternatively, use minimum-variance leg weights h* = Σ_FF⁻¹ Σ_FM.
3. Report **hedge effectiveness** = 1 − Var(hedged P&L) / Var(unhedged P&L), and the remaining correlation to crude.

This keeps research Q1 alive. The question becomes: do statistically estimated leg ratios give a cleaner spread exposure than fixed 3:2:1?

## 3b. Machine learning layer (two uses)

We use ML in **two** places only. Regime clustering is out of scope.

| # | Use | ML task | Where it plugs in |
|---|---|---|---|
| **ML-1** | **Forecasting** | Regression: Δspread over the next h days (h = 5, 21) on the stitched same-contract series | **S3 sleeve**: trades the forecast (research Q3) |
| **ML-2** | **Trade filter (meta-labeling)** | Classification: P(this S1/S2 entry ends in profit) | **S1/S2 entries**: skip if P < threshold, or size × P |

### Features (shared by both, all known at day *t*)
| Group | Features | Source |
|---|---|---|
| Spread state | crack z-score, deseasonalized crack level, distance from 1y mean | EIA CL/RB/HO (stitched) |
| Momentum / vol | 5d and 20d Δ, 20d vol, vol ratio 20d/250d | same |
| Curve shape | CL C1−C2, C1−C4, net convenience yield | EIA CL C1–C4 + FRED DGS3MO |
| Fundamentals | Cushing, gasoline, distillate stocks vs 5y seasonal avg; refinery utilization | EIA weekly (**release-lagged**) |
| Calendar | month sin/cos, days to next roll | contract calendar |
| ML-2 only | the S1/S2 signal at entry (z, CY), sleeve, direction | strategy output |

### ML-1 · Forecasting model ladder
1. Random walk (forecast = 0), the benchmark
2. Ridge regression, the linear baseline
3. **RBF network** (proposal Model 3): k-means centers (k tuned), Gaussian basis (width tuned), ridge output weights
4. *(Optional)* gradient boosting as a nonlinear check

**Trading rule:** units = sign(forecast) × vol-target size, only if |forecast| > round-trip cost.
**Q3 ablation:** run with and without the curve-shape features. Compare RMSE, MAE, directional accuracy, Diebold–Mariano vs random walk, and **Sharpe after costs**.

### ML-2 · Trade filter
- **Labels:** run S1 (and S2) rules over the training period. Each entry → 1 if net P&L > 0 at exit, else 0.
- **Model:** logistic regression first. Then a small random forest or gradient boosting with shallow trees.
- **Use:** take the trade only if P(win) ≥ 0.5 (tuned on validation), or scale size by P.
- **Small-sample caution:** only ≈ 100–150 S1 trades exist for 2007–2024. Keep ≤ 8 features, regularize hard, and report the confusion matrix and calibration.
- **Success test:** filtered S1 vs plain S1 on Sharpe, max drawdown and hit rate out of sample. The filter should mainly remove regime-break losers (e.g. Feb 2022).

### Anti-leakage rules (mandatory)
| Risk | Rule |
|---|---|
| Look-ahead in features | Rolling stats and deseasonalizing use past data only. Scalers are fit on training folds only. |
| Weekly EIA release lag | Stocks for week ending Friday are published the following **Wednesday**, so shift them **+5 calendar days** before joining |
| Overlapping targets | Walk-forward only, never shuffle. **Purge/embargo** h days between train and test folds. |
| Tuning leakage | Hyperparameters tuned on 2018–2020 only. The 2021–2024-04 test is looked at **once**, at the end. |
| Label leakage (ML-2) | A trade's label is used for training only after that trade has exited |

### Walk-forward schedule
```
fit 2007–2017 → predict 2018 | fit 2007–2018 → predict 2019 | fit 2007–2019 → predict 2020   (validation)
fit 2007–2020 → predict 2021–2024-04 (test, re-fit yearly on expanding window)
```

### Expectations
Commodity spreads are noisy. Directional accuracy of **52–56%** after costs is a good result. ML-2 (filter) is the more likely to add value, and ML-1 may only match the random walk. Both outcomes are valid answers to Q3 if reported honestly.

## 4. Execution & contract mechanics
- **Settlement prices** only (2:30 pm ET). Signals use day-*t* settles and trades fill at day *t+1* settles, so there is no look-ahead.
- **Same-contract returns.** P&L is computed on the contract actually held. Positions roll **5 business days before CL expiry** (RB/HO roll on the same date for simplicity). This needs the **contract calendar**, which is now essential.
- **Contract sizes:** CL 1,000 bbl; RB and HO 42,000 gal = 1,000 bbl. A 3:2:1 unit = 3 CL + 2 RB + 1 HO.
- **Costs:** 1 tick of slippage per leg per side (CL $0.01/bbl, RB/HO $0.0001/gal = $0.0042/bbl) + ~$2.50 commission per contract. Test sensitivity at 2× and 3× costs.
- **Margin:** track initial margin (exchange spread credits ignored, so the estimate is conservative) to report return on margin.

## 5. Position sizing & risk limits (volatility-based)

Volatility does two separate jobs with two different measures:

| Job | Measure | Question |
|---|---|---|
| Signal (z-score) | σ_level = EWMA std of the deseasonalized crack **level** | Is the crack unusually far from normal? |
| Size (risk) | σ_daily = EWMA vol of **same-contract daily Δcrack** (half-life 20d) | How many dollars can we lose per day? |

**Volatility targeting:**
```
units = min( target_annual_vol_usd / (σ_daily × √252 × 3,000 bbl) , max_units )
1 unit = 3 CL + 2 RB + 1 HO (3,000 bbl crude equivalent)
```
σ_daily must come from the **stitched same-contract series** (`spreads_daily.d_crack_321`). Measured on the processed data (2007–2024), the full-sample daily std is **$0.94** stitched vs **$1.73** on the naive C1 crack. Roll artifacts and the Apr-2020 expiry nearly double the apparent risk.

Illustration with a $1M target (stitched crack, EWMA half-life 20d):

| Date | Regime | σ_daily | Units | CL / RB / HO lots |
|---|---|---|---|---|
| 2019-05-31 | Calm | $0.59 | 35 | 105 / 70 / 35 |
| 2024-02-05 | Normal | $0.87 | 24 | 72 / 48 / 24 |
| 2023-05-31 | Moderate | $1.01 | 20 | 60 / 40 / 20 |
| 2020-03-31 | COVID | $1.68 | 12 | 36 / 24 / 12 |
| 2022-05-31 | Diesel squeeze | $1.88 | 11 | 33 / 22 / 11 |

A fixed size is too small in calm markets and too large in crises. Vol targeting cuts size roughly 3× from calm to crisis.

| Control | Rule (starting point; tune on validation 2018–2020) |
|---|---|
| Base sizing | Vol targeting as above, $1M annual P&L vol per sleeve |
| Signal-strength scaling *(test vs flat)* | `units × min(|z| / entry_z, 1.5)` |
| Vol regime filter *(test on/off)* | No **new** entries when σ_daily(20d) > 2× its 1-year average |
| Resizing | Re-check weekly. Resize only if target differs from current by > 25% (saves costs) |
| Max position | 50 units per sleeve (caps the size when vol is very low) |
| Vol stop | Exit if trade loss > 3 × σ_daily × √(days held) × 3,000 × units |
| Sleeve stop | Flatten the sleeve after a drawdown > 2× its target monthly vol (≈ $580k) |
| Combination | Equal risk weights across sleeves (test: inverse vol, signal strength) |
| Crude beta limit | Portfolio β to CL kept within ±5% of gross notional (hedge overlay) |

**Evening loop (S1):**
```
σ_level, mean  ← EWMA of deseasonalized same-contract crack   → z
σ_daily        ← EWMA vol of same-contract Δcrack
if flat and |z| > entry_z and regime OK:   enter (short if z>0, long if z<0), size = vol-target units
if in trade and (|z| < exit_z or stop hit or max hold):   exit
if roll date and still in trade:   roll all legs to next month (calendar-spread orders)
weekly:   resize if |target − current| / current > 25%
```

## 6. Backtest design
| Item | Choice |
|---|---|
| Data | EIA C1–C4 daily, 2007-01 → 2024-04-05 |
| Train / validation | 2007–2017 fit, 2018–2020 parameter selection |
| Out-of-sample test | **2021-01 → 2024-04** (untouched until the end) |
| Walk-forward | Re-fit models every 12 months on an expanding window |
| Regime splits | Report backwardation vs contango, and 2008, 2014–16, 2020, 2022 separately |
| Forward paper trading | Run the signals on the live yfinance curve from Nov 2026 until the demo |

## 7. Metrics
- **Return / risk:** annual P&L, Sharpe, Sortino, max drawdown, Calmar, hit rate, avg win/loss, turnover, cost drag.
- **Forecast quality (S3):** RMSE, MAE, directional accuracy vs random walk, Diebold–Mariano test.
- **Hedge quality:** variance reduction %, residual β to crude.
- **Robustness:** parameter heatmaps (lookback × entry z), cost sensitivity, sub-period stability.

## 8. Mapping to the course models
| Course model | Role in the trading program |
|---|---|
| Cost of carry / convenience yield | S2 signal + regime filter for S1/S3 |
| Minimum-variance hedge ratio | Hedge overlay (beta-neutral leg ratios) |
| Regression / RBF forecasting | S3 signal (ML-1) + trade filter on S1/S2 entries (ML-2) |

## 9. Revised research questions (to confirm with the instructor)
1. **Hedging:** Do minimum-variance leg ratios remove more crude-price risk from crack positions than the fixed 3:2:1 ratio, out of sample?
2. **Carry:** Does the convenience-yield regime predict calendar spread returns, and what roll P&L does it produce in backwardation vs contango?
3. **Forecasting:** Does an RBF model using the calendar spread beat a random walk statistically *and* economically (Sharpe after costs)?

## 10. Ownership (proposal task matrix, adapted)
| Member | Piece |
|---|---|
| Aditya (Data Engineer) | Contract calendar, same-contract returns, backtest data feed |
| Dev (Term-Structure Analyst) | S2 carry sleeve, convenience yield, roll P&L |
| Ajitesh (Hedging Analyst) | Hedge overlay, S1 mean-reversion sleeve, risk limits |
| Millicent (Forecasting Analyst) | S3 RBF sleeve, walk-forward, live demo notebook |
