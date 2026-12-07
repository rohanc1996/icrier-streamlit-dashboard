#!/usr/bin/env python3
"""Copy published values back into a 2027 pillar-wise working sheet.

``scripts/build_2027_absolute.py`` turns the pillar sheets into the combined
Absolute file.  Some series arrive by other routes — ``build_sustain_2027.py``
and ``scripts/merge_individual_indicator.py`` write the combined file directly —
which leaves the matching pillar rows empty.  This script is the inverse: it
fills those rows from the combined file so the sheet reproduces it.

The mapping is imported from ``build_2027_absolute.py`` rather than duplicated,
so indicator names and short country labels stay in one place.  Only the cells
of the mapped rows are touched; everything else stays byte-identical, including
the file's CRLF line endings.  A row that does not exist can be appended when
listed in ``ADD_ROWS`` (the data-centre water-stress series, which entered the
combined edition through the individual-indicator path).

Run:
    ./.venv/bin/python scripts/sync_pillar_from_absolute.py --dry-run
    ./.venv/bin/python scripts/sync_pillar_from_absolute.py
    ./.venv/bin/python scripts/sync_pillar_from_absolute.py --pillar Protect
    ./.venv/bin/python scripts/sync_pillar_from_absolute.py --check
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
PILLAR_DIR = ROOT / "data" / "2027 pillar-wise"

# Rows that are not in the sheet yet but are in the combined edition.
ADD_ROWS: dict[str, tuple[str, ...]] = {
    "Sustain": ("Data-centre water-stress exposure (0-100)",),
}


def load_builder():
    """Import build_2027_absolute.py for its mapping constants."""
    spec = importlib.util.spec_from_file_location(
        "build_2027_absolute", ROOT / "scripts" / "build_2027_absolute.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_rows(path: Path) -> tuple[list[str], list[list[str]], str]:
    """Read raw rows and the file's own line terminator."""
    raw = path.read_bytes()
    terminator = "\r\n" if raw.count(b"\r\n") >= raw.count(b"\n") / 2 else "\n"
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    return rows[0], rows[1:], terminator


def read_absolute() -> tuple[set[str], dict[str, dict[str, str]]]:
    """Column names and Country -> {column: raw value} from the combined file."""
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = [name.strip() for name in rows[0]]
    country_at = header.index("Country")
    table: dict[str, dict[str, str]] = {}
    for row in rows[1:]:
        country = row[country_at].strip()
        table[country] = {
            name: (row[idx].strip() if idx < len(row) else "")
            for idx, name in enumerate(header)
        }
    return set(header), table


def sync(pillar: str, dry_run: bool, overwrite: bool, check: bool) -> int:
    builder = load_builder()
    filename = f"SIDE 2027 Absolute - {pillar}.csv"
    path = PILLAR_DIR / filename
    mapping = builder.MAPPING[filename]

    header, rows, terminator = read_rows(path)
    country_at = header.index("Country")
    indicator_at = header.index("Indicator")
    number_at = header.index("#")
    sheet_countries = header[country_at + 1 :]

    sheet_to_canonical = {
        label: builder.COUNTRY_MAP.get(label.strip(), label.strip())
        for label in sheet_countries
    }
    columns, absolute = read_absolute()
    unknown = sorted(set(sheet_to_canonical.values()) - set(absolute))
    if unknown:
        raise SystemExit(f"{filename}: countries not in the Absolute file: {unknown}")

    # map stripped sheet label -> canonical target column
    target_for = {
        name.strip(): builder.HEADER_FIXES.get(target, target)
        for name, target in mapping.items()
    }
    # rows whose mapping key carries a stray newline still resolve after strip
    wanted: list[tuple[int, str, str]] = []
    for idx, row in enumerate(rows):
        label = row[indicator_at].strip() if indicator_at < len(row) else ""
        if not label or label not in target_for:
            continue
        target = target_for[label]
        if target is None or target not in columns:
            continue
        wanted.append((idx, label, target))

    existing = {label for _, label, _ in wanted}
    next_number = max(
        (int(row[number_at]) for row in rows if row[number_at].strip().isdigit()),
        default=0,
    )
    for label in ADD_ROWS.get(pillar, ()):
        if label in existing:
            continue
        next_number += 1
        row = [""] * len(header)
        row[number_at] = str(next_number)
        row[indicator_at] = label
        rows.append(row)
        wanted.append((len(rows) - 1, label, builder.HEADER_FIXES.get(mapping[label], mapping[label])))

    mismatches: list[tuple[str, str, str, str]] = []
    for idx, label, target in wanted:
        row = rows[idx]
        filled = changed = kept = 0
        for offset, sheet_country in enumerate(sheet_countries):
            value = absolute[sheet_to_canonical[sheet_country]][target]
            cell = country_at + 1 + offset
            if cell >= len(row):
                row.extend([""] * (cell + 1 - len(row)))
            if not value:
                continue
            filled += 1
            if check:
                current = row[cell].strip()
                if builder.parse_number(current) != builder.parse_number(value):
                    mismatches.append((label, sheet_country, current, value))
                continue
            if row[cell].strip() and not overwrite:
                # Already populated: keep the sheet's own formatting rather
                # than restating the value (AAL is already in sync).
                kept += 1
                continue
            # Store the string the builder will reproduce, so a rebuild of the
            # combined file is a no-op.
            normalised = builder.parse_number(value)
            if normalised:
                value = normalised
            if row[cell] != value:
                changed += 1
            row[cell] = value
        print(
            f"  {label[:58]:58s} {filled:>2}/71 filled, "
            f"{changed:>2} changed, {kept:>2} already present"
        )

    if check:
        for label, country, current, expected in mismatches[:10]:
            print(f"  {label[:45]:45s} {country:24s} sheet={current!r} combined={expected!r}")
        print(f"{len(mismatches)} mismatched cells")
        return 1 if mismatches else 0

    if dry_run:
        print("Dry run: no files written")
        return 0

    with path.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator=terminator).writerows([header, *rows])
    print(f"Wrote {path.relative_to(ROOT)}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pillar", default="Sustain", help="Sustain, Connect, Harness, Innovate, Protect")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Replace cells that already have a value (default: keep them)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare instead of writing; exit 1 if any cell disagrees",
    )
    args = parser.parse_args()
    print(f"Syncing {args.pillar} from {ABSOLUTE.name}:")
    return sync(args.pillar, args.dry_run, args.overwrite, args.check)


if __name__ == "__main__":
    raise SystemExit(main())
