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
    test_relative_column()
    test_frozen_editions()
    print(f"\n{PASSED} checks passed, {len(FAILURES)} failed")
    if FAILURES:
        print("FAILED: " + ", ".join(FAILURES))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
