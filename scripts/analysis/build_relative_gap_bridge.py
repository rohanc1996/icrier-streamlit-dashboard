#!/usr/bin/env python3
"""Bridge the 2026 and 2027 Relative values for the two proxy columns.

Writes ``deliverables/2027-relative-gaps/bridge-2026-2027.csv``: for every
country, the published 2026 value, the same 2026 value recomputed with the 2027
recipe, and the 2027 value.  Drones can be recomputed both ways; the social
media column cannot, because ADR 0012 restated its 2027 base from a count of
internet users aged 16-64 to a percent of social-media users aged 16+.

Run from the repo root:
    ./.venv/bin/python scripts/analysis/build_relative_gap_bridge.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

OUT = ROOT / "deliverables" / "2027-relative-gaps" / "bridge-2026-2027.csv"

DRONES = "Drones revenue (millions of USD)"
SOCIAL = (
    "Number of internet users (16-64 years) using social media for work related "
    "activities"
)


def fmt(value: float | None) -> str:
    if value is None or value != value:  # NaN
        return ""
    return f"{value:.6g}"


def main() -> int:
    import pandas as pd

    abs26 = load_app_data(ROOT / "data" / "SIDE 2026 - Absolute.csv").numeric_df.set_index("Country")
    rel26 = load_app_data(ROOT / "data" / "SIDE 2026 - Relative.csv").numeric_df.set_index("Country")
    rel27 = load_app_data(ROOT / "data" / "SIDE 2027 - Relative.csv").numeric_df.set_index("Country")
    den = pd.read_csv(ROOT / "data" / "denominators.csv").set_index("Country")
    pop = den["Population_2025"].astype(float)

    rows = [
        [
            "country",
            "indicator",
            "published_2026",
            "derived_2026_2027_recipe",
            "value_2027",
            "note",
        ]
    ]
    for country in rel27.index:
        published = rel26.at[country, DRONES] if country in rel26.index else None
        numerator = abs26.at[country, DRONES] if country in abs26.index else None
        denominator = pop.get(country)
        derived = None
        if numerator is not None and numerator == numerator and denominator:
            derived = float(numerator) * 1e6 / float(denominator)
        rows.append(
            [
                country,
                "Drones revenue per capita (USD)",
                fmt(published),
                fmt(derived),
                fmt(rel27.at[country, DRONES]),
                "2026 column's implied denominator is not population of the same numerator",
            ]
        )

    for country in rel27.index:
        published = rel26.at[country, SOCIAL] if country in rel26.index else None
        rows.append(
            [
                country,
                "Social media for work (% of users)",
                fmt(published),
                "",
                fmt(rel27.at[country, SOCIAL]),
                "base changed: 2026 = 16-64 internet users, 2027 = social-media users aged 16+ (ADR 0012)",
            ]
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    print(f"wrote {OUT.relative_to(ROOT)} ({len(rows) - 1} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
