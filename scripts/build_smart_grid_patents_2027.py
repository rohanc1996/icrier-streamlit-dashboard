#!/usr/bin/env python3
"""Write the 2027 smart-grid patent columns into both edition CSVs.

Reads ``data/2027 individual indicators/smart_grid_patents_2027.csv`` (built by
``scripts/data_sources/irena/build_patents_2027.py``) and fills:

- ``data/SIDE 2027 - Absolute.csv`` -> ``Patents filed (2000-2025) in Smart Grids``
  (cumulative count; renamed from the empty 2000-2024 template column)
- ``data/SIDE 2027 - Relative.csv`` -> ``Patents filed (2000-2025) in Smart Grids
  as a % of enabling tech patents`` (percentage points, renamed from 2000-2023)

Only the two target columns are touched; every other cell and each file's own
line ending (Absolute CRLF, Relative LF) stay byte-identical.  Re-running is
idempotent; a populated cell with a different value is an error unless
``--force`` is given.  Missing source values leave the target cell blank.

Run:
    ./.venv/bin/python scripts/build_smart_grid_patents_2027.py --dry-run
    ./.venv/bin/python scripts/build_smart_grid_patents_2027.py
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDICATOR = ROOT / "data" / "2027 individual indicators" / "smart_grid_patents_2027.csv"
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
RELATIVE = ROOT / "data" / "SIDE 2027 - Relative.csv"

SOURCE_COUNT = "Smart Grid Patents (2000-2025)"
SOURCE_SHARE = "Share of enabling tech patents (%)"

TARGETS = {
    ABSOLUTE: (
        "Patents filed (2000-2024) in Smart Grids",
        "Patents filed (2000-2025) in Smart Grids",
        SOURCE_COUNT,
    ),
    RELATIVE: (
        "Patents filed (2000-2023) in Smart Grids as a % of enabling tech patents",
        "Patents filed (2000-2025) in Smart Grids as a % of enabling tech patents",
        SOURCE_SHARE,
    ),
}


def read_indicator() -> dict[str, dict[str, str]]:
    with INDICATOR.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    out = {}
    for row in rows:
        country = row["Country"].strip()
        out[country] = {k: (v or "").strip() for k, v in row.items() if k != "Country"}
    return out


def read_edition(path: Path) -> tuple[list[str], list[list[str]], str]:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    terminator = "\r\n" if crlf and crlf >= lf / 2 else "\n"
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    return rows[0], rows[1:], terminator


def update(path: Path, values: dict[str, dict[str, str]], force: bool, dry_run: bool) -> int:
    old_header, new_header, source_col = TARGETS[path]
    header, rows, terminator = read_edition(path)
    if new_header in header:
        column = new_header
        renamed = False
    elif old_header in header:
        header[header.index(old_header)] = new_header
        column = new_header
        renamed = True
    else:
        raise SystemExit(f"{path.name}: neither {old_header!r} nor {new_header!r} found")
    index = header.index(column)
    country_at = header.index("Country")

    changed = blank = 0
    for row in rows:
        if index >= len(row):
            row.extend([""] * (index + 1 - len(row)))
        country = row[country_at]
        value = values.get(country, {}).get(source_col, "")
        current = row[index].strip()
        if not value:
            if current and not force:
                raise SystemExit(
                    f"{path.name}: {country} has {current!r} but source is blank "
                    "(use --force to clear)"
                )
            if current:
                row[index] = ""
                changed += 1
            blank += 1
            continue
        if current and current != value and not force:
            raise SystemExit(
                f"{path.name}: {country} already has {current!r}, source has {value!r} "
                "(use --force to replace)"
            )
        if current != value:
            row[index] = value
            changed += 1

    print(
        f"{path.name}: {'renamed + ' if renamed else ''}{changed} cells changed, "
        f"{blank} blank (column {column!r})"
    )
    if dry_run:
        return 0
    if renamed or changed:
        with path.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator=terminator).writerows([header, *rows])
        print(f"Wrote {path.relative_to(ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    values = read_indicator()
    for path in (ABSOLUTE, RELATIVE):
        update(path, values, args.force, args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
