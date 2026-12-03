"""Carry 2026 values forward into the 2027 dataset for four indicators.

Applies to (canonical dataset columns):
  - Compute capacity            (CONNECT · AI)
  - AI Research and Development- score  (INNOVATE · AI)
  - Newly Funded AI Companies   (INNOVATE · AI)
  - Public trust score          (PROTECT · AI)

Writes into the pillar-wise Innovate/Connect/Protect sheets, the consolidated
Absolute CSV, and the Relative CSV (from the 2026 *Relative* values, so the
per-1,000-LLC origin of NumF AI Companies is preserved).

Values are copied verbatim; countries with no 2026 value stay blank.  Provenance
is recorded separately in ``data/reference/2027 - carried forward.csv``.

Run from the repo root:
    ./.venv/bin/python scripts/analysis/carry_forward_2027.py
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

ABS_2026 = ROOT / "data/SIDE 2026 - Absolute.csv"
REL_2026 = ROOT / "data/SIDE 2026 - Relative.csv"
ABS_2027 = ROOT / "data/SIDE 2027 - Absolute.csv"
REL_2027 = ROOT / "data/SIDE 2027 - Relative.csv"
PILLAR_DIR = ROOT / "data/2027 pillar-wise"

COLUMNS = [
    "Compute capacity",
    "AI Research and Development- score",
    "Newly Funded AI Companies",
    "Public trust score",
]

# (pillar file, indicator row prefix in that file, canonical column)
PILLAR_TARGETS = [
    ("SIDE 2027 Absolute - Connect.csv", "Compute capacity (Govt readiness)", "Compute capacity"),
    ("SIDE 2027 Absolute - Innovate.csv", "AI Research and Development- score", "AI Research and Development- score"),
    ("SIDE 2027 Absolute - Innovate.csv", "Newly Funded AI Companies", "Newly Funded AI Companies"),
    ("SIDE 2027 Absolute - Protect.csv", "Public trust score", "Public trust score"),
]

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


def fmt(value) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return f"{float(value):.10g}"


def read_rows(path: Path) -> tuple[list[list[str]], bool]:
    raw = path.read_text(encoding="utf-8-sig")
    ends_newline = raw.endswith("\n")
    rows = list(csv.reader(raw.splitlines()))
    return rows, ends_newline


def write_rows(path: Path, rows: list[list[str]], ends_newline: bool) -> None:
    text = "\r\n".join(",".join(_quote(c) for c in row) for row in rows)
    if ends_newline:
        text += "\r\n"
    path.write_text(text, encoding="utf-8")


def _quote(cell: str) -> str:
    if any(ch in cell for ch in ',"\r\n'):
        return '"' + cell.replace('"', '""') + '"'
    return cell


def fill_pillar(path: Path, prefix: str, column: str, values: dict[str, str]) -> int:
    rows, ends = read_rows(path)
    header = rows[0]
    ci = header.index("Country")
    ii = header.index("Indicator") if "Indicator" in header else 1
    countries = header[ci + 1:]
    target = None
    for row in rows[1:]:
        if ii < len(row) and row[ii].strip().startswith(prefix):
            target = row
            break
    if target is None:
        raise SystemExit(f"row not found: {prefix!r} in {path.name}")
    written = 0
    for idx, short in enumerate(countries, start=ci + 1):
        canonical = COUNTRY_MAP.get(short, short)
        val = values.get(canonical, "")
        if idx < len(target):
            target[idx] = val
        else:
            target.append(val)
        written += bool(val)
    write_rows(path, rows, ends)
    return written


def fill_combined(
    path: Path,
    source: dict[str, dict[str, str]],
    rename: dict[str, str] | None = None,
) -> dict[str, int]:
    rows, ends = read_rows(path)
    header = rows[0]
    country_idx = header.index("Country")
    rename = rename or {}
    counts = {}
    for column in COLUMNS:
        target = rename.get(column, column)
        if target not in header:
            raise SystemExit(f"column not found: {target!r} in {path.name}")
        col = header.index(target)
        n = 0
        for row in rows[1:]:
            if len(row) <= country_idx or not row[country_idx].strip():
                continue
            value = source[column].get(row[country_idx], "")
            if col < len(row):
                row[col] = value
            else:
                row.extend([""] * (col - len(row)) + [value])
            n += bool(value)
        counts[column] = n
    write_rows(path, rows, ends)
    return counts


def main() -> None:
    abs26 = load_app_data(ABS_2026).numeric_df.set_index("Country")
    rel26 = load_app_data(REL_2026).numeric_df.set_index("Country")

    abs_values = {c: {str(k): fmt(v) for k, v in abs26[c].items()} for c in COLUMNS}
    rel_values = {c: {str(k): fmt(v) for k, v in rel26[c].items()} for c in COLUMNS}

    print("pillar-wise sheets:")
    for filename, prefix, column in PILLAR_TARGETS:
        n = fill_pillar(PILLAR_DIR / filename, prefix, column, abs_values[column])
        print(f"  {filename:42s} {column:38s} {n} cells")

    print("consolidated absolute:")
    for column, n in fill_combined(ABS_2027, abs_values).items():
        print(f"  {column:38s} {n} cells")

    print("consolidated relative (from 2026 Relative):")
    rel_rename = {"Newly Funded AI Companies": "Newly Funded AI Companies per 1,000 LLCs"}
    for column, n in fill_combined(REL_2027, rel_values, rename=rel_rename).items():
        print(f"  {column:38s} {n} cells")


if __name__ == "__main__":
    main()
