"""Held-contract mapping + same-contract (stitched) crack and calendar series.

Logic (see docs/02 and docs/04):
  * held(t)     = delivery month held at the close of day t (switches ON the roll date,
                  5 business days before that month's CL expiry; all legs together).
  * slot_P(k,t) = EIA column (C1..C4) where contract k of product P sits on day t:
                  slot = k - c1_P(t) + 1, c1_P(t) = earliest contract not yet expired.
  * Δ(t)        = value of contract held(t-1) on day t  -  same contract on day t-1
                  (so a roll day's change is on the contract being closed).
  * stitched    = running sum of Δ, shifted so the last point equals the actual held level.

Outputs (data/processed/):
  held_contracts.parquet   date, held code, roll flag, per-leg slots
  legs_daily.parquet       held-contract price + same-contract Δ per leg (CL/RB/HO near, CL far)
  spreads_daily.parquet    crack 3:2:1 + CL calendar (held level, Δ, stitched, naive C1 for audit)
                           + market-state signal inputs (C1-C2, C1-C4, convenience yield)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.reference.contract_calendar import c1_index, held_index, load as load_calendar
# NOTE: per-leg C1 labels come from eia_c1_index (exchange rule + detected EIA label shifts).
from src.transform.panels import PROCESSED

PRODUCTS = ("CL", "RB", "HO")
CRACK_W = {"RB": 2.0, "HO": 1.0, "CL": -3.0}   # 3:2:1, divided by 3 -> $/bbl crude


def _price_of(fut: pd.DataFrame, product: str, contract_idx: np.ndarray,
              c1_idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Price of `contract_idx` for `product` on each row, read from the right EIA column."""
    slot = contract_idx - c1_idx + 1
    cols = np.stack([fut[f"{product}_C{i}"].to_numpy() for i in range(1, 5)], axis=1)
    ok = (slot >= 1) & (slot <= 4)
    px = np.full(len(fut), np.nan)
    rows = np.arange(len(fut))[ok]
    px[ok] = cols[rows, slot[ok] - 1]
    return px, np.where(ok, slot, 0)


def eia_c1_index(fut: pd.DataFrame, cal: pd.DataFrame, product: str,
                 window: int = 3) -> tuple[np.ndarray, list[dict]]:
    """C1 contract index as EIA actually labels it.

    The exchange rule gives the expiry date, but EIA sometimes moves its C1 label one
    trading day earlier or later. For each expiry we test shifting the label switch by
    -1 / 0 / +1 trading days and keep the shift under which the next two contracts'
    prices are most continuous (smallest summed |same-contract Δ| around the switch).
    """
    dates = fut.index
    c1 = c1_index(dates, cal, product).copy()
    cols = np.stack([fut[f"{product}_C{i}"].to_numpy() for i in range(1, 5)], axis=1)
    switch_pos = np.flatnonzero(np.r_[False, c1[1:] != c1[:-1]])   # first day of new C1
    adjustments = []

    def cost(c1_arr: np.ndarray, lo: int, hi: int, ks: tuple[int, int]) -> float:
        total = 0.0
        for t in range(max(lo, 1), hi):
            for k in ks:
                s_t, s_y = k - c1_arr[t] + 1, k - c1_arr[t - 1] + 1
                if 1 <= s_t <= 4 and 1 <= s_y <= 4:
                    total += abs(cols[t, s_t - 1] - cols[t - 1, s_y - 1])
        return total

    for pos in switch_pos:
        new_c1 = c1[pos]
        ks = (new_c1, new_c1 + 1)
        lo, hi = pos - window, min(pos + window + 1, len(dates))
        best_shift, best_cost = 0, cost(c1, lo, hi, ks)
        base_cost = best_cost
        for shift in (-1, 1):
            cand = c1.copy()
            if shift == -1 and pos - 1 >= 0:
                cand[pos - 1] = new_c1                    # EIA switched one day early
            elif shift == 1 and pos + 1 < len(dates):
                cand[pos] = new_c1 - 1                    # EIA switched one day late
            else:
                continue
            c = cost(cand, lo, hi, ks)
            if c < best_cost * 0.6 and base_cost - c > 0.25:   # clear improvement only
                best_shift, best_cost = shift, c
        if best_shift == -1:
            c1[pos - 1] = new_c1
        elif best_shift == 1:
            c1[pos] = new_c1 - 1
        if best_shift:
            adjustments.append({"product": product, "rule_first_day": str(dates[pos].date()),
                                "shift_days": best_shift})
    return c1, adjustments


def _stitch(delta: pd.Series, level: pd.Series) -> pd.Series:
    cum = delta.fillna(0.0).cumsum()
    return cum - cum.iloc[-1] + level.iloc[-1]


