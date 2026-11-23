# 03 · Project Plan: Refiner Hedge (follows Proposal v2)

**Decision-maker:** risk manager of an independent U.S. refiner, 100,000 bbl/day, locking in the **3:2:1 margin for Jan–Jun 2027** with NYMEX CL, RB, HO futures. Valuation date: late Nov 2026.
Source of truth: [`reports/Revised_Term_Group_Project_Proposal_v2.pdf`](../reports/Revised_Term_Group_Project_Proposal_v2.pdf). Settings: the `course:` block in [`config/data_sources.yaml`](../config/data_sources.yaml).

## Splits (proposal §8)
| Window | Use |
|---|---|
| 2007-01 → 2020-12 | Train (estimate hedge ratios, fit forecasting models) |
| 2021-01 → 2024-04-05 | Out-of-sample test (EIA futures end here) |
| 2018-01 → 2024-04-05 | Section 7 working baseline (to be computed) |
| Nov 2026 → demo | Live: valuation-date strip, convenience yield, recomputed hedge |

---

## Q1 · Hedge ratios & effectiveness (Model 2, owner Ajitesh)
**Question:** how much does a minimum-variance hedge reduce out-of-sample margin variance vs unhedged and naive 3:2:1?

| Step | Data (`data/processed/`) | Output |
|---|---|---|
| Unhedged margin Δ (physical) | `spot_daily`: (2·NYH gasoline + NYH ULSD − 3·WTI)/3 | daily ΔS |
| Futures legs Δ (same contract, rolled 5 bd before CL expiry) | `legs_daily`: `d_CL_held`, `d_RB_held`, `d_HO_held` | ΔF per leg |
| Naive hedge | fixed 1.000 / 0.667 / 0.333 per bbl crude | Var(ΔS − ΔF_naive) |
| Min-variance hedge | OLS ΔS on ΔCL, ΔRB, ΔHO (train) → h* = Σ_FF⁻¹Σ_FM | betas, Var(residual) |
| Time-varying hedge (extension) | rolling 250-day OLS | betas over time |
| Effectiveness | 1 − Var(hedged)/Var(unhedged), train vs test | table + bar chart |
| Basis risk | sd of hedged residual in $/bbl | table |
| Sensitivity | with / without Apr 20–22, 2020 | footnote table |
| **Apply to Jan–Jun 2027** | betas × 100k bbl/day × days per month ÷ 1,000 bbl | **contracts per leg per month** |

Section 7 of the proposal lists these baseline metrics as *to be reported once data integration is complete* (unhedged variance, naive effectiveness, OLS ratios, convenience yield).

## Q2 · Calendar spread & roll cost (Model 1, owner Dev)
**Question:** what net convenience yield does the CL curve imply, and what is the roll gain or loss on a monthly rolled hedge in backwardation vs contango?

| Step | Data | Output |
|---|---|---|
| Net convenience yield, daily 2007–2024 | `spreads_daily.conv_yield_c1_c4` (uses `RATE_3M` + exact expiries) | time series, regime shading |
| Regime | `spreads_daily.regime` (C1−C4 sign) | % of days in each regime |
| Roll gain/loss per roll | `legs_daily` on `held_contracts.is_roll_day`: close old month, open next. Roll yield = old − new price, $/bbl | roll P&L per month |
| Backwardation vs contango | group roll P&L by regime | table: mean, sd, total $/bbl |
| **Valuation date** | `live_state` + `curve_snapshot`: C1−C4 = +$3.33, CY ≈ +21.4% | Jan–Jun 2027 strip, expected roll yield |
| Strip vs stack-and-roll | compare locking each month's contract vs rolling the front month | cost difference, $ for 100k bbl/day |
| Excel fair-value workbook | export strip + carry inputs | `.xlsx` (Dev) |

## Q3 · Forecasting the crack (Model 3, owner Millicent)
**Question:** does the CL calendar spread improve out-of-sample directional forecasts of next-month crack changes, using a **neural network** vs a random walk?

| Item | Choice |
|---|---|
| Frequency | Monthly (month-end) |
| Target | Δ stitched 3:2:1 crack over the next month (`spreads_daily.crack_321_stitched`) |
| Core features | C1−C4 calendar spread, crack level, month dummies (proposal) |
| Optional features | convenience yield, Cushing / distillate stocks vs 5-yr seasonal avg (`fundamentals_daily`, release-lagged) |
| Models | random walk → linear regression → **neural network** (small feed-forward, weight decay, early stopping) |
| Validation | walk-forward, yearly refit, expanding window; test 2021–Apr 2024 |
| Metrics | RMSE, MAE, directional accuracy, Diebold–Mariano vs random walk |
| Key test | **ablation**: with vs without the calendar-spread feature |
| Caveat | ~170 training months, so keep the network small and report honestly |

## Deliverables & milestones (proposal §9)
| Date | Deliverable | Owner |
|---|---|---|
| Mon Nov 30 | Q1 tables, Q2 convenience yield + roll analysis, Q3 models, all figures | Aditya, Dev, Millicent |
| Thu Dec 3 | Report draft, code freeze | Ajitesh, Millicent |
| Mon Dec 7 | Final report, tagged GitHub repo | All |
| Dec 7 / 14 | Slides, live demo rehearsal, backup recording | All |

## Code still to write
```
src/models/hedge.py        Q1: naive, OLS MV, rolling MV, effectiveness, contract sizing
src/models/carry.py        Q2: convenience yield stats, roll P&L by regime, strip vs roll
src/models/forecast.py     Q3: monthly dataset, RW / linear / neural net, walk-forward, ablation
dashboard/                 live demo (docs/04_dashboard_plan.md)
reports/figures/           exported charts
```
