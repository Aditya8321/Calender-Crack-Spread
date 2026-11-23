# Crack & Calendar Spread Trading Program

FRE-GY 6921 term project. A **trading house energy-spreads desk** that trades NYMEX crack spreads (CL/RB/HO) and calendar spreads systematically. A hedge overlay strips outright crude exposure so P&L comes from the spreads.

> ⚠ The submitted revised proposal (Nov 22) frames the decision-maker as a refiner. Confirm the switch to the trading-house framing with the instructor. All three course models still apply (see `docs/04_strategy_plan.md` §8–9).

**Phase: data collected (ingest layer done).** Contract calendar → processed panels → strategies → backtest → dashboard come next.

## Get the data
```bash
uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m src.ingest.run_all     # EIA + FRED + yfinance, no API keys
```
This writes raw files to `data/raw/<source>/` (date-stamped) and tidy parquet files in $/bbl to `data/interim/`.
EIA futures stop at 2024-04-05, so the backtest test window is 2021 → 2024-04.

## Planning docs
1. [docs/01_data_sources.md](docs/01_data_sources.md): data sources, verified series IDs, coverage
2. [docs/02_data_scaffolding.md](docs/02_data_scaffolding.md): raw → interim → processed → signals → backtest results
3. [docs/03_dashboard_plan.md](docs/03_dashboard_plan.md): spreads-desk dashboard and demo script
4. [docs/04_strategy_plan.md](docs/04_strategy_plan.md): strategies (S1–S4), hedge overlay, execution, risk, backtest design
5. [config/data_sources.yaml](config/data_sources.yaml): series catalogue, sample splits, strategy parameters

## Next steps
- [x] Ingest scripts (EIA, FRED, yfinance); all series IDs verified
- [ ] Confirm the trading-house framing with the instructor
- [ ] `data/reference/contract_calendar.csv` (expiries 2007–2027); **required for correct backtest P&L**
- [ ] Processed panels: prices, same-contract returns, tradable spreads
- [ ] Signals S1–S3 → hedge overlay → backtest engine
- [ ] Dashboard (Streamlit)
- [ ] Rerun `run_all` daily until the demo for forward paper trading
