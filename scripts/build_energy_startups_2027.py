#!/usr/bin/env python3
"""Write the 2027 energy start-up columns into both edition CSVs.

Reads ``data/2027 individual indicators/energy_startups_2027.csv`` (built by
``scripts/data_sources/startups/build_energy_startups_2027.py``) and fills:

- ``data/SIDE 2027 - Absolute.csv`` -> ``Number of energy and digital startups``
  (count x share, Option A in ADR 0031)
- ``data/SIDE 2027 - Relative.csv`` -> ``Share of energy startups that are digital``
  (fraction 0-1)

Only those two columns are touched; every other cell and each file's own line
ending stay byte-identical.  Costa Rica is blank in both, and the 18 genuine
zeros are written as 0.  Re-running is idempotent; a populated cell with a
different value is an error unless ``--force`` is given.

Run:
    ./.venv/bin/python scripts/build_energy_startups_2027.py --dry-run
    ./.venv/bin/python scripts/build_energy_startups_2027.py
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDICATOR = ROOT / "data" / "2027 individual indicators" / "energy_startups_2027.csv"
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
RELATIVE = ROOT / "data" / "SIDE 2027 - Relative.csv"

TARGETS = {
    ABSOLUTE: (
        "Number of energy and digital startups",
        "Number of energy and digital startups",
    ),
    RELATIVE: (
        "Share of energy startups that are digital",
        "Share of energy startups that are digital",
    ),
}


def read_indicator() -> dict[str, dict[str, str]]:
    with INDICATOR.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    return {
        row["Country"].strip(): {
            k: (v or "").strip() for k, v in row.items() if k != "Country"
        }
        for row in rows
    }


def read_edition(path: Path) -> tuple[list[str], list[list[str]], str]:
    raw = path.read_bytes()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n")
    terminator = "\r\n" if crlf and crlf >= lf / 2 else "\n"
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    return rows[0], rows[1:], terminator


def update(path: Path, values: dict[str, dict[str, str]], force: bool, dry_run: bool) -> int:
    column, source_col = TARGETS[path]
    header, rows, terminator = read_edition(path)
    if column not in header:
        raise SystemExit(f"{path.name}: column {column!r} not found")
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
        f"{path.name}: {changed} cells changed, {blank} blank "
        f"(column {column!r})"
    )
    if dry_run:
        return 0
    if changed:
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
