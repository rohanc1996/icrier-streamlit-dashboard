"""Add the 2027 Drones revenue series from the `latest_` Innovate working sheet
into the pillar-wise Innovate CSV and the combined Absolute CSV.

One-off ingestion for the 2027 batch of pillar sheets. Source of the values is
`data/2027 pillar-wise/latest_SIDE 2027 Data - Innovate.csv`; the script is
idempotent with respect to the target files (it rewrites the same cells).

Run from the repo root:
    ./.venv/bin/python scripts/analysis/add_2027_drones.py
"""

from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data/2027 pillar-wise/latest_SIDE 2027 Data - Innovate.csv"
PILLAR = ROOT / "data/2027 pillar-wise/SIDE 2027 Absolute - Innovate.csv"
COMBINED = ROOT / "data/SIDE 2027 - Absolute.csv"

SRC_INDICATOR = "Drones revenue"
PILLAR_INDICATOR = "Drones revenue  in mn $"
COMBINED_COLUMN = "Drones revenue (millions of USD)"

# Pillar-wise country header -> combined country name
COMBINED_NAMES = {
    "S. Korea": "Republic of Korea",
    "Dom Rep": "Dominican Republic",
    "S Arabia": "Saudi Arabia",
    "S Africa": "South Africa",
    "UAE": "United Arab Emirates",
    "UK": "United Kingdom",
    "USA": "United States of America",
    "Russia": "Russian Federation",
}


def read_rows(path: Path) -> list[list[str]]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return list(csv.reader(fh))


def write_rows(path: Path, rows: list[list[str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        csv.writer(fh, lineterminator="\r\n").writerows(rows)


def indicator_values(rows: list[list[str]], prefix: str) -> tuple[int, dict[str, str]]:
    header = rows[0]
    ci = header.index("Country")
    ii = header.index("Indicator") if "Indicator" in header else 1
    for r in rows[1:]:
        if ii < len(r) and r[ii].strip().startswith(prefix):
            return ci, dict(zip(header[ci + 1:], r[ci + 1:]))
    raise SystemExit(f"indicator not found: {prefix}")


def main() -> None:
    src = read_rows(SRC)
    ci, values = indicator_values(src, SRC_INDICATOR)
    filled = {c: v.strip() for c, v in values.items() if v.strip()}
    print(f"source: {len(filled)} countries with a value")

    # 1. pillar-wise Innovate CSV
    pillar = read_rows(PILLAR)
    pci = pillar[0].index("Country")
    pii = pillar[0].index("Indicator")
    target = None
    for r in pillar[1:]:
        if pii < len(r) and r[pii].strip().startswith(PILLAR_INDICATOR.strip()):
            target = r
            break
    if target is None:
        raise SystemExit(f"row not found in {PILLAR}")
    for idx, cname in enumerate(pillar[0][pci + 1:], start=pci + 1):
        target[idx] = filled.get(cname, "")
    write_rows(PILLAR, pillar)
    print(f"updated {PILLAR.relative_to(ROOT)}")

    # 2. combined Absolute CSV
    combined = read_rows(COMBINED)
    chdr = combined[0]
    col = chdr.index(COMBINED_COLUMN)
    by_country = {}
    for cname, val in filled.items():
        by_country[COMBINED_NAMES.get(cname, cname)] = val.replace(",", "")
    written = 0
    for r in combined[1:]:
        if not r or not r[0].strip():
            continue
        if r[0] in by_country:
            r[col] = by_country[r[0]]
            written += 1
    missing = [c for c in src[0][ci + 1:] if c in filled and COMBINED_NAMES.get(c, c) not in {r[0] for r in combined[1:]}]
    write_rows(COMBINED, combined)
    print(f"updated {COMBINED.relative_to(ROOT)} ({written} cells)")
    if missing:
        print("WARNING unmatched countries:", missing)


if __name__ == "__main__":
    main()
