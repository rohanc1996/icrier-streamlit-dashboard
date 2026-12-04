#!/usr/bin/env python3
"""Merge a built indicator file into the 2027 Absolute and Relative editions.

Several 2027 indicators are produced outside the pillar sheets — for example
``data/2027 individual indicators/datacenter_water_stress.csv``.  This script
takes such a file (first column ``Country``, one or more value columns) and
writes those columns into both edition CSVs, matching on country name.

It deliberately bypasses ``data/2027 pillar-wise/`` and the pillar builders:
the individual-indicator file is the source of truth, so a refresh of the
pillar sheets cannot silently drop the series.  Run it after rebuilding the
indicator.

Behaviour:

- a column that already exists is replaced in place (idempotent);
- a new column is appended at the end of the target;
- every other cell is left byte-identical, including each file's line ending
  (Absolute is CRLF, Relative is LF);
- countries absent from the indicator file keep their existing cell.

Run:

    ./.venv/bin/python scripts/merge_individual_indicator.py
    ./.venv/bin/python scripts/merge_individual_indicator.py --dry-run
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INDICATOR = ROOT / "data" / "2027 individual indicators" / "datacenter_water_stress.csv"
DEFAULT_TARGETS = (
    ROOT / "data" / "SIDE 2027 - Absolute.csv",
    ROOT / "data" / "SIDE 2027 - Relative.csv",
)


def read_rows(path: Path) -> tuple[list[str], list[list[str]]]:
    """Read a CSV as raw rows, preserving the file's own line endings."""
    text = path.read_bytes().decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    return rows[0], rows[1:]


def terminator_for(path: Path) -> str:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    return "\r\n" if crlf and crlf >= lf / 2 else "\n"


def merge(path: Path, values: dict[str, str], columns: list[str], dry_run: bool) -> None:
    header, rows = read_rows(path)
    if "Country" not in header:
        raise KeyError(f"{path.name}: no Country column")
    country_at = header.index("Country")
    countries = {row[country_at] for row in rows}

    added, replaced = [], []
    for column in columns:
        if column in header:
            replaced.append(column)
        else:
            header.append(column)
            added.append(column)
        index = header.index(column)
        for row in rows:
            row.extend([""] * (len(header) - len(row)))
            country = row[country_at]
            if country in values:
                row[index] = values[country]

    missing = [country for country in values if country not in countries]
    first = header.index(columns[0])
    filled = sum(1 for row in rows if row[first].strip())

    print(f"  {path.name}")
    print(f"    added {added or '-'} | replaced {replaced or '-'}")
    if missing:
        print(f"    warning: {len(missing)} indicator countries not in target: {missing[:5]}")
    print(f"    {filled}/{len(rows)} rows populated for {columns[0]!r}")

    if dry_run:
        return
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=terminator_for(path))
    writer.writerow(header)
    writer.writerows(rows)
    path.write_bytes(buffer.getvalue().encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indicator", type=Path, default=DEFAULT_INDICATOR)
    parser.add_argument("--targets", type=Path, nargs="+", default=list(DEFAULT_TARGETS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    header, rows = read_rows(args.indicator)
    columns = [c for c in header if c != "Country"]
    if not columns:
        raise SystemExit(f"{args.indicator.name}: no value columns found")
    values = {row[0]: row[1] for row in rows if len(row) > 1}
    print(f"  source {args.indicator.name}: {len(values)} countries, columns {columns}")

    for target in args.targets:
        merge(target, values, columns, args.dry_run)
    print("  dry run, nothing written" if args.dry_run else "  written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
