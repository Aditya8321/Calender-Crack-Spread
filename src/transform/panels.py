"""Interim tidy files -> wide processed panels.

data/processed/futures_daily.parquet       CL/RB/HO C1-C4 ($/bbl) + RATE_3M (decimal), 2007 -> 2024-04-05
data/processed/spot_daily.parquet          spot prices ($/bbl) + rates, 2007 -> latest (context only)
data/processed/fundamentals_daily.parquet  weekly EIA stocks, RELEASE-LAGGED, on business days -> latest

Master calendar = EIA CL_C1 trading dates minus NYMEX holidays (EIA repeats stale values on
some holidays in 2018-2019; those rows are dropped). Small gaps are forward-filled (max 3
days) and every filled cell is flagged in a `<col>_ffill` column.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.ingest.common import INTERIM, load_config
from src.reference.contract_calendar import holidays

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
FFILL_LIMIT = 3


def _wide(name: str) -> pd.DataFrame:
    df = pd.read_parquet(INTERIM / f"{name}.parquet")
    return df.pivot_table(index="date", columns="series_key", values="value", aggfunc="last")


def _ffill_flagged(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for c in cols:
        was_na = df[c].isna()
        df[c] = df[c].ffill(limit=FFILL_LIMIT)
        df[f"{c}_ffill"] = was_na & df[c].notna()
    return df


def master_calendar(fut: pd.DataFrame, start: str, end: str) -> pd.DatetimeIndex:
    dates = fut["CL_C1"].dropna().index
    dates = dates[(dates >= start) & (dates <= end)]
    return dates.difference(holidays())


def rates_decimal() -> pd.Series:
    fred = _wide("fred")
    return (fred["RATE_3M"] / 100.0).rename("RATE_3M")


def futures_panel(cfg: dict) -> pd.DataFrame:
    d = cfg["defaults"]
    fut = _wide("eia_futures")
    idx = master_calendar(fut, d["start_date"], d["futures_end_date"])
    cols = [f"{p}_C{i}" for p in ("CL", "RB", "HO") for i in range(1, 5)]
    out = fut.reindex(idx)[cols]
    rate = rates_decimal().reindex(idx.union(rates_decimal().index)).ffill(limit=5).reindex(idx)
    out["RATE_3M"] = rate
    out = _ffill_flagged(out, cols + ["RATE_3M"])
    out.index.name = "date"
    return out


def spot_panel(cfg: dict) -> pd.DataFrame:
    spot = _wide("eia_spot")
    spot = spot.loc[cfg["defaults"]["start_date"]:]
    out = spot.join(rates_decimal(), how="left")
    out.index.name = "date"
    return out


def fundamentals_panel(cfg: dict) -> pd.DataFrame:
    """Weekly stocks keyed by week-ending Friday -> shift to publication date (Wednesday,
    +5 days), then carry forward onto business days. A value is only usable from the
    day it was published."""
    lag = pd.Timedelta(days=cfg.get("ml", {}).get("weekly_release_lag_days", 5))
    wk = _wide("eia_weekly")
    wk.index = wk.index + lag
    wk.index.name = "available_date"
    start = cfg["defaults"]["start_date"]
    bdays = pd.bdate_range(start, max(wk.index.max(), pd.Timestamp.today().normalize()))
    out = wk.reindex(wk.index.union(bdays)).ffill().reindex(bdays)
    out.index.name = "date"
    return out


def run() -> dict[str, pd.DataFrame]:
    cfg = load_config()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    panels = {
        "futures_daily": futures_panel(cfg),
        "spot_daily": spot_panel(cfg),
        "fundamentals_daily": fundamentals_panel(cfg),
    }
    for name, df in panels.items():
        df.to_parquet(PROCESSED / f"{name}.parquet")
        print(f"  {name:20s} {df.shape[0]:6d} rows x {df.shape[1]:2d} cols  "
              f"{df.index.min().date()} -> {df.index.max().date()}")
    return panels


if __name__ == "__main__":
    run()
