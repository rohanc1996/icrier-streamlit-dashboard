#!/usr/bin/env python3
"""Build the 2027 gender-parity indicator for the CONNECT pillar.

Indicator
---------
``Number of women needed to reach gender parity in internet use``

    women_needed = female_population(year) x (male_rate - female_rate) / 100

where the rates are WDI ``IT.NET.USER.MA.ZS`` / ``.FE.ZS`` (individuals using the
internet, % of the male / female population) and ``year`` is the country's
latest year at or after ``MIN_YEAR`` with both rates present.  Positive values
are women who would need to start using the internet for the female rate to
match the male rate; negative values are women who would need to stop.

Applies to the 2027 edition only.  The 2024 column of the same name is a
different definition and stays frozen (docs/decisions/0021-gender-parity-2027.md).

Inputs
------
- ``scripts/data_sources/world_bank/cache/gender_internet_wdi.json``
- ``scripts/data_sources/undesa/cache/undes_population_female.json``

Outputs
-------
- ``data/derived/gender_parity/gender_parity_2027.csv`` -- one auditable row per
  country: year, both rates, female population and the parity count.
- ``data/inputs/2027/gender-gap.csv`` -- the same
  series in the folder's indicator-rows x country-columns layout.
- the matching column in ``data/SIDE 2027 - Absolute.csv``.

Run:  python scripts/build_gender_parity_2027.py
      python scripts/build_gender_parity_2027.py --dry-run
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "data_sources" / "itu"))

from fetch_undes import ISO3  # noqa: E402

GENDER_CACHE = (
    ROOT / "scripts" / "data_sources" / "world_bank" / "cache" / "gender_internet_wdi.json"
)
POPULATION_CACHE = (
    ROOT / "scripts" / "data_sources" / "undesa" / "cache" / "undes_population_female.json"
)
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
OUT = ROOT / "data" / "derived" / "gender_parity" / "gender_parity_2027.csv"
TRANSPOSED = (
    ROOT / "data" / "inputs" / "2027" / "gender-gap.csv"
)
DENOMINATORS = ROOT / "data" / "denominators.csv"

INDICATOR = "Number of women needed to reach gender parity in internet use"
COLUMN = (
    "Gender gap - Number of women that need to use the internet "
    "(or stop using the internet, if negative) to achieve parity in "
    "internet penetration rate"
)
MIN_YEAR = 2020


def read_inputs() -> tuple[dict, dict]:
    gender = json.loads(GENDER_CACHE.read_text(encoding="utf-8"))
    population = json.loads(POPULATION_CACHE.read_text(encoding="utf-8"))
    return gender["values"], population


def parity_rows() -> list[dict]:
    gender, female_population = read_inputs()
    rows: list[dict] = []
    for country, iso in ISO3.items():
        series = gender.get(iso, {})
        years = [
            year
            for year, values in series.items()
            if int(year) >= MIN_YEAR
            and "male" in values
            and "female" in values
            and year in female_population.get(iso, {})
        ]
        record = {
            "Country": country,
            "ISO3": iso,
            "Year": "",
            "Male_pct": "",
            "Female_pct": "",
            "Female_population": "",
            "Women_needed": "",
        }
        if years:
            year = max(years, key=int)
            male = series[year]["male"]
            female = series[year]["female"]
            population = female_population[iso][year]
            record.update(
                {
                    "Year": year,
                    "Male_pct": repr(male),
                    "Female_pct": repr(female),
                    "Female_population": str(int(round(population))),
                    "Women_needed": str(int(round(population * (male - female) / 100))),
                }
            )
        rows.append(record)
    return rows


def write_derived(rows: list[dict]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


# Rows of the transposed extract, in the same shape as the other files in
# ``data/inputs/2027/``: one row per measure, one column per
# country.  ``Data year`` carries the year behind every rate, because it varies
# by country.
TRANSPOSED_ROWS = (
    ("Number of women needed to reach gender parity in internet use", "Women_needed"),
    ("Male internet users (% of male population, WDI/ITU)", "Male_pct"),
    ("Female internet users (% of female population, WDI/ITU)", "Female_pct"),
    ("Female population (UN DESA WPP 2024, absolute numbers)", "Female_population"),
    ("Number of internet users (average of Findex and Statista, 2025)", "IU"),
    ("Data year", "Year"),
)


def read_internet_users() -> dict[str, str]:
    with DENOMINATORS.open(newline="", encoding="utf-8") as handle:
        return {
            row["Country"]: row["Internet_users_avg_findex24_statista26"]
            for row in csv.DictReader(handle)
        }


def write_transposed(rows: list[dict]) -> None:
    internet_users = read_internet_users()
    by_country = {row["Country"]: row for row in rows}
    countries = list(ISO3)
    table: list[list[str]] = [["Indicator"] + countries]
    for label, field in TRANSPOSED_ROWS:
        values = []
        for country in countries:
            if field == "IU":
                raw = internet_users.get(country, "")
                values.append(f"{int(round(float(raw))):,}" if raw else "")
                continue
            value = by_country[country][field]
            if value == "":
                values.append("")
            elif field == "Year":
                values.append(value)
            elif field in ("Male_pct", "Female_pct"):
                values.append(f"{float(value):.4f}")
            else:
                values.append(f"{int(value):,}")
        table.append([label] + values)

    with TRANSPOSED.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle).writerows(table)


def write_absolute(rows: list[dict]) -> None:
    """Replace the indicator's column in the combined Absolute edition."""
    raw = ABSOLUTE.read_bytes().decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    had_final_newline = raw.endswith(("\n", "\r"))
    table = list(csv.reader(raw.splitlines()))
    header = table[0]
    country_col = header.index("Country")
    value_col = header.index(COLUMN)
    by_country = {row["Country"]: row["Women_needed"] for row in rows}

    for row in table[1:]:
        if len(row) <= country_col:
            continue
        country = row[country_col].strip()
        if country not in by_country:
            continue
        value = by_country[country]
        formatted = "" if value == "" else str(int(value))
        if len(row) <= value_col:
            row.extend([""] * (value_col + 1 - len(row)))
        row[value_col] = formatted

    buffer = io.StringIO()
    csv.writer(buffer, lineterminator=newline).writerows(table)
    text = buffer.getvalue()
    if not had_final_newline and text.endswith(newline):
        text = text[: -len(newline)]
    ABSOLUTE.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report without writing")
    args = parser.parse_args()

    rows = parity_rows()
    filled = [row for row in rows if row["Women_needed"] != ""]
    blank = [row["Country"] for row in rows if row["Women_needed"] == ""]
    if args.dry_run:
        for row in filled:
            print(
                f"{row['Country']:<24}{row['Year']}  "
                f"{float(row['Male_pct']):.1f} / {float(row['Female_pct']):.1f}  "
                f"{int(row['Women_needed']):>12,}"
            )
    else:
        write_derived(rows)
        write_absolute(rows)
        write_transposed(rows)
        print(f"Wrote {OUT}")
        print(f"Wrote {TRANSPOSED}")
        print(f"Updated {ABSOLUTE}")

    print(f"{len(filled)}/{len(rows)} countries; blank: {', '.join(blank) or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
