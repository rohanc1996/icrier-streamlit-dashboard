#!/usr/bin/env python3
"""Build a 2027 relative pillar-wise working sheet from the Relative edition.

Mirrors ``SIDE 2027 Absolute - <Pillar>.csv``: indicator rows x 71 country
columns, with ``#, Indicator, Year, Country`` metadata.  Values are copied
verbatim from ``data/SIDE 2027 - Relative.csv``; only indicators that are CHIPS
leaves of the pillar are included, in the order they appear in the absolute
sheet.

``Year`` is composite, in the style of the Connect sheet: the indicator's own
data year from the absolute sheet, followed by the vintage of its denominator
(``2026; internet users: statista 2026, findex 2024``).  Rows carried unchanged
from the Absolute file get the bare year.

Run:
    ./.venv/bin/python scripts/build_relative_pillar.py --pillar Harness --dry-run
    ./.venv/bin/python scripts/build_relative_pillar.py --pillar Harness
    ./.venv/bin/python scripts/build_relative_pillar.py --pillar Harness --check
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips_hierarchy as H, loader  # noqa: E402

RELATIVE = ROOT / "data" / "SIDE 2027 - Relative.csv"
PILLAR_DIR = ROOT / "data" / "2027 pillar-wise"
YEAR = "2027"

HEADER = ["#", "Indicator", "Year", "Country"]

# Denominator vintage labels.  Subscription and labour years vary by country,
# so they are stated as a range rather than a single year.
BASE_YEARS = {
    "iu": "internet users: statista 2026, findex 2024",
    "pop": "population 2025",
    "gdp": "GDP 2025",
    "labour": "labour force 2021/2025 by country",
    "fixed_subs": "fixed subscriptions 2023-2025 by country",
    "mobile_subs": "mobile subscriptions 2024-2025 by country",
    "smartphone": "smartphone users: statista 2026, findex 2024",
}


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    # dataclasses looks its module up in sys.modules while decorating.
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def canonical_target(builder, mapping: dict, label: str) -> str | None:
    """Sheet label -> canonical Absolute column, via the loader's aliases."""
    target = mapping.get(label)
    if not target:
        return None
    published = builder.HEADER_FIXES.get(target, target)
    adjust = loader.EDITION_ADJUSTMENTS.get(YEAR, {})
    resolved = adjust.get(published, (published, 1.0))[0]
    # Headers are whitespace-collapsed when the dataset is loaded, while the
    # working sheets keep doubled spaces (``(HC)  (PPP)``), so compare on the
    # collapsed spelling or the leaf is silently dropped.
    return " ".join(resolved.split())


def load_relative_raw() -> tuple[list[str], list[str], dict[str, dict[str, str]]]:
    """Header, countries (in file order) and country -> {header: raw cell}."""
    with RELATIVE.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = [name.strip() for name in rows[0]]
    country_at = header.index("Country")
    countries: list[str] = []
    table: dict[str, dict[str, str]] = {}
    for row in rows[1:]:
        country = row[country_at].strip() if country_at < len(row) else ""
        if not country or country == "Coefficient of variation":
            continue
        countries.append(country)
        table[country] = {
            name: (row[idx].strip() if idx < len(row) else "")
            for idx, name in enumerate(header)
        }
    return header, countries, table


def raw_header_for(header: list[str], canonical: str) -> str | None:
    """Raw relative header that the loader would rename to ``canonical``.

    Uses the loader's own map rather than an exact dict lookup: several relative
    headers carry doubled spaces (``(LC)  (% of GNI PC)``) that the loader
    matches on the canonical key, so an exact lookup silently misses them.
    """
    rename = loader._relative_rename_map(header)
    for name in header:
        if rename.get(name, name) == canonical:
            return name
    return None


