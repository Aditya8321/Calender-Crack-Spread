"""Full data build:  python -m src.build_all [--skip-ingest]

ingest (EIA, FRED, yfinance) -> contract calendar -> processed panels -> stitched spreads
-> live curve snapshot -> data-health report.
"""
from __future__ import annotations

import sys

from src.ingest import run_all as ingest
from src.reference import contract_calendar
from src.transform import curve, panels, qa, stitch


def main() -> int:
    if "--skip-ingest" not in sys.argv:
        print("[ingest]")
        if ingest.main() != 0:
            print("ingest had failures; continuing with what is on disk")
    for name, mod in [("reference", contract_calendar), ("panels", panels),
                      ("stitch", stitch), ("curve", curve)]:
        print(f"[{name}]")
        mod.run()
    print("[qa]  -> data/processed/data_health.json, reports/data_health.md")
    qa.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
