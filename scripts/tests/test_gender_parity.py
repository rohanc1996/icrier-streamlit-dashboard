#!/usr/bin/env python3
"""Tests for the SIDE 2027 gender-parity indicator.

Run:  ./.venv/bin/python scripts/tests/test_gender_parity.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import build_gender_parity_2027 as build  # noqa: E402

PASSED = 0
FAILURES: list[str] = []

BLANK = {
    "Algeria",
    "Australia",
    "Ghana",
    "New Zealand",
    "Nigeria",
    "Rwanda",
    "South Africa",
    "United States of America",
}


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED
    if condition:
        PASSED += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name} {detail}")


def read_derived() -> dict[str, dict]:
    with build.OUT.open(newline="", encoding="utf-8") as handle:
        return {row["Country"]: row for row in csv.DictReader(handle)}


def read_absolute() -> tuple[list[str], dict[str, dict[str, str]]]:
    with (ROOT / "data" / "SIDE 2027 - Absolute.csv").open(
        newline="", encoding="utf-8-sig"
    ) as handle:
        rows = list(csv.reader(handle))
    header = rows[0]
    return header, {row[0]: dict(zip(header, row)) for row in rows[1:]}


def test_recomputation() -> None:
    """The published number must equal the formula applied to the cached inputs."""
    gender = json.loads(build.GENDER_CACHE.read_text(encoding="utf-8"))["values"]
    population = json.loads(build.POPULATION_CACHE.read_text(encoding="utf-8"))
    derived = read_derived()

    for country, iso, year in [
        ("India", "IND", "2025"),
        ("Egypt", "EGY", "2022"),
        ("Philippines", "PHL", "2024"),
        ("Norway", "NOR", "2023"),
    ]:
        male = gender[iso][year]["male"]
        female = gender[iso][year]["female"]
        expected = round(population[iso][year] * (male - female) / 100)
        record = derived[country]
        check(f"{country} year", record["Year"] == year, record["Year"])
        check(
            f"{country} women needed",
            int(record["Women_needed"]) == expected,
            f"{record['Women_needed']} != {expected}",
        )

    check(
        "Norway is exactly zero, not blank",
        derived["Norway"]["Women_needed"] == "0",
        derived["Norway"]["Women_needed"],
    )
    check(
        "Philippines is negative (more women than men online)",
        int(derived["Philippines"]["Women_needed"]) < 0,
        derived["Philippines"]["Women_needed"],
    )


def test_coverage() -> None:
    derived = read_derived()
    check("derived table covers all 71 countries", len(derived) == 71, str(len(derived)))
    filled = {c for c, row in derived.items() if row["Women_needed"] != ""}
    blank = set(derived) - filled
    check("63 countries filled", len(filled) == 63, str(len(filled)))
    check("blank set is the documented one", blank == BLANK, str(sorted(blank)))
    check(
        "every filled row is 2020 or later",
        all(int(row["Year"]) >= 2020 for row in derived.values() if row["Year"]),
    )
    check(
        "no negative years or missing population on filled rows",
        all(row["Female_population"] for row in derived.values() if row["Year"]),
    )


def test_absolute_column() -> None:
    header, rows = read_absolute()
    gender_cols = [c for c in header if "omen" in c and c.startswith("Gender gap")]
    check("gender column carries the repaired header", len(gender_cols) == 1, str(gender_cols))
    check(
        "no corrupted header remains in 2027",
        not any("neeGenderd" in c for c in header),
    )
    if len(gender_cols) != 1:
        return
    column = gender_cols[0]
    check(
        "column sits after smartphone users",
        header[header.index(column) - 1] == "Number of smartphone users (absolute numbers)",
        header[header.index(column) - 1],
    )
    derived = read_derived()
    mismatched = [
        country
        for country, row in derived.items()
        if str(row["Women_needed"]) != (rows[country][column] or "")
    ]
    check("Absolute values match the derived table", not mismatched, str(mismatched[:5]))
    check(
        "Absolute leaves the documented countries blank",
        all(rows[c][column] == "" for c in BLANK),
        str([c for c in BLANK if rows[c][column] != ""]),
    )


def test_mislabeled_workbook() -> None:
    """The hand-assembled workbook's two bad rows are not what we published."""
    gender = json.loads(build.GENDER_CACHE.read_text(encoding="utf-8"))["values"]
    check("Nigeria still has no gender split in WDI", "NGA" not in gender)
    check("Viet Nam does have one", "2024" in gender["VNM"])
    check(
        "Viet Nam is published from Viet Nam's own series",
        read_derived()["Viet Nam"]["Year"] == "2024",
        read_derived()["Viet Nam"]["Year"],
    )


