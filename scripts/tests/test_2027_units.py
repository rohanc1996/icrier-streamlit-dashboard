#!/usr/bin/env python3
"""Regression checks for the 2027 header-unit corrections (ADR 0012).

Run:
    ./.venv/bin/python scripts/tests/test_2027_units.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

ABS = ROOT / "data" / "SIDE 2027 - Absolute.csv"
REL = ROOT / "data" / "SIDE 2027 - Relative.csv"

NEW_ABS = {
    "Mobile Cellular Subscriptions (absolute numbers)",
    "Number of smartphone users (absolute numbers)",
    "% of social media users aged 16+ using social media for work-related activities",
    "Consumer Spend on Mobile Apps (thousands USD)",
    "Number of users of digital health applications (millions)",
    "Number of e-commerce users (millions)",
    "Number of video on demand users (millions)",
    "Digitally delivered services (imports, million USD)",
    "Digitally delivered services (exports, million USD)",
    "ICT Goods imports (million USD)",
    "ICT Goods exports (million USD)",
}

OLD_ABS = {
    "Mobile Cellular Subscriptions in millions (absolute numbers)",
    "Number of smartphone users (million)",
    "Number of internet users (16-64 years) using social media for work related activities",
    "Consumer Spend on Mobile Apps (millions USD)",
    "Number of users of digital health applications",
    "Number of e-commerce users",
    "Number of video on demand users",
    "Digitally delivered services (imports)",
    "Digitally delivered services (exports)",
    "ICT Goods imports",
    "ICT Goods exports",
}

NEW_REL = {
    "% of population using AI",
    "AI private investment (% of GDP)",
    "Consumer spend per internet user on mobile apps (USD PPP)",
    "Share of population using the internet",
    "Share of population using smartphones",
    "Newly Funded AI Companies per 1,000 LLCs",
    "Number of Start-ups per 1,000 LLCs",
}

OLD_REL = {
    "Number of AI users",
    "Total AI Private Investment in Millions",
    "Consumer Spend per internet user on Mobile Apps (millions USD)  PPP per internet user",
    "% of population using the internet",
    "% of population using smartphones users",
    "Newly Funded AI Companies",
    "Number of Start-ups per limited liability company",
}

checks: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))


def raw_headers(path: Path) -> list[str]:
    return list(pd.read_csv(path, dtype=str, keep_default_na=False, nrows=0).columns)


def main() -> int:
    ah = set(raw_headers(ABS))
    rh = set(raw_headers(REL))

    for h in sorted(NEW_ABS):
        check(f"absolute new header: {h[:48]}", h in ah)
    for h in sorted(OLD_ABS):
        check(f"absolute old header absent: {h[:48]}", h not in ah)
    for h in sorted(NEW_REL):
        check(f"relative new header: {h[:48]}", h in rh)
    for h in sorted(OLD_REL):
        check(f"relative old header absent: {h[:48]}", h not in rh)

    a = load_app_data(ABS).numeric_df.set_index("Country")
    r = load_app_data(REL).numeric_df.set_index("Country")

    def get(df: pd.DataFrame, country: str, column: str) -> float:
        return float(df.at[country, column])

    us = "United States of America"
    china = "China"

    check(
        "mobile subscriptions still raw counts",
        get(a, china, "Mobile Cellular Subscriptions in millions (absolute numbers)") == 1_869_490_300,
    )
    check(
        "smartphone users still raw counts",
        get(a, china, "Number of smartphone users (million)") == 1_183_348_418,
    )
    check(
        "consumer spend converted to canonical millions",
        abs(get(a, us, "Consumer Spend on Mobile Apps (millions USD)") - 4_980.66425) < 1e-6,
    )
    check(
        "relative consumer spend is USD per user",
        abs(get(r, us, "Consumer Spend on Mobile Apps (millions USD)") - 14.855) < 1e-6,
    )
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
    check(
        "relative AI human capital is a 0-100 index",
        r["AI Human Capital"].dropna().between(0, 100).all(),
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

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("PASS" if ok else "FAIL"), name, detail)
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