def build(pillar: str):
    builder = load_module("build_2027_absolute", ROOT / "scripts" / "build_2027_absolute.py")
    relative_specs = load_module("build_relative_2027", ROOT / "scripts" / "build_relative_2027.py")

    raw_header, countries, table = load_relative_raw()

    absolute = loader.load_app_data(ROOT / "data" / "SIDE 2027 - Absolute.csv")
    relative = loader.load_app_data(RELATIVE)
    abs_pillars, _ = H.resolve_hierarchy(set(absolute.numeric_df.columns))
    rel_pillars, _ = H.resolve_hierarchy(set(relative.numeric_df.columns))

    def leaves(pillars, name):
        for pillar_node in pillars:
            if pillar_node.name != name:
                continue
            out = []
            for sub in pillar_node.sub_pillars:
                out.extend(sub.leaves or [leaf for group in sub.groups for leaf in group.leaves])
            return out
        return []

    rel_by_name = {leaf.name: leaf for leaf in leaves(rel_pillars, pillar.upper())}
    abs_leaf_columns = {leaf.column for leaf in leaves(abs_pillars, pillar.upper())}

    sheet = PILLAR_DIR / f"SIDE 2027 Absolute - {pillar}.csv"
    with sheet.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = [name.strip() for name in rows[0]]
    indicator_at = header.index("Indicator")
    year_at = header.index("Year")
    mapping = builder.MAPPING[sheet.name]

    specs_by_column = {spec.absolute_column: spec for spec in relative_specs.SPECS}

    out: list[list[str]] = []
    for row in rows[1:]:
        label = row[indicator_at].strip() if indicator_at < len(row) else ""
        if not label:
            continue
        canonical = canonical_target(builder, mapping, label)
        if canonical not in abs_leaf_columns:
            continue
        rel_leaf = rel_by_name.get(next(
            leaf.name for leaf in leaves(abs_pillars, pillar.upper()) if leaf.column == canonical
        ))
        if rel_leaf is None or rel_leaf.column is None:
            continue
        raw = raw_header_for(raw_header, rel_leaf.column)
        if raw is None:
            raise SystemExit(f"no relative header resolves to {rel_leaf.column!r}")
        data_year = row[year_at].strip() if year_at < len(row) else ""
        spec = specs_by_column.get(canonical)
        if spec is not None and spec.copy:
            year_text = data_year
        elif spec is not None:
            base = BASE_YEARS.get(spec.denominator, spec.denominator)
            year_text = f"{data_year}; {base}" if data_year else base
            if spec.ppp:
                year_text += "; PPP 2024/2025 by country"
        elif "percent of gdp" in raw.lower():
            year_text = f"{data_year}; GDP 2025" if data_year else "GDP 2025"
        else:
            year_text = data_year
        out.append([raw, year_text] + [table.get(country, {}).get(raw, "") for country in countries])

    return countries, out


def write_sheet(pillar: str, countries: list[str], rows: list[list[str]]) -> Path:
    path = PILLAR_DIR / f"SIDE 2027 Relative - {pillar}.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(HEADER + countries)
        for number, (indicator, year_text, *values) in enumerate(rows, start=1):
            writer.writerow([str(number), indicator, year_text, ""] + values)
    return path


def check(pillar: str, countries: list[str], rows: list[list[str]]) -> int:
    path = PILLAR_DIR / f"SIDE 2027 Relative - {pillar}.csv"
    if not path.exists():
        print(f"{path.name} does not exist")
        return 1
    with path.open(newline="", encoding="utf-8") as handle:
        existing = list(csv.reader(handle))
    expected = [HEADER + countries]
    for number, (indicator, year_text, *values) in enumerate(rows, start=1):
        expected.append([str(number), indicator, year_text, ""] + values)
    if existing == expected:
        print(f"{path.name}: {len(rows)} rows match")
        return 0
    for line, (got, want) in enumerate(zip(existing, expected), start=1):
        if got != want:
            diffs = [i for i, (a, b) in enumerate(zip(got, want)) if a != b]
            print(f"line {line}: {len(diffs)} differing cells (first at column {diffs[0] if diffs else '?'})")
            break
    print(f"{path.name}: differs from the Relative file")
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pillar", default="Harness")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    countries, rows = build(args.pillar)
    print(f"{args.pillar}: {len(rows)} indicators x {len(countries)} countries")
    for indicator, year_text, *values in rows:
        filled = sum(1 for value in values if value)
        print(f"  {filled:>2}/71  {indicator[:58]:58s} | {year_text[:52]}")

    if args.check:
        return check(args.pillar, countries, rows)
    if args.dry_run:
        print("Dry run: no files written")
        return 0
    path = write_sheet(args.pillar, countries, rows)
    print(f"Wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
