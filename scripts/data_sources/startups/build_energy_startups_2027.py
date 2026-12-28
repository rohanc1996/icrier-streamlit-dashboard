#!/usr/bin/env python3
"""Extract the 2027 energy start-up columns from the corrected workbook.

Source:  ``data/reference/corrected startup data.xlsx`` (sheet ``Sheet1``)
Output:  ``data/2027 individual indicators/energy_startups_2027.csv``

The workbook has no country column: its 71 data rows are in the same order as
SIDE 2026.  The ``Old series`` column is checked against the 2026 Relative
series before anything is written, so a reordered workbook fails loudly.

Mappings (Option A, ADR 0031):

- ``Number of energy and digital startups`` (Absolute) =
  ``Number of energy startups (latest)`` x ``New series (share digital)``
- ``Share of energy startups that are digital`` (Relative) =
  ``New series (share digital)`` (fraction 0-1)

Source precision is kept; the 2026 edition published both columns rounded to
2 decimal places.  ``-`` and blank cells are missing (Costa Rica); genuine
zeros are kept.  Counts mix 2023 and 2022 vintages and the share falls back to
2022 for both numerator and denominator when 2023 is missing.

Run:
    ./.venv/bin/python scripts/data_sources/startups/build_energy_startups_2027.py
"""
from __future__ import annotations

import csv
from pathlib import Path

import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data" / "reference" / "corrected startup data.xlsx"
RELATIVE_2026 = ROOT / "data" / "SIDE 2026 - Relative.csv"
OUT = ROOT / "data" / "2027 individual indicators" / "energy_startups_2027.csv"

COUNT_HEADER = "Number of energy startups (latest) (2023 or 2022)"
NEW_HEADER = (
    "New series (Share of energy that are digital) "
    "(2022 for both numerator and denominator if 2023 is missing for numerator)"
)
OLD_HEADER = "Old series (Share of energy that are digital)"

MISSING = {"", "-", "--", "N/A"}


def parse_value(raw) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if text in MISSING:
        return None
    return float(text)


def format_number(value: float | None) -> str:
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.12g}"


def read_2026_countries() -> list[str]:
    df = pd.read_csv(RELATIVE_2026, keep_default_na=False, dtype=str)
    countries = df["Country"].astype(str).str.strip()
    return [
        c for c in countries
        if c and c != "Coefficient of variation"
    ]


def main() -> int:
    countries = read_2026_countries()
    wb = openpyxl.load_workbook(SOURCE, data_only=True)
    ws = wb["Sheet1"]
    rows = list(ws.iter_rows(values_only=True))
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    try:
        count_at = header.index(COUNT_HEADER)
        new_at = header.index(NEW_HEADER)
        old_at = header.index(OLD_HEADER)
    except ValueError as exc:
        raise SystemExit(f"{SOURCE.name}: missing expected column: {exc}")

    data_rows = [row for row in rows[1:] if any(cell is not None for cell in row)]
    if len(data_rows) != len(countries):
        raise SystemExit(
            f"{SOURCE.name}: {len(data_rows)} data rows but SIDE 2026 has "
            f"{len(countries)} countries"
        )

    rel26 = pd.read_csv(RELATIVE_2026, keep_default_na=False, dtype=str)
    rel26 = rel26[rel26["Country"].astype(str).str.strip().ne("")].copy()
    rel26["Country"] = rel26["Country"].astype(str).str.strip()
    rel26 = rel26[rel26["Country"] != "Coefficient of variation"]
    rel26_share = pd.to_numeric(
        rel26["Share of energy startups that are digital"].str.replace(",", ""),
        errors="coerce",
    ).tolist()

    records: list[dict[str, str]] = []
    changed: list[str] = []
    mismatched: list[str] = []
    for idx, (country, row) in enumerate(zip(countries, data_rows)):
        count = parse_value(row[count_at])
        new_share = parse_value(row[new_at])
        old_share = parse_value(row[old_at])
        if new_share is not None and not (0.0 <= new_share <= 1.0):
            raise SystemExit(f"{country}: share outside 0-1: {new_share}")
        if count is not None and count < 0:
            raise SystemExit(f"{country}: negative count: {count}")
        if count is not None and new_share is not None and count == 0 and new_share != 0:
            raise SystemExit(f"{country}: zero count but non-zero share")
        if count is not None and new_share is not None and new_share > 0 and count == 0:
            raise SystemExit(f"{country}: non-zero share with zero count")

        # The old series must reproduce the 2026 Relative column (2-dp rounded).
        published = rel26_share[idx]
        if old_share is None:
            if published == published:  # not NaN
                mismatched.append(country)
        elif published != published or abs(round(old_share, 2) - published) > 1e-9:
            mismatched.append(country)
        if (
            old_share is not None
            and new_share is not None
            and abs(old_share - new_share) > 1e-9
        ):
            changed.append(country)

        digital = (
            count * new_share
            if count is not None and new_share is not None
            else None
        )
        records.append(
            {
                "Country": country,
                "Number of energy and digital startups": format_number(digital),
                "Share of energy startups that are digital": format_number(new_share),
                "Number of energy startups (latest)": format_number(count),
                "Share of energy startups that are digital (old 2026 series)": (
                    format_number(old_share)
                ),
            }
        )

    if mismatched:
        raise SystemExit(
            "Old series does not match SIDE 2026 Relative for: "
            + ", ".join(mismatched)
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    populated = sum(bool(r["Number of energy and digital startups"]) for r in records)
    zeros = sum(
        r["Number of energy and digital startups"] == "0" for r in records
    )
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(records)} countries")
    print(f"  Absolute digital count populated: {populated}/71 ({zeros} zeros)")
    print(f"  Relative share populated:         {populated}/71")
    print(f"  Corrected vs 2026: {len(changed)} countries ({', '.join(changed)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
