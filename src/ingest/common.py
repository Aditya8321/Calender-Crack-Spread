"""Shared helpers for the ingest layer: paths, config, tidy-frame conventions."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
CONFIG = ROOT / "config" / "data_sources.yaml"

TIDY_COLUMNS = ["date", "series_key", "value", "unit", "source", "contract"]
GAL_PER_BBL = 42.0


def load_config() -> dict:
    with open(CONFIG) as f:
        return yaml.safe_load(f)


def pull_stamp() -> str:
    return date.today().strftime("%Y%m%d")


def raw_dir(source: str) -> Path:
    d = RAW / source
    d.mkdir(parents=True, exist_ok=True)
    return d


def to_usd_bbl(value: pd.Series, unit: str) -> tuple[pd.Series, str]:
    """Convert $/gal to $/bbl; leave every other unit untouched."""
    if unit == "usd_gal":
        return value * GAL_PER_BBL, "usd_bbl"
    return value, unit


def tidy(df: pd.DataFrame, series_key: str, unit: str, source: str,
         contract: str | None = None) -> pd.DataFrame:
    """df must have columns [date, value]. Returns the interim tidy schema."""
    out = df[["date", "value"]].dropna().copy()
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    out["value"], unit = to_usd_bbl(out["value"].astype(float), unit)
    out["series_key"] = series_key
    out["unit"] = unit
    out["source"] = source
    out["contract"] = contract
    return out[TIDY_COLUMNS].sort_values("date").reset_index(drop=True)


def write_interim(frames: list[pd.DataFrame], name: str) -> Path:
    INTERIM.mkdir(parents=True, exist_ok=True)
    df = pd.concat(frames, ignore_index=True)
    path = INTERIM / f"{name}.parquet"
    df.to_parquet(path, index=False)
    return path
