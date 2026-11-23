"""Run every downloader:  python -m src.ingest.run_all  (from the project root)."""
from __future__ import annotations

import traceback

from . import eia, fred, yf_futures


def main() -> int:
    failed = []
    for name, mod in [("EIA", eia), ("FRED", fred), ("yfinance", yf_futures)]:
        print(f"[{name}]")
        try:
            mod.run()
        except Exception:  # keep going so one bad source doesn't block the rest
            traceback.print_exc()
            failed.append(name)
    print("FAILED: " + ", ".join(failed) if failed else "All sources downloaded.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
