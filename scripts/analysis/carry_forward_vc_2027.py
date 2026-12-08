"""Carry 2026 VC values into blank 2027 cells (partial, fill-only).

The 2027 VC series covers 35 of 71 countries.  This script fills the blank
2027 cells for countries that have a *positive* 2026 value, copying the 2026
figure verbatim.  It never overwrites a populated 2027 cell.

Targets:
  - data/SIDE 2027 - Absolute.csv (combined file)
  - data/2027 pillar-wise/SIDE 2027 Absolute - Sustain.csv (same values)

Countries whose only 2026 value is 0.0 (Chile, Türkiye) are deliberately left
blank: a carried zero adds no information and would score them at the bottom of
the indicator.

The 2027 Relative column is *not* written here.  It is derived from the
Absolute file by ``scripts/build_relative_2027.py`` (plain USD per person), so
run that afterwards:

    ./.venv/bin/python scripts/analysis/carry_forward_vc_2027.py --dry-run
    ./.venv/bin/python scripts/analysis/carry_forward_vc_2027.py
    ./.venv/bin/python scripts/build_relative_2027.py

Provenance is recorded in ``data/reference/2027 - carried forward.csv``.
"""
from __future__ import annotations

import argparse
import csv
import io
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import load_app_data  # noqa: E402

ABS_2026 = ROOT / "data/SIDE 2026 - Absolute.csv"
ABS_2027 = ROOT / "data/SIDE 2027 - Absolute.csv"
PILLAR_2027 = ROOT / "data/2027 pillar-wise/SIDE 2027 Absolute - Sustain.csv"

VC = "VC investments in AI and environmental sustainability by country (USD million)"
PILLAR_PREFIX = "VC investments in AI and environmental sustainability by country"


def fmt(value: float) -> str:
    """Copy a 2026 value with up to 10 significant digits, no exponent."""
    text = f"{float(value):.10g}"
    if "e" in text or "E" in text:
        text = f"{float(value):.10f}".rstrip("0").rstrip(".")
    return text


def read_rows(path: Path) -> tuple[list[list[str]], str, bool]:
    raw = path.read_bytes().decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    rows = list(csv.reader(io.StringIO(raw)))
    return rows, newline, raw.endswith("\n")


def write_rows(path: Path, rows: list[list[str]], newline: str, end_newline: bool) -> None:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=newline)
    writer.writerows(rows)
    text = buffer.getvalue()
    if end_newline and not text.endswith(newline):
        text += newline
    if not end_newline:
        text = text.rstrip("\r\n")
    path.write_text(text, encoding="utf-8")


def candidates() -> dict[str, float]:
    """Country -> 2026 value, for blank 2027 cells with a positive 2026 value."""
    old = load_app_data(ABS_2026).numeric_df.set_index("Country")[VC]
    new = load_app_data(ABS_2027).numeric_df.set_index("Country")[VC]
    out: dict[str, float] = {}
    for country in new.index:
        if country not in old.index:
            continue
        before, after = old[country], new[country]
        if math.isnan(after) and not math.isnan(before) and float(before) > 0:
            out[str(country)] = float(before)
    return out


def fill_combined(path: Path, values: dict[str, float], dry_run: bool) -> int:
    rows, newline, end_newline = read_rows(path)
    header = rows[0]
    country_at = header.index("Country")
    column_at = header.index(VC)

    written = 0
    seen: set[str] = set()
    for row in rows[1:]:
        if len(row) <= country_at:
            continue
        country = row[country_at].strip()
        if country not in values:
            continue
        seen.add(country)
        cell = row[column_at].strip() if column_at < len(row) else ""
        if cell:
            raise SystemExit(
                f"{path.name}: {country!r} already has {cell!r}; refusing to overwrite"
            )
        row[column_at] = fmt(values[country])
        written += 1

    missing = sorted(set(values) - seen)
    if missing:
        raise SystemExit(f"{path.name}: countries not found: {missing}")
    if not dry_run:
        write_rows(path, rows, newline, end_newline)
    return written


def fill_pillar(path: Path, values: dict[str, float], dry_run: bool) -> int:
    rows, newline, end_newline = read_rows(path)
    header = rows[0]
    country_at = header.index("Country")
    indicator_at = header.index("Indicator") if "Indicator" in header else 1
    countries = header[country_at + 1 :]

    target = None
    for row in rows[1:]:
        if indicator_at < len(row) and row[indicator_at].strip().startswith(PILLAR_PREFIX):
            target = row
            break
    if target is None:
        raise SystemExit(f"{path.name}: VC indicator row not found")

    written = 0
    for offset, country in enumerate(countries):
        country = country.strip()
        if country not in values:
            continue
        index = country_at + 1 + offset
        cell = target[index].strip() if index < len(target) else ""
        if cell:
            raise SystemExit(
                f"{path.name}: {country!r} already has {cell!r}; refusing to overwrite"
            )
        if index < len(target):
            target[index] = fmt(values[country])
        else:
            target.extend([""] * (index - len(target)) + [fmt(values[country])])
        written += 1

    missing = sorted(set(values) - {c.strip() for c in countries})
    if missing:
        raise SystemExit(f"{path.name}: countries not found: {missing}")
    if not dry_run:
        write_rows(path, rows, newline, end_newline)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    values = candidates()
    print(f"Carry candidates (positive 2026 value, blank 2027): {len(values)}")
    for country, value in sorted(values.items(), key=lambda item: -item[1]):
        print(f"  {country:30s} {value:g}")

    print("\nWriting:")
    n_abs = fill_combined(ABS_2027, values, args.dry_run)
    print(f"  {ABS_2027.relative_to(ROOT)}: {n_abs} cells")
    n_pillar = fill_pillar(PILLAR_2027, values, args.dry_run)
    print(f"  {PILLAR_2027.relative_to(ROOT)}: {n_pillar} cells")

    if args.dry_run:
        print("\nDry run: no files written")
    else:
        print("\nNow run: ./.venv/bin/python scripts/build_relative_2027.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
