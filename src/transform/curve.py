"""Live forward-curve snapshot from yfinance individual contracts.

data/processed/curve_snapshot.parquet   latest as-of curve: product, contract, expiry, days, settle ($/bbl)
data/processed/curve_history.parquet    every live contract's daily history (grows each daily run)
data/processed/live_state.parquet       today's held contract, crack, calendar, convenience yield

Contracts already past expiry, or with no print on the as-of date (stale/illiquid), are
excluded from the snapshot but kept in the history with flags.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ingest.common import INTERIM
from src.reference.contract_calendar import held_index, load as load_calendar
from src.transform.panels import PROCESSED, rates_decimal


def build() -> dict[str, pd.DataFrame]:
    cal = load_calendar()
    raw = pd.read_parquet(INTERIM / "yf_curve.parquet")
    raw["product"] = raw["contract"].str[:2]
    raw["code"] = raw["contract"].str[2:]
    exp_long = cal.melt(id_vars=["code", "delivery"], value_vars=["cl_expiry", "rb_expiry", "ho_expiry"],
                        var_name="p", value_name="expiry")
    exp_long["product"] = exp_long["p"].str[:2].str.upper()
    hist = raw.merge(exp_long[["code", "product", "delivery", "expiry"]], on=["code", "product"], how="left")
    hist = hist.rename(columns={"value": "settle_usd_bbl"})[
        ["date", "product", "contract", "code", "delivery", "expiry", "settle_usd_bbl"]]

    asof = hist["date"].max()
    last_print = hist.groupby("contract")["date"].transform("max")
    hist["expired"] = hist["expiry"] < asof
    hist["stale"] = last_print < asof

    snap = hist[(hist["date"] == asof) & ~hist["expired"]].copy()
    snap["days_to_expiry"] = (snap["expiry"] - asof).dt.days
    snap = snap.sort_values(["product", "expiry"]).reset_index(drop=True)
    snap["slot"] = snap.groupby("product").cumcount() + 1          # C1, C2, ... today
    snap.insert(0, "asof", asof)

    # ---- today's held-contract state (same definitions as the historical panels)
    h = held_index(pd.DatetimeIndex([asof]), cal)[0]
    held_code, far_code = cal["code"].iloc[h], cal["code"].iloc[h + 1]
    px = snap.set_index("contract")["settle_usd_bbl"]
    cl = snap[snap["product"] == "CL"].set_index("slot")
    r = rates_decimal().asof(asof)
    tau = (cl.loc[4, "expiry"] - cl.loc[1, "expiry"]).days / 365.0
    state = pd.DataFrame([{
        "asof": asof,
        "held_code": held_code,
        "next_roll_date": cal["roll_date"].iloc[h],
        "CL_held": px.get(f"CL{held_code}", np.nan),
        "RB_held": px.get(f"RB{held_code}", np.nan),
        "HO_held": px.get(f"HO{held_code}", np.nan),
        "CL_far": px.get(f"CL{far_code}", np.nan),
        "cal_CL_c1_c2": cl.loc[1, "settle_usd_bbl"] - cl.loc[2, "settle_usd_bbl"],
        "cal_CL_c1_c4": cl.loc[1, "settle_usd_bbl"] - cl.loc[4, "settle_usd_bbl"],
        "rate_3m": r,
        "conv_yield_c1_c4": r - np.log(cl.loc[4, "settle_usd_bbl"] / cl.loc[1, "settle_usd_bbl"]) / tau,
    }])
    state["crack_321_held"] = (2 * state.RB_held + state.HO_held - 3 * state.CL_held) / 3
    state["cal_CL_held"] = state.CL_held - state.CL_far
    return {"curve_history": hist, "curve_snapshot": snap, "live_state": state}


def run() -> dict[str, pd.DataFrame]:
    out = build()
    # Append to the existing history: Yahoo drops contracts once they expire, so their
    # past prints only survive if we keep them here.
    hist_path = PROCESSED / "curve_history.parquet"
    if hist_path.exists():
        old = pd.read_parquet(hist_path)
        merged = pd.concat([old, out["curve_history"]], ignore_index=True)
        merged = merged.drop_duplicates(["date", "contract"], keep="last")
        asof = merged["date"].max()
        merged["expired"] = merged["expiry"] < asof
        merged["stale"] = merged.groupby("contract")["date"].transform("max") < asof
        out["curve_history"] = merged.sort_values(["product", "expiry", "date"]).reset_index(drop=True)
    for name, df in out.items():
        df.to_parquet(PROCESSED / f"{name}.parquet", index=False)
    s = out["curve_snapshot"]
    print(f"  curve_snapshot   as of {s['asof'].iloc[0].date()}: "
          + ", ".join(f"{p} {n}" for p, n in s.groupby('product').size().items()) + " contracts")
    return out


if __name__ == "__main__":
    run()
