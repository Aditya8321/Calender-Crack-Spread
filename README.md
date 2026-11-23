# Crack & Calendar Spread Trading Program

FRE-GY 6921 term project. A **trading house energy-spreads desk** that trades NYMEX crack spreads (CL/RB/HO) and calendar spreads systematically. A hedge overlay strips outright crude exposure so P&L comes from the spreads.

> ⚠ The submitted revised proposal (Nov 22) frames the decision-maker as a refiner. Confirm the switch to the trading-house framing with the instructor. All three course models still apply (see `docs/04_strategy_plan.md` §8–9).

**Phase: data layer done** (ingest → contract calendar → processed + stitched panels → live curve → QA). Strategies → backtest → dashboard come next.

## Build the data
```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m src.build_all                 # download everything + rebuild all files
.venv/bin/python -m src.build_all --skip-ingest   # rebuild from data already on disk
```
No API keys are needed. Run it daily after 2:30 pm ET to keep the live curve history growing.
EIA futures stop at 2024-04-05, so the backtest test window is 2021 → 2024-04.

## Data files
| File | What |
|---|---|
| `data/raw/<source>/` | Untouched downloads, date-stamped |
| `data/interim/*.parquet` | Tidy long format, $/bbl |
| `data/reference/contract_calendar.csv` | CL/RB/HO expiries + roll dates, 2006-01 → 2029-12 |
| `data/reference/holidays.csv` | NYMEX holidays used for business-day math |
| `data/processed/futures_daily.parquet` | CL/RB/HO C1–C4 + 3M rate, 2007 → 2024-04 (ffill flagged) |
| `data/processed/held_contracts.parquet` | Held month each day, roll flags, which EIA column each leg is in |
| `data/processed/legs_daily.parquet` | Held-contract prices + same-contract daily Δ per leg (for P&L, hedge ratios) |
| `data/processed/spreads_daily.parquet` | **Crack 3:2:1 + CL calendar**: held level, Δ, stitched, naive (audit), C1−C2, C1−C4, convenience yield, regime |
| `data/processed/fundamentals_daily.parquet` | Weekly EIA stocks, release-lagged (+5 days), on business days |
| `data/processed/spot_daily.parquet` | Spot prices (context) |
| `data/processed/curve_snapshot.parquet` · `curve_history.parquet` · `live_state.parquet` | Today's yfinance curve, contract histories, today's held crack/calendar/CY |
| `data/processed/data_health.json` · `reports/data_health.md` | QA results |

## Planning docs
1. [docs/01_data_sources.md](docs/01_data_sources.md): data sources, verified series IDs, coverage
2. [docs/02_data_scaffolding.md](docs/02_data_scaffolding.md): raw → interim → processed → signals → backtest results
3. [docs/03_dashboard_plan.md](docs/03_dashboard_plan.md): spreads-desk dashboard and demo script
4. [docs/04_strategy_plan.md](docs/04_strategy_plan.md): strategies (S1–S4), hedge overlay, execution, risk, backtest design
5. [config/data_sources.yaml](config/data_sources.yaml): series catalogue, sample splits, strategy parameters

## Next steps
- [x] Ingest scripts (EIA, FRED, yfinance); all series IDs verified
- [ ] Confirm the trading-house framing with the instructor
- [x] `data/reference/contract_calendar.csv` (2006–2029), checked against EIA label switches
- [x] Processed panels: prices, same-contract returns, stitched crack + calendar, live curve, QA
- [ ] Signals S1–S3 → hedge overlay → backtest engine
- [ ] Dashboard (Streamlit)
- [ ] Rerun `run_all` daily until the demo for forward paper trading
