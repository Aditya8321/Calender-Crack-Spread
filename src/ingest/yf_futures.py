"""yfinance ingest: continuous front-month series + today's forward curve.

Yahoo only serves *live* individual contracts, so the curve part is a snapshot
(each live contract's own history, from listing to today). Expired contracts
return nothing.

Raw:     data/raw/yfinance/continuous_<YYYYMMDD>.csv, curve_<YYYYMMDD>.csv
Interim: data/interim/yf_continuous.parquet, yf_curve.parquet
"""
from __future__ import annotations

import logging
from datetime import date

import pandas as pd
import yfinance as yf

from .common import load_config, pull_stamp, raw_dir, tidy, write_interim

logging.getLogger("yfinance").setLevel(logging.CRITICAL)


def _close_panel(tickers: list[str], **kw) -> pd.DataFrame:
    """Wide frame of Close prices, one column per ticker (empty tickers dropped)."""
    data = yf.download(tickers, progress=False, auto_adjust=False,
                       group_by="column", threads=True, **kw)
    if data.empty:
        return pd.DataFrame()
    close = data["Close"]
    if isinstance(close, pd.Series):
        close = close.to_frame(tickers[0])
    return close.dropna(axis=1, how="all")


def continuous(cfg: dict) -> list[pd.DataFrame]:
    spec = cfg["continuous"]
    tickers = [s["ticker"] for s in spec.values()]
    close = _close_panel(tickers, start="2000-01-01")
    close.to_csv(raw_dir("yfinance") / f"continuous_{pull_stamp()}.csv")
    frames = []
    for key, s in spec.items():
        df = close[s["ticker"]].rename("value").rename_axis("date").reset_index()
        t = tidy(df, key, s["unit"], "yfinance")
        print(f"  yf   {key:15s} {s['ticker']:12s} {len(t):6d} rows "
              f"{t.date.min().date()} -> {t.date.max().date()}")
        frames.append(t)
    write_interim(frames, "yf_continuous")
    return frames


def curve_tickers(root: str, months_out: int, codes: dict, pattern: str,
                  start: date) -> dict[str, str]:
    """{ticker: contract_code} for the next `months_out` delivery months."""
    out = {}
    y, m = start.year, start.month
    for _ in range(months_out + 1):
        code = f"{root}{codes[m]}{y % 100:02d}"
        out[pattern.format(root=root, month_code=codes[m], yy=f"{y % 100:02d}")] = code
        m += 1
        if m > 12:
            m, y = 1, y + 1
    return out


def curve(cfg: dict) -> list[pd.DataFrame]:
    codes = {int(k): v for k, v in cfg["month_codes"].items()}
    frames, raw_parts = [], []
    for root, spec in cfg["curve"].items():
        tick_map = curve_tickers(root, spec["months_out"], codes,
                                 cfg["contract_pattern"], date.today())
        close = _close_panel(list(tick_map), period="max")
        print(f"  yf   curve {root}: {close.shape[1]}/{len(tick_map)} live contracts found")
        for ticker in close.columns:
            contract = tick_map[ticker]
            df = close[ticker].rename("value").rename_axis("date").reset_index()
            frames.append(tidy(df, f"{root}_CONTRACT", spec["unit"], "yfinance", contract))
        raw_parts.append(close)
    pd.concat(raw_parts, axis=1).to_csv(raw_dir("yfinance") / f"curve_{pull_stamp()}.csv")
    write_interim(frames, "yf_curve")
    return frames


def run() -> None:
    cfg = load_config()["yfinance"]
    continuous(cfg)
    curve(cfg)


if __name__ == "__main__":
    run()
