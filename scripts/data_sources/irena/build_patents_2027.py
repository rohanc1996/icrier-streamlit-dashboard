#!/usr/bin/env python3
"""Extract the 2027 smart-grid patent series from the IRENA INSPIRE workbook.

Source:  ``data/reference/irena inspire patents.xlsx`` (sheet ``Sheet1``)
Output:  ``data/2027 individual indicators/smart_grid_patents_2027.csv``

The workbook carries two blocks.  The first is a 2016-2025 window; the second
is cumulative 2000-2025 and is the one the 2027 editions use:

- ``Smart Grid Patents (2000-2025)``      -> Absolute leaf (count)
- ``Total Enabling Patents (2000-2025)``  -> denominator for the Relative leaf
- ``%``                                   -> re-derived as numerator / denominator
                                             x 100 (percentage points)

The workbook's 2026 predecessor labelled that denominator "Total Patents
(2000-2025)".  The values are identical; only the header was corrected
(docs/decisions/0028).

Country labels are short (``USA``, ``UK``) and mapped to the canonical names
used by the 2027 edition files.  ``-`` and blank cells are missing; the share
is blank where either leg is missing or the denominator is zero.

Run:
    ./.venv/bin/python scripts/data_sources/irena/build_patents_2027.py
"""
from __future__ import annotations

import csv
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "data" / "reference" / "irena inspire patents.xlsx"
OUT = ROOT / "data" / "2027 individual indicators" / "smart_grid_patents_2027.csv"
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"

SG_HEADER = "Smart Grid Patents (2000-2025)"
ENABLING_HEADER = "Total Enabling Patents (2000-2025)"
PCT_HEADER = "%"

COUNTRY_MAP = {
    "Dom Rep": "Dominican Republic",
    "S. Korea": "Republic of Korea",
    "Russia": "Russian Federation",
    "S Arabia": "Saudi Arabia",
    "S Africa": "South Africa",
    "UAE": "United Arab Emirates",
    "UK": "United Kingdom",
    "USA": "United States of America",
}

MISSING = {"", "-", "--", "N/A"}


def parse_value(raw) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip().replace(",", "")
    if text in MISSING:
        return None
    return float(text)


def format_number(value: float) -> str:
    if value is None:
        return ""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.10g}"


def main() -> int:
    wb = openpyxl.load_workbook(SOURCE, data_only=True)
    ws = wb["Sheet1"]
    rows = list(ws.iter_rows(values_only=True))

    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    try:
        country_at = 0
        sg_at = header.index(SG_HEADER)
        enabling_at = header.index(ENABLING_HEADER)
        pct_at = header.index(PCT_HEADER, sg_at)
    except ValueError as exc:
        raise SystemExit(f"{SOURCE.name}: missing expected column: {exc}")

    expected_countries = set()
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        head = next(reader)
        c_at = head.index("Country")
        for row in reader:
            if row and row[c_at].strip():
                expected_countries.add(row[c_at].strip())

    records: list[dict[str, str]] = []
    seen: set[str] = set()
    for row in rows[2:]:
        country = str(row[country_at]).strip() if row[country_at] is not None else ""
        if not country:
            continue
        country = COUNTRY_MAP.get(country, country)
        if country in seen:
            raise SystemExit(f"duplicate country: {country}")
        seen.add(country)
        if country not in expected_countries:
            raise SystemExit(f"unknown country label: {country}")

        sg = parse_value(row[sg_at])
        enabling = parse_value(row[enabling_at])
        if sg is not None and enabling is not None and sg > enabling:
            raise SystemExit(f"{country}: smart grid patents exceed enabling total")
        share = (
            sg / enabling * 100.0
            if sg is not None and enabling is not None and enabling > 0
            else None
        )
        records.append(
            {
                "Country": country,
                "Smart Grid Patents (2000-2025)": format_number(sg),
                "Total Enabling Patents (2000-2025)": format_number(enabling),
                "Share of enabling tech patents (%)": (
                    "" if share is None else f"{share:.10f}".rstrip("0").rstrip(".")
                ),
            }
        )

    missing_countries = sorted(expected_countries - seen)
    if missing_countries:
        raise SystemExit(f"countries absent from workbook: {missing_countries}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    counts = sum(bool(r["Smart Grid Patents (2000-2025)"]) for r in records)
    shares = sum(bool(r["Share of enabling tech patents (%)"]) for r in records)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(records)} countries")
    print(f"  Smart grid counts populated: {counts}/71")
    print(f"  Enabling share populated:    {shares}/71")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
