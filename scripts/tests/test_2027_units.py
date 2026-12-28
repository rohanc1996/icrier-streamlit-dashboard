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

    # Start-ups per 1,000 LLCs from the WB LLC workbook, latest year per
    # country (ADR 0027).
    den = pd.read_csv(ROOT / "data" / "denominators.csv", dtype=str, keep_default_na=False)
    den["Country"] = den["Country"].astype(str).str.strip()
    den = den.set_index("Country")
    llc_count = pd.to_numeric(den["LLC_count"].replace("", pd.NA))
    llc_year = pd.to_numeric(den["LLC_source_year"].replace("", pd.NA))
    check(
        "LLC denominator covers 63/71 countries",
        int((den["LLC_count"].str.strip() != "").sum()) == 63,
    )
    check(
        "LLC denominator years are present and within 2016-2024",
        llc_count.dropna().gt(0).all()
        and llc_year.dropna().between(2016, 2024).all(),
    )
    check(
        "19 LLC counts are older than 2024",
        int(llc_year.lt(2024).sum()) == 19,
    )
    startups_rel = r["Number of Start-ups"]
    startups_abs = a["Number of Start-ups"]
    expected = startups_abs / (llc_count / 1000)
    check(
        "relative start-ups per 1,000 LLCs covers 63 countries",
        int(startups_rel.notna().sum()) == 63,
    )
    check(
        "relative start-ups equals absolute x 1000 / LLC",
        (startups_rel.dropna() - expected.reindex(startups_rel.dropna().index)).abs().max()
        < 1e-3,
    )
    check(
        "relative start-ups formula spot-check (India, 2024 LLC)",
        abs(get(r, "India", "Number of Start-ups") - 811818 * 1000 / 1831570) < 1e-3,
    )

    # Smart-grid patents, 2000-2025 cumulative count and share of enabling
    # patents from the IRENA INSPIRE workbook (ADR 0028).
    sg_abs_col = "Patents filed (2000-2025) in Smart Grids"
    sg_rel_col = "Patents filed (2000-2024) in Smart Grids"
    sg_src = pd.read_csv(
        ROOT / "data" / "2027 individual indicators" / "smart_grid_patents_2027.csv",
        dtype=str,
        keep_default_na=False,
    ).set_index("Country")
    sg_count = pd.to_numeric(
        sg_src["Smart Grid Patents (2000-2025)"].replace("", pd.NA)
    )
    sg_enabling = pd.to_numeric(
        sg_src["Total Enabling Patents (2000-2025)"].replace("", pd.NA)
    )
    check(
        "absolute smart-grid patents covers 70 countries",
        int(a[sg_abs_col].notna().sum()) == 70,
    )
    check(
        "relative smart-grid share covers 60 countries",
        int(r[sg_rel_col].notna().sum()) == 60,
    )
    check(
        "absolute smart-grid patents are non-negative counts",
        a[sg_abs_col].dropna().between(0, 100000).all(),
    )
    check(
        "relative smart-grid share is within 0-100",
        r[sg_rel_col].dropna().between(0, 100).all(),
    )
    aligned_abs = sg_count.reindex(a.index)
    check(
        "absolute smart-grid equals the source counts",
        ((a[sg_abs_col] - aligned_abs).abs().fillna(0) < 1e-9).all()
        and (a[sg_abs_col].notna() == aligned_abs.notna()).all(),
    )
    expected_share = (sg_count / sg_enabling * 100).reindex(r.index)
    check(
        "relative smart-grid share equals count / enabling x 100",
        (
            (r[sg_rel_col] - expected_share).abs().fillna(0) < 1e-6
        ).all()
        and (r[sg_rel_col].notna() == expected_share.notna()).all(),
    )
    check(
        "smart-grid share is blank where the enabling denominator is zero",
        r.loc[
            sg_enabling.reindex(sg_src.index).eq(0).reindex(r.index).fillna(False),
            sg_rel_col,
        ].isna().all(),
    )
    check(
        "Viet Nam has no smart-grid values in either edition",
        pd.isna(a.at["Viet Nam", sg_abs_col])
        and pd.isna(r.at["Viet Nam", sg_rel_col]),
    )
    check(
        "2027 smart-grid friendly label names the 2000-2025 window",
        load_app_data(ABS).friendly_names.get(sg_abs_col)
        == "Smart-grid patents (2000-2025)",
    )

    # Energy start-ups, 2026 vintage carried forward with 7 corrected shares
    # and products from corrected startup data.xlsx (ADR 0031).
    es_col = "Number of energy and digital startups"
    es_src = pd.read_csv(
        ROOT / "data" / "2027 individual indicators" / "energy_startups_2027.csv",
        dtype=str,
        keep_default_na=False,
    ).set_index("Country")
    es_abs_src = pd.to_numeric(
        es_src[es_col].replace("", pd.NA), errors="coerce"
    ).reindex(a.index)
    es_rel_src = pd.to_numeric(
        es_src["Share of energy startups that are digital"].replace("", pd.NA),
        errors="coerce",
    ).reindex(r.index)
    check(
        "absolute energy start-ups covers 70 countries",
        int(a[es_col].notna().sum()) == 70,
    )
    check(
        "relative energy start-ups share covers 70 countries",
        int(r[es_col].notna().sum()) == 70,
    )
    check(
        "absolute energy start-ups equals source count x share",
        ((a[es_col] - es_abs_src).abs().fillna(0) < 1e-9).all()
        and (a[es_col].notna() == es_abs_src.notna()).all(),
    )
    check(
        "relative energy start-ups equals the source share",
        ((r[es_col] - es_rel_src).abs().fillna(0) < 1e-9).all()
        and (r[es_col].notna() == es_rel_src.notna()).all(),
    )
    check(
        "relative energy start-ups share is within 0-1",
        r[es_col].dropna().between(0, 1).all(),
    )
    check(
        "18 genuine zeros retained in both energy start-up columns",
        int(a[es_col].eq(0).sum()) == 18 and int(r[es_col].eq(0).sum()) == 18,
    )
    check(
        "Costa Rica energy start-ups stay blank in both columns",
        pd.isna(a.at["Costa Rica", es_col]) and pd.isna(r.at["Costa Rica", es_col]),
    )
    check(
        "corrected energy shares fix the 2026 >1 values",
        abs(get(r, "New Zealand", es_col) - 0.180536459427) < 1e-9
        and abs(get(r, "Portugal", es_col) - 1.0) < 1e-9
        and abs(get(r, "Republic of Korea", es_col) - 0.110946303553) < 1e-9,
    )

    failed = [c for c in checks if not c[1]]
    for name, ok, detail in checks:
        print(("PASS" if ok else "FAIL"), name, detail)
    print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