def build(fut: pd.DataFrame, cal: pd.DataFrame) -> dict[str, pd.DataFrame]:
    dates = fut.index
    held = held_index(dates, cal)
    held_prev = np.r_[held[0], held[:-1]]           # contract carried into day t
    c1, adjustments = {}, []
    for p in PRODUCTS:
        c1[p], adj = eia_c1_index(fut, cal, p)
        adjustments += adj
    c1_prev = {p: np.r_[c1[p][0], c1[p][:-1]] for p in PRODUCTS}
    prev_rows = np.r_[0, np.arange(len(dates) - 1)]  # row index of t-1

    def same_contract(product: str, offset: int = 0):
        """(level of held(t)+offset at t, Δ of held(t-1)+offset from t-1 to t, slot today)."""
        level, slot = _price_of(fut, product, held + offset, c1[product])
        today, _ = _price_of(fut, product, held_prev + offset, c1[product])
        # same contract on t-1: read row t-1 with t-1's c1
        prev_fut = fut.iloc[prev_rows]
        yday, _ = _price_of(prev_fut, product, held_prev + offset, c1_prev[product])
        delta = today - yday
        delta[0] = np.nan
        return level, delta, slot

    legs, held_tbl = {}, {
        "held_code": cal["code"].to_numpy()[held],
        "held_delivery": cal["delivery"].to_numpy()[held],
        "is_roll_day": np.r_[False, held[1:] != held[:-1]],
        "next_roll_date": cal["roll_date"].to_numpy()[held],
    }
    for p in PRODUCTS:
        lvl, d, slot = same_contract(p)
        legs[f"{p}_held"], legs[f"d_{p}_held"] = lvl, d
        held_tbl[f"{p}_slot"] = slot
    # calendar far leg = next CL month
    lvl, d, slot = same_contract("CL", offset=1)
    legs["CL_far"], legs["d_CL_far"] = lvl, d
    held_tbl["CL_far_slot"] = slot

    legs = pd.DataFrame(legs, index=dates)
    held_tbl = pd.DataFrame(held_tbl, index=dates)

    # ---- spreads
    s = pd.DataFrame(index=dates)
    s["crack_321_held"] = sum(w * legs[f"{p}_held"] for p, w in CRACK_W.items()) / 3
    s["d_crack_321"] = sum(w * legs[f"d_{p}_held"] for p, w in CRACK_W.items()) / 3
    s["crack_321_stitched"] = _stitch(s["d_crack_321"], s["crack_321_held"])
    s["crack_321_naive_c1"] = (2 * fut["RB_C1"] + fut["HO_C1"] - 3 * fut["CL_C1"]) / 3

    s["cal_CL_held"] = legs["CL_held"] - legs["CL_far"]            # near - far
    s["d_cal_CL"] = legs["d_CL_held"] - legs["d_CL_far"]
    s["cal_CL_stitched"] = _stitch(s["d_cal_CL"], s["cal_CL_held"])

    # ---- market-state inputs (straight from EIA columns; describe the curve, not a position)
    s["cal_CL_c1_c2"] = fut["CL_C1"] - fut["CL_C2"]
    s["cal_CL_c1_c4"] = fut["CL_C1"] - fut["CL_C4"]
    exp = cal["cl_expiry"].to_numpy(dtype="datetime64[ns]")
    t1 = pd.to_datetime(exp[c1["CL"]])
    t4 = pd.to_datetime(exp[np.minimum(c1["CL"] + 3, len(exp) - 1)])
    tau = (t4 - t1).days.to_numpy() / 365.0
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = (fut["CL_C4"] / fut["CL_C1"]).to_numpy()
        cy = fut["RATE_3M"].to_numpy() - np.log(np.where(ratio > 0, ratio, np.nan)) / tau
    s["conv_yield_c1_c4"] = cy                                      # annualized, decimal
    s["regime"] = np.where(s["cal_CL_c1_c4"] > 0, "backwardation", "contango")
    s["is_roll_day"] = held_tbl["is_roll_day"]
    s["held_code"] = held_tbl["held_code"]

    for df in (legs, held_tbl, s):
        df.index.name = "date"
    adj = pd.DataFrame(adjustments, columns=["product", "rule_first_day", "shift_days"])
    return {"held_contracts": held_tbl, "legs_daily": legs, "spreads_daily": s,
            "eia_switch_adjustments": adj}


def run() -> dict[str, pd.DataFrame]:
    fut = pd.read_parquet(PROCESSED / "futures_daily.parquet")
    out = build(fut, load_calendar())
    for name, df in out.items():
        df.to_parquet(PROCESSED / f"{name}.parquet")
        print(f"  {name:16s} {df.shape[0]:6d} rows x {df.shape[1]:2d} cols")
    return out


if __name__ == "__main__":
    run()
