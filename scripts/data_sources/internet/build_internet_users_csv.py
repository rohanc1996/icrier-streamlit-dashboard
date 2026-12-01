#!/usr/bin/env python3
"""Build the transposed internet-users CSV for the SIDE 2027 Connect pillar.

Method (SIDE 2027, decided with the team):

    Statista users = Statista 2026 internet-user count
    Findex users   = Findex 2024 rate (% age 15+) x UNDESA 2025 *total* population
    Users          = average(Statista users, Findex users)

The Findex rate is deliberately applied to the whole population, not to the 15+
population the survey covers: the team's assumption is that internet-use
prevalence holds for the full population. This is the internet-specific
half of the method; smartphone users keep the 15+ base because under-15
smartphone ownership is negligible. See ``docs/decisions/0006``.

Where the average exceeds UNDESA population, it is capped at the population
(count cannot exceed 100% of people). Currently that applies to Qatar,
Saudi Arabia and the UAE; the builder prints every cap it applies.

Qatar, Rwanda and the United Arab Emirates are not in the 2024 Findex wave,
so they use the Statista count alone.

Inputs:
    data/reference/statista 2026 Internet User Counts.csv
    scripts/data_sources/world_bank/cache/findex_internet_2024.json
    scripts/data_sources/itu/cache/undes_population.json

Output: data/2027 individual indicators/internet-users-transposed.csv

Run:  python scripts/data_sources/internet/build_internet_users_csv.py
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "itu"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "world_bank"))

from fetch_findex import fetch as fetch_findex  # noqa: E402
from fetch_undes import ISO3, fetch as fetch_population  # noqa: E402

COUNTRY_REF = ROOT / "data" / "SIDE 2027 - Absolute.csv"
STATISTA = ROOT / "data" / "reference" / "statista 2026 Internet User Counts.csv"
OUT = (
    ROOT
    / "data"
    / "2027 individual indicators"
    / "internet-users-transposed.csv"
)

POPULATION_YEAR = "2025"

STATISTA_MILLIONS = "Statista internet users (millions, 2026)"
STATISTA_ABS = "Statista internet users (absolute numbers)"
FINDEX_PCT = "Findex internet use (% of population, 2024)"
FINDEX_ABS = "Findex internet users (absolute numbers)"
POPULATION = f"UNDESA total population ({POPULATION_YEAR})"
AVG_ABS = "Number of internet users (average of Statista and Findex, absolute numbers)"
AVG_PCT = "Internet users (% of total population)"
STATISTA_YEAR = "Statista data year"
FINDEX_YEAR = "Findex data year"
POP_YEAR = "UNDESA population data year"

ROWS = [
    STATISTA_MILLIONS,
    STATISTA_ABS,
    FINDEX_PCT,
    FINDEX_ABS,
    POPULATION,
    AVG_ABS,
    AVG_PCT,
    STATISTA_YEAR,
    FINDEX_YEAR,
    POP_YEAR,
]


def side_countries() -> list[str]:
    with COUNTRY_REF.open(newline="", encoding="utf-8") as fh:
        return [
            row[0]
            for row in list(csv.reader(fh))[1:]
            if row and row[0] and row[0] != "Coefficient of variation"
        ]


def statista_users() -> dict[str, float | None]:
    """Return country -> Statista internet users in millions.

    The reference file strips footnote markers (``†``) from country names and
    ends with a ``Sources:`` block that is not data.
    """
    values: dict[str, float | None] = {}
    with STATISTA.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.reader(fh):
            if not row or not row[0].strip() or row[0].strip() == "Sources:":
                break
            if row[0].strip() == "Country":
                continue
            country = re.sub("\u2020", "", row[0]).strip()
            try:
                values[country] = float(row[1].replace(",", ""))
            except (IndexError, ValueError):
                values[country] = None
    return values


def fmt_rate(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def fmt_count(value: float | None) -> str:
    return "-" if value is None else f"{value:,.0f}"


def main() -> int:
    countries = side_countries()
    statista = statista_users()
    findex = fetch_findex(use_cache=True)
    population = fetch_population(use_cache=True)

    findex_rates = findex["values"]
    populations = {iso: years.get(POPULATION_YEAR) for iso, years in population.items()}

    columns: dict[str, list[str]] = {row: [] for row in ROWS}
    capped: list[tuple[str, float]] = []

    for country in countries:
        iso = ISO3[country]
        statista_millions = statista.get(country)
        if statista_millions is not None and pd.isna(statista_millions):
            statista_millions = None
        statista_abs = (
            statista_millions * 1_000_000
            if statista_millions is not None
            else None
        )

        findex_rate = findex_rates.get(iso)
        pop = populations.get(iso)
        findex_abs = (
            findex_rate / 100 * pop
            if findex_rate is not None and pop is not None
            else None
        )

        estimates = [v for v in (statista_abs, findex_abs) if v is not None]
        average = sum(estimates) / len(estimates) if estimates else None
        if average is not None and pop is not None and average > pop:
            # The Statista leg can exceed UNDESA population. Cap the count at
            # the population (docs/decisions/0006) rather than report >100%.
            capped.append((country, average / pop * 100))
            average = pop
        average_pct = (
            average / pop * 100
            if average is not None and pop is not None
            else None
        )

        columns[STATISTA_MILLIONS].append(fmt_rate(statista_millions))
        columns[STATISTA_ABS].append(fmt_count(statista_abs))
        columns[FINDEX_PCT].append(fmt_rate(findex_rate))
        columns[FINDEX_ABS].append(fmt_count(findex_abs))
        columns[POPULATION].append(fmt_count(pop))
        columns[AVG_ABS].append(fmt_count(average))
        columns[AVG_PCT].append(fmt_rate(average_pct))
        columns[STATISTA_YEAR].append("2026" if statista_millions is not None else "-")
        columns[FINDEX_YEAR].append("2024" if findex_rate is not None else "-")
        columns[POP_YEAR].append(POPULATION_YEAR if pop is not None else "-")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Indicator"] + countries)
        for row in ROWS:
            writer.writerow([row] + columns[row])

    missing_findex = [
        c for c, value in zip(countries, columns[FINDEX_PCT]) if value == "-"
    ]
    print(
        f"Wrote {OUT} ({len(countries)} countries; "
        f"Findex missing {', '.join(missing_findex) or 'none'}; "
        f"capped at UNDESA {POPULATION_YEAR} population: "
        f"{', '.join(f'{c} (was {v:.1f}%)' for c, v in capped) or 'none'})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
