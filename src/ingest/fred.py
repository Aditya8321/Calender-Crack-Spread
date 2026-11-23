"""FRED ingest: no-key CSV endpoint.

Raw:     data/raw/fred/<ID>_<YYYYMMDD>.csv
Interim: data/interim/fred.parquet   (rates stay in percent; convert in transform)
"""
from __future__ import annotations

import io

import pandas as pd
import requests

from .common import load_config, pull_stamp, raw_dir, tidy, write_interim


def download(series_id: str, url_tmpl: str) -> pd.DataFrame:
    # Note: FRED drops requests with unusual User-Agent strings; keep the library default.
    resp = requests.get(url_tmpl.format(id=series_id), timeout=60)
    resp.raise_for_status()
    (raw_dir("fred") / f"{series_id}_{pull_stamp()}.csv").write_bytes(resp.content)
    df = pd.read_csv(io.BytesIO(resp.content))
    df.columns = ["date", "value"]
    df["value"] = pd.to_numeric(df["value"], errors="coerce")  # "." = missing
    return df


def run() -> list[pd.DataFrame]:
    cfg = load_config()["fred"]
    frames = []
    for key, spec in cfg["series"].items():
        t = tidy(download(spec["id"], cfg["csv_url"]), key, spec["unit"], "fred")
        print(f"  fred {key:15s} {spec['id']:12s} {len(t):6d} rows "
              f"{t.date.min().date()} -> {t.date.max().date()}")
        frames.append(t)
    write_interim(frames, "fred")
    return frames


if __name__ == "__main__":
    run()
