"""Add the 2027 unicorn valuation series from the source relative sheet.

Source:  ``data/2027 individual indicators/to get unicorns from - relative.csv``
         (a full Relative export with column 26 filled).

Writes:
  - ``data/SIDE 2027 - Relative.csv``  -> the ``% of GDP`` column, copied as-is
  - ``data/SIDE 2027 - Absolute.csv``   -> ``Valuation of Unicorns (Millions of USD)``
    derived as ``pct / 100 * GDP_2025_USD / 1e6``
  - ``data/2027 pillar-wise/SIDE 2027 Absolute - Innovate.csv`` -> same absolute
    values on the ``Total Unicorn Valuation in`` row

Viet Nam stays blank (its 2026 value is not carried).

Run from the repo root:
    ./.venv/bin/python scripts/analysis/add_2027_unicorns.py
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

import pandas as pd  # noqa: E402

from core.loader import load_app_data, parse_numeric  # noqa: E402

SRC = ROOT / "data/2027 individual indicators/to get unicorns from - relative.csv"
REL = ROOT / "data/SIDE 2027 - Relative.csv"
ABS = ROOT / "data/SIDE 2027 - Absolute.csv"
ABS_2026 = ROOT / "data/SIDE 2026 - Absolute.csv"
PILLAR = ROOT / "data/2027 pillar-wise/SIDE 2027 Absolute - Innovate.csv"
DENOMINATORS = ROOT / "data/denominators.csv"

REL_COLUMN = "Valuation of Unicorns as a percent of GDP"
ABS_COLUMN = "Valuation of Unicorns (Millions of USD)"
PILLAR_PREFIX = "Total Unicorn Valuation in"

# The 2027 source sheet has ``#N/A`` for Viet Nam.  Its published series has
# barely moved (5,270 mn USD in SIDE 2025, 5,300 mn in SIDE 2026), so the 2027
# value reuses the 2026 Absolute figure and the Relative is re-derived on the
# 2027 GDP base.  See docs/decisions/0010-2027-vietnam-unicorn.md.
VIET_NAM = "Viet Nam"

COUNTRY_TO_SHORT = {
    "Dominican Republic": "Dom Rep",
    "Republic of Korea": "S. Korea",
    "Russian Federation": "Russia",
    "Saudi Arabia": "S Arabia",
    "South Africa": "S Africa",
    "United Arab Emirates": "UAE",
    "United Kingdom": "UK",
    "United States of America": "USA",
}


def fmt(value: float | None) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return f"{float(value):.10g}"


def read_rows(path: Path) -> tuple[list[list[str]], bool]:
    raw = path.read_text(encoding="utf-8-sig")
    return list(csv.reader(raw.splitlines())), raw.endswith("\n")


def write_rows(path: Path, rows: list[list[str]], ends_newline: bool) -> None:
    text = "\r\n".join(",".join(_quote(c) for c in row) for row in rows)
    if ends_newline:
        text += "\r\n"
    path.write_text(text, encoding="utf-8")


def _quote(cell: str) -> str:
    if any(ch in cell for ch in ',"\r\n'):
        return '"' + cell.replace('"', '""') + '"'
    return cell


def main() -> None:
    # Percentages keyed by canonical country name.
    src_rows, _ = read_rows(SRC)
    sh = src_rows[0]
    si = sh.index(REL_COLUMN)
    sci = sh.index("Country")
    pct = {
        row[sci]: row[si].strip()
        for row in src_rows[1:]
        if len(row) > si
        and row[sci].strip()
        and row[si].strip()
        and not pd.isna(parse_numeric(pd.Series([row[si]])).iloc[0])
    }
    print(f"source values: {len(pct)}")

    # GDP_2025 denominator (USD) -> absolute USD millions.
    den = pd.read_csv(DENOMINATORS).set_index("Country")["GDP_2025_USD"]

    # Viet Nam: no usable source value, reuse the 2026 Absolute figure and
    # re-derive the relative on the 2027 GDP base.
    d26 = load_app_data(ABS_2026).numeric_df.set_index("Country")
    viet_nam_absolute = float(d26.loc[VIET_NAM, ABS_COLUMN])
    viet_nam_pct = viet_nam_absolute * 1e6 / float(den[VIET_NAM]) * 100
    pct[VIET_NAM] = f"{viet_nam_pct:.2f}"
    print(f"Viet Nam: {viet_nam_absolute:g} mn USD -> {viet_nam_pct:.4f}% "
          f"(stored {pct[VIET_NAM]})")

    # 1. Relative file: copy the % column verbatim.
    rel_rows, rel_ends = read_rows(REL)
    rh = rel_rows[0]
    rci = rh.index("Country")
    ri = rh.index(REL_COLUMN)
    for row in rel_rows[1:]:
        if len(row) <= rci:
            continue
        country = row[rci].strip()
        if not country:
            continue
        row[ri] = pct.get(country, "")
    write_rows(REL, rel_rows, rel_ends)

    absolute: dict[str, float] = {}
    for country, value in pct.items():
        gdp = den.get(country)
        p = parse_numeric(pd.Series([value])).iloc[0]
        if gdp is None or pd.isna(gdp) or pd.isna(p):
            continue
        absolute[country] = float(p) / 100.0 * float(gdp) / 1e6
    absolute[VIET_NAM] = viet_nam_absolute

    # 3. Absolute file.
    abs_rows, abs_ends = read_rows(ABS)
    ah = abs_rows[0]
    aci = ah.index("Country")
    ai = ah.index(ABS_COLUMN)
    n = 0
    for row in abs_rows[1:]:
        if len(row) <= aci:
            continue
        country = row[aci].strip()
        if not country:
            continue
        row[ai] = fmt(absolute.get(country))
        n += bool(row[ai])
    write_rows(ABS, abs_rows, abs_ends)

    # 4. Pillar-wise Innovate sheet.
    p_rows, p_ends = read_rows(PILLAR)
    ph = p_rows[0]
    pci = ph.index("Country")
    pii = ph.index("Indicator")
    target = None
    for row in p_rows[1:]:
        if pii < len(row) and row[pii].strip().startswith(PILLAR_PREFIX):
            target = row
            break
    if target is None:
        raise SystemExit(f"row not found: {PILLAR_PREFIX!r}")
    for idx, short in enumerate(ph[pci + 1:], start=pci + 1):
        # short names are only defined for a handful of countries
        canonical = {v: k for k, v in COUNTRY_TO_SHORT.items()}.get(short, short)
        target[idx] = fmt(absolute.get(canonical))
    write_rows(PILLAR, p_rows, p_ends)

    print(f"absolute values: {n}")


if __name__ == "__main__":
    main()