def test_relative_column() -> None:
    """The Relative edition carries the same count per 1,000 internet users."""
    rel_header = "Share of women needed per 1,000 internet users to achieve parity"
    with (ROOT / "data" / "SIDE 2027 - Relative.csv").open(
        newline="", encoding="utf-8-sig"
    ) as handle:
        relative = {row["Country"]: row for row in csv.DictReader(handle)}
    check("Relative file carries the column", rel_header in next(iter(relative.values())))
    if rel_header not in next(iter(relative.values())):
        return

    with (ROOT / "data" / "denominators.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        internet_users = {
            row["Country"]: float(row["Internet_users_avg_findex24_statista26"])
            for row in csv.DictReader(handle)
            if row["Internet_users_avg_findex24_statista26"]
        }

    derived = read_derived()
    filled = [c for c, row in relative.items() if row[rel_header]]
    check("Relative column has 63 values", len(filled) == 63, str(len(filled)))

    for country in ("India", "Germany", "Ethiopia"):
        expected = int(derived[country]["Women_needed"]) / internet_users[country] * 1000
        actual = float(relative[country][rel_header])
        check(
            f"{country} per 1,000 internet users",
            abs(actual - expected) < 1e-3,
            f"{actual} != {expected}",
        )

    check(
        "Relative leaves the same countries blank",
        all(not relative[c][rel_header] for c in BLANK),
        str([c for c in BLANK if relative[c][rel_header]]),
    )


def test_framework_placement() -> None:
    """The leaf sits in CONNECT · Access and points at the canonical column."""
    sys.path.insert(0, str(ROOT / "SIDE_dashboard"))
    from core import chips_hierarchy as H  # noqa: E402
    from core import loader  # noqa: E402
    from core.loader import RELATIVE_TO_CANONICAL, resolve_higher_is_better  # noqa: E402

    canonical = (
        "Gender gap - Number of women that need to use the internet "
        "(or stop using the internet, if negative) to achieve parity in "
        "internet penetration rate"
    )
    check(
        "Relative header maps to the canonical column",
        RELATIVE_TO_CANONICAL.get(
            "Share of women needed per 1,000 internet users to achieve parity"
        )
        == canonical,
    )
    check("direction is lower-is-better", resolve_higher_is_better(canonical) is False)

    data = loader.load_app_data(loader.DATASETS["2027"]["Absolute"])
    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    access = next(
        s
        for p in pillars
        if p.name == "CONNECT"
        for s in p.sub_pillars
        if s.name == "Access"
    )
    check(
        "leaf sits in CONNECT · Access",
        any(leaf.name == "Gender gap in internet use" for leaf in access.leaves),
    )
    check(
        "Access weights are even",
        all(abs(leaf.weight - 0.2) < 1e-9 for leaf in access.leaves),
        str([leaf.weight for leaf in access.leaves]),
    )
    check("the canonical header resolves", not unresolved, str(unresolved))


def test_transposed_extract() -> None:
    """The individual-indicator extract mirrors the derived table."""
    with build.TRANSPOSED.open(newline="", encoding="utf-8") as handle:
        table = list(csv.reader(handle))
    check("extract has 7 rows", len(table) == 7, str(len(table)))
    check("extract has Indicator + 71 countries", len(table[0]) == 72, str(len(table[0])))
    check("extract header starts with Indicator", table[0][0] == "Indicator")

    derived = read_derived()
    check(
        "extract carries every SIDE country",
        set(table[0][1:]) == set(derived),
        str(set(table[0][1:]) ^ set(derived)),
    )

    countries = table[0][1:]
    row = next(r for r in table if r[0].startswith("Number of women needed"))
    values = dict(zip(countries, row[1:]))
    mismatched = [
        c
        for c in countries
        if (values[c].replace(",", "") if values[c] else "") != derived[c]["Women_needed"]
    ]
    check("extract counts match the derived table", not mismatched, str(mismatched[:5]))
    check(
        "extract leaves the documented countries blank",
        all(not values[c] for c in BLANK),
        str([c for c in BLANK if values[c]]),
    )


def test_frozen_editions() -> None:
    """2024-2026 must not gain the new numbers or lose their own headers."""
    for name, expected_header_fragment in [
        ("SIDE 2026 - Absolute.csv", "neeGenderd"),
        ("SIDE 2025 - Absolute.csv", "Gender gap - Number of women that need"),
        ("SIDE 2024 - Absolute.csv", "Gender gap in % of population using the internet"),
    ]:
        path = ROOT / "data" / name
        with path.open(newline="", encoding="utf-8-sig") as handle:
            header = next(csv.reader(handle))
        check(
            f"{name} keeps its published gender header",
            any(expected_header_fragment in c for c in header),
        )

    with (ROOT / "data" / "SIDE 2024 - Absolute.csv").open(
        newline="", encoding="utf-8-sig"
    ) as handle:
        rows = list(csv.DictReader(handle))
    column = "Gender gap in % of population using the internet (percentage points)"
    filled = [row for row in rows if row[column].strip()]
    check("2024 keeps its 19 gender values", len(filled) == 19, str(len(filled)))


def main() -> int:
    test_recomputation()
    test_coverage()
    test_absolute_column()
    test_mislabeled_workbook()
    test_relative_column()
    test_framework_placement()
    test_transposed_extract()
    test_frozen_editions()
    print(f"\n{PASSED} checks passed, {len(FAILURES)} failed")
    if FAILURES:
        print("FAILED: " + ", ".join(FAILURES))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
