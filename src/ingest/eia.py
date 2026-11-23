"""EIA ingest: no-key Excel history files from eia.gov/dnav.

Raw:     data/raw/eia/<ID>_<freq>_<YYYYMMDD>.xls   (exact download)
Interim: data/interim/eia_futures.parquet, eia_spot.parquet, eia_weekly.parquet
"""
from __future__ import annotations

import warnings

import pandas as pd
import requests

from .common import load_config, pull_stamp, raw_dir, tidy, write_interim

warnings.filterwarnings("ignore", message=".*xlrd engine is deprecated.*")


def download(series_id: str, freq: str, url_tmpl: str) -> pd.DataFrame:
    url = url_tmpl.format(id=series_id, freq=freq)
    resp = requests.get(url, timeout=60, headers={"User-Agent": "research-data-client"})
    resp.raise_for_status()
    path = raw_dir("eia") / f"{series_id}_{freq}_{pull_stamp()}.xls"
    path.write_bytes(resp.content)
    # Sheet "Data 1": 2 title rows, then header row [Date, <description>]
    df = pd.read_excel(path, sheet_name="Data 1", header=2, engine="xlrd")
    df.columns = ["date", "value"]
    return df


def run() -> dict[str, pd.DataFrame]:
    cfg = load_config()["eia"]
    out = {}
    for group in ("futures", "spot", "weekly"):
        frames = []
        for key, spec in cfg[group].items():
            df = download(spec["id"], spec["freq"], cfg["xls_url"])
            t = tidy(df, key, spec["unit"], "eia")
            print(f"  eia {key:15s} {spec['id']:28s} {len(t):6d} rows "
                  f"{t.date.min().date()} -> {t.date.max().date()}")
            frames.append(t)
        out[group] = frames
        write_interim(frames, f"eia_{group}")
    return out


if __name__ == "__main__":
    run()
