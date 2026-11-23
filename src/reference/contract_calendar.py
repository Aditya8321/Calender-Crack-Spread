"""NYMEX contract calendar for CL, RB, HO: expiries, roll dates, slot lookup.

Rules (NYMEX):
  CL     last trade = 3 business days before the 25th of the month prior to delivery;
         4 business days before if the 25th is not a business day.
  RB/HO  last trade = last business day of the month prior to delivery.
Our roll: all legs move together, 5 business days before the CL expiry of the held month.

Outputs: data/reference/contract_calendar.csv, data/reference/holidays.csv
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.holiday import (AbstractHolidayCalendar, GoodFriday, Holiday,
                                    USLaborDay, USMartinLutherKingJr, USMemorialDay,
                                    USPresidentsDay, USThanksgivingDay, nearest_workday)
from pandas.tseries.offsets import CustomBusinessDay

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "data" / "reference"
MONTH_CODES = "FGHJKMNQUVXZ"

# One-off full-day closures. (Sandy 2012-10-29/30 and 2018-12-05 still produced
# settlements in EIA data, so they are NOT closures for our purposes.)
SPECIAL_CLOSURES = ["2007-01-02"]


def _new_year_observance(d: pd.Timestamp) -> pd.Timestamp | None:
    """Sunday -> Monday; Saturday -> no holiday (exchange stays open Fri Dec 31)."""
    if d.weekday() == 6:
        return d + pd.Timedelta(days=1)
    if d.weekday() == 5:
        return None
    return d


class NymexHolidays(AbstractHolidayCalendar):
    rules = [
        Holiday("NewYear", month=1, day=1, observance=_new_year_observance),
        USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
        Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
        Holiday("IndependenceDay", month=7, day=4, observance=nearest_workday),
        USLaborDay, USThanksgivingDay,
        Holiday("Christmas", month=12, day=25, observance=nearest_workday),
    ]


def holidays(start: str = "2005", end: str = "2030") -> pd.DatetimeIndex:
    h = NymexHolidays().holidays(start, end)
    return h.union(pd.DatetimeIndex(SPECIAL_CLOSURES)).sort_values()


def build(start: str = "2006-01", end: str = "2029-12", roll_bdays: int = 5) -> pd.DataFrame:
    hol = holidays()
    bday = CustomBusinessDay(holidays=hol)
    hol_set = set(hol)

    def is_bday(d: pd.Timestamp) -> bool:
        return d.weekday() < 5 and d not in hol_set

    rows = []
    for dm in pd.period_range(start, end, freq="M"):
        prior = dm - 1
        d25 = pd.Timestamp(prior.year, prior.month, 25)
        cl_exp = d25 - (3 if is_bday(d25) else 4) * bday
        rbho_exp = pd.Timestamp(prior.year, prior.month, 1) + pd.offsets.MonthEnd(0)
        while not is_bday(rbho_exp):
            rbho_exp -= pd.Timedelta(days=1)
        code = f"{MONTH_CODES[dm.month - 1]}{dm.year % 100:02d}"
        rows.append(dict(
            delivery=str(dm), code=code,
            cl_contract=f"CL{code}", rb_contract=f"RB{code}", ho_contract=f"HO{code}",
            cl_expiry=cl_exp, rb_expiry=rbho_exp, ho_expiry=rbho_exp,
            roll_date=cl_exp - roll_bdays * bday,
        ))
    return pd.DataFrame(rows)


def load() -> pd.DataFrame:
    cal = pd.read_csv(REF / "contract_calendar.csv",
                      parse_dates=["cl_expiry", "rb_expiry", "ho_expiry", "roll_date"])
    return cal


# ---------------------------------------------------------------- slot lookups
def c1_index(dates: pd.DatetimeIndex, cal: pd.DataFrame, product: str) -> np.ndarray:
    """Row index (into cal) of the contract that is C1 on each date for `product`.
    A contract is C1 through its expiry day inclusive (matches EIA's convention)."""
    exp = cal[f"{product.lower()}_expiry"].to_numpy(dtype="datetime64[ns]")
    return np.searchsorted(exp, dates.to_numpy(dtype="datetime64[ns]"), side="left")


def held_index(dates: pd.DatetimeIndex, cal: pd.DataFrame) -> np.ndarray:
    """Row index of the delivery month held at the close of each date.
    We switch to the next month ON the roll date (close old / open new at that settle)."""
    roll = cal["roll_date"].to_numpy(dtype="datetime64[ns]")
    return np.searchsorted(roll, dates.to_numpy(dtype="datetime64[ns]"), side="right")


def run() -> pd.DataFrame:
    REF.mkdir(parents=True, exist_ok=True)
    cal = build()
    cal.to_csv(REF / "contract_calendar.csv", index=False, date_format="%Y-%m-%d")
    pd.DataFrame({"date": holidays()}).to_csv(REF / "holidays.csv", index=False,
                                              date_format="%Y-%m-%d")
    print(f"  contract calendar: {len(cal)} delivery months {cal.delivery.iloc[0]} -> "
          f"{cal.delivery.iloc[-1]}")
    return cal


if __name__ == "__main__":
    run()
