#!/usr/bin/env python3
"""Unit and range sanity checks for the 2027 data.

Run:
    ./.venv/bin/python scripts/tests/test_2027_units.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

ABS = ROOT / "data" / "SIDE 2027 - Absolute.csv"
REL = ROOT / "data" / "SIDE 2027 - Relative.csv"

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))


def main() -> int:
    a = load_app_data(ABS).numeric_df.set_index("Country")
    r = load_app_data(REL).numeric_df.set_index("Country")

    def get(df: pd.DataFrame, country: str, column: str) -> float:
        return float(df.at[country, column])

    us = "United States of America"

    check(
        "relative AI users is a percent",
        0 <= get(r, us, "Number of AI users") <= 100,
    )
    check(
        "relative AI investment is percent of GDP",
        0 <= get(r, us, "Total AI Private Investment in Millions") <= 10,
    )
    check(
        "newly funded is per 1,000 LLCs",
        0 <= get(r, us, "Newly Funded AI Companies") <= 1,
    )
    check(
        "internet share is a fraction",
        0 <= get(r, us, "Number of Internet Users (absolute numbers)") <= 1,
    )
    check(
        "smartphone share is a fraction",
        0 <= get(r, us, "Number of smartphone users (million)") <= 1,
    )

    # Range checks on the corrected columns.
    pop = pd.read_csv(ROOT / "data" / "denominators.csv", dtype=str, keep_default_na=False)
    pop["Country"] = pop["Country"].astype(str).str.strip()
    pop = pop.set_index("Country")["Population_2025"].astype(float)
    mobile_pc = a["Mobile Cellular Subscriptions in millions (absolute numbers)"] / pop.reindex(a.index)
    check("mobile subscriptions per capita in 0.5-2.5", mobile_pc.between(0.5, 2.5).all())
    check(
        "smartphone users <= 1.1 x internet users",
        (
            a["Number of smartphone users (million)"]
            <= 1.1 * a["Number of Internet Users (absolute numbers)"]
        ).all(),
    )
    check(
        "relative AI users within 0-100",
        r["Number of AI users"].dropna().between(0, 100).all(),
    )
    check(
        "relative AI investment within 0-10",
        r["Total AI Private Investment in Millions"].dropna().between(0, 10).all(),
    )
    check(
        "newly funded within 0-1",
        r["Newly Funded AI Companies"].dropna().between(0, 1).all(),
    )

    # Columns added to close the Relative gaps (docs/decisions/0014).
    check(
        "relative imports is percent of GDP",
        r["Digitally delivered services (imports)"].dropna().between(0, 100).all(),
    )
    az_col = "Availability zones hosting high AI capability (Tier 1) GPUs"
    check(
        "absolute availability zones is a non-negative count",
        a[az_col].dropna().between(0, 100).all(),
    )
    check(
        "relative availability zones is a 0-100 share",
        r[az_col].dropna().between(0, 100).all(),
    )
    check(
        "relative tech cycle exposure is a percent of GDP",
        r["AI tech cycle trade exposure (% of GDP)"].dropna().between(-5, 10).all(),
    )
    check(
        "relative drones is USD per capita, not million USD",
        r["Drones revenue (millions of USD)"].dropna().between(0, 20).all(),
    )
    check(
        "relative social media for work is a share",
        r[
            "Number of internet users (16-64 years) using social media for work "
            "related activities"
        ].dropna().between(0, 100).all(),
    )

    # RAI conference submissions per 1,000 AI scholarly publications (ADR 0024).
    rai_col = "Responsible AI - Conference Submissions on RAI Topics (Total)"
    ai_pubs = (
        pd.read_csv(ROOT / "data" / "denominators.csv", dtype=str, keep_default_na=False)
        .set_index("Country")["AI_publications_2024"]
        .astype(float)
    )
    check(
        "AI publications denominator covers 71 countries",
        len(ai_pubs) == 71 and ai_pubs.gt(0).all(),
    )
    check(
        "relative RAI submissions is per 1,000 AI publications",
        abs(
            get(r, us, rai_col)
            - get(a, us, rai_col) / ai_pubs.at[us] * 1000
        )
        < 0.0001,
    )
    check(
        "relative RAI submissions coverage matches the numerator",
        int(r[rai_col].notna().sum()) == int(a[rai_col].notna().sum()) == 28,
    )
    check(
        "relative RAI submissions within 0-20 per 1,000",
        r[rai_col].dropna().between(0, 20).all(),
    )

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("PASS" if ok else "FAIL"), name, detail)
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
