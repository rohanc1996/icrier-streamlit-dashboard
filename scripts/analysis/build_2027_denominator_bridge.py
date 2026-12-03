#!/usr/bin/env python3
"""Bridge the 2026 smartphone-base and internet-base AR/VR and Metaverse values.

The 2027 Relative series divides both columns by internet users
(docs/decisions/0011); the frozen 2026 series divides by smartphone users.
This table lets a reader compare the two levels without restating the 2026 CSV:

``*_2026_per_smartphone``  Published 2026 Relative value.
``*_2026_per_internet``    The same value with the 2026 smartphone count
                           swapped for the 2026 internet count. The ratio uses
                           the 2026 Absolute columns, so the PPP leg and the
                           revenue numerator are held fixed.
``*_2027_per_internet``    Published 2027 Relative value (internet base).

Run:  python scripts/analysis/build_2027_denominator_bridge.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

OUT = ROOT / "deliverables" / "2027-internet-denominator" / "bridge-2026-2027.csv"

ARVR = "AR/ VR revenues (millions of USD)"
METAVERSE = "Metaverse revenue (millions of USD)"
INTERNET = "Number of Internet Users (absolute numbers)"
SMARTPHONE = "Number of smartphone users (absolute numbers)"


def main() -> int:
    a26 = load_app_data(ROOT / "data" / "SIDE 2026 - Absolute.csv").numeric_df.set_index("Country")
    r26 = load_app_data(ROOT / "data" / "SIDE 2026 - Relative.csv").numeric_df.set_index("Country")
    r27 = load_app_data(ROOT / "data" / "SIDE 2027 - Relative.csv").numeric_df.set_index("Country")

    switch = a26[SMARTPHONE] / a26[INTERNET]
    out = pd.DataFrame(index=a26.index)
    out.index.name = "Country"
    out["Internet_users_2026"] = a26[INTERNET].astype("Int64")
    out["Smartphone_users_2026"] = a26[SMARTPHONE].astype("Int64")
    out["Smartphone_share_of_internet"] = switch
    for column, prefix in ((ARVR, "ARVR"), (METAVERSE, "Metaverse")):
        out[f"{prefix}_2026_per_smartphone"] = r26[column]
        out[f"{prefix}_2026_per_internet"] = r26[column] * switch
        out[f"{prefix}_2027_per_internet"] = r27[column]

    out = out.sort_index()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, float_format="%.4f")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(out)} rows)")
    print(f"  switch factor: min {switch.min():.3f}  median {switch.median():.3f}  max {switch.max():.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
