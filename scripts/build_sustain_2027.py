#!/usr/bin/env python3
"""Merge the refreshed SUSTAIN indicators into ``SIDE 2027 - Absolute.csv``.

The 2027 sustain extract (``data/Absolute-sustain.csv``) carries three
indicators the 2027 Absolute edition does not have yet.  This script copies
them into the edition, normalising the unit to the one its header already
states so the 2027 values stay comparable with 2026:

===========================  ==================  ==================
Absolute column              source unit         written unit
===========================  ==================  ==================
E-waste generated            kg                  million kg (÷1e6)
VC investments in AI ...     USD                 USD million (÷1e6)
Total renewable energy       GWh                 GWh (unchanged)
production (GWh)
===========================  ==================  ==================

Only those three columns are touched; every other cell is left byte-identical,
including the file's CRLF line endings.  A target column that already has
values is a hard error, so the script cannot silently overwrite a refresh.

The remaining SUSTAIN extract columns (energy startups, smart-grid patents,
AAL) are empty in the source and are deliberately left alone, as is the
mis-scaled ``Net electricity production from Renewables`` column.

The source extract (``data/Absolute-sustain.csv``) is no longer in the
repository, so this script cannot be re-run against 2027; it is kept for the
record.  The three series now live in the combined file and in the pillar-wise
sheet, which ``scripts/sync_pillar_from_absolute.py`` keeps in step.

Run:
    ./.venv/bin/python scripts/build_sustain_2027.py --dry-run
    ./.venv/bin/python scripts/build_sustain_2027.py
"""
from __future__ import annotations

import argparse
import csv
import io
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "Absolute-sustain.csv"
TARGET = ROOT / "data" / "SIDE 2027 - Absolute.csv"

# target header -> (source header, divisor applied to the source value)
COLUMNS: dict[str, tuple[str, float]] = {
    "E-waste generated (million kg)": (
        "E-waste generated (million kg)",
        1e6,
    ),
    "VC investments in AI and environmental sustainability by country (USD million)": (
        "VC investments in AI and environmental sustainability by country (USD million)",
        1e6,
    ),
    "Total renewable energy production (GWh)": (
        "Total renewable energy production (GWh)",
        1.0,
    ),
}


def parse(raw: str) -> float | None:
    """Source cell -> float, or None for blanks and spreadsheet errors."""
    text = str(raw).strip().replace(",", "")
    if text in ("", "-", "—", "–") or text.startswith("#"):
        return None
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def fmt(value: float) -> str:
    """Up to 12 significant digits, no exponent, no trailing zeros."""
    text = f"{value:.12g}"
    if "e" in text or "E" in text:
        text = f"{value:.12f}".rstrip("0").rstrip(".")
    return text


def side_countries(path: Path) -> list[str]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return [row["Country"].strip() for row in csv.DictReader(handle) if row["Country"].strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    countries = side_countries(TARGET)
    with SOURCE.open(newline="", encoding="utf-8-sig") as handle:
        source_rows = {
            row["Country"].strip(): row
            for row in csv.DictReader(handle)
            if row["Country"].strip()
        }
    missing = [country for country in countries if country not in source_rows]
    if missing:
        raise SystemExit(f"source is missing SIDE countries: {missing}")

    text = TARGET.read_bytes().decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    header, body = rows[0], rows[1:]
    country_at = header.index("Country")

    indexes: dict[str, int] = {}
    for target_column in COLUMNS:
        if target_column not in header:
            raise SystemExit(f"target column missing from the edition: {target_column!r}")
        indexes[target_column] = header.index(target_column)

    for target_column, index in indexes.items():
        filled = sum(1 for row in body if row[index].strip())
        if filled:
            raise SystemExit(
                f"{target_column!r} already has {filled} values; refusing to overwrite"
            )

    coverage: dict[str, int] = {column: 0 for column in COLUMNS}
    for row in body:
        country = row[country_at].strip()
        if country not in source_rows:
            continue
        source_row = source_rows[country]
        for target_column, (source_column, divisor) in COLUMNS.items():
            value = parse(source_row[source_column])
            if value is None:
                continue
            row[indexes[target_column]] = fmt(value / divisor)
            coverage[target_column] += 1

    print(f"  {TARGET.name}")
    for column, count in coverage.items():
        print(f"    {count:>2}/71  {column}")

    if args.dry_run:
        print("  dry run, nothing written")
        return 0

    crlf = TARGET.read_bytes().count(b"\r\n")
    lf = TARGET.read_bytes().count(b"\n")
    terminator = "\r\n" if crlf and crlf >= lf / 2 else "\n"
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=terminator)
    writer.writerow(header)
    writer.writerows(body)
    TARGET.write_bytes(buffer.getvalue().encode("utf-8"))
    print("  written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
