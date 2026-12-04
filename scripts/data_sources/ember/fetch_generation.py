#!/usr/bin/env python3
"""Fetch Ember yearly electricity generation and build the 2027 denominator.

Downloads Ember's yearly generation file, keeps ``Total generation`` for
countries, and writes one row per SIDE country to
``data/derived/ember_total_generation.csv``.  That file supplies
``Total_electricity_generation_GWh`` in ``data/denominators.csv``, the
denominator of the Relative "Renewable energy share of electricity
production (%)" indicator.

Vintage
-------
The 2027 Absolute renewable total (``Total renewable energy production
(GWh)``) is 2023 data.  ``--calibrate`` reproduces the check: for each year,
implied total generation (renewable GWh / published share) is compared with
Ember's total.  2023 is the closest year by a wide margin (median gap 1.7%,
against 5-8% for the neighbouring years), so ``YEAR = 2023`` is used.  The
published share and Ember's totals are different sources, so the derived share
will not reproduce the published one exactly; the median gap is 1.7% and the
largest (Indonesia) 26%.  That is the cost of an independent denominator and is
recorded in the ADR.

Ukraine has no Ember 2023 value (the war gap), so its last observation (2022)
is used and flagged in ``Source_year``.

Run:
    ./.venv/bin/python scripts/data_sources/ember/fetch_generation.py --calibrate
    ./.venv/bin/python scripts/data_sources/ember/fetch_generation.py
"""
from __future__ import annotations

import argparse
import csv
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

CACHE = ROOT / "data" / "derived" / "ember" / "generation_yearly_global.csv"
OUT = ROOT / "data" / "derived" / "ember_total_generation.csv"
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
RELATIVE_SUSTAIN = ROOT / "data" / "Relative-sustain.csv"
URL = (
    "https://files.ember-energy.org/public-downloads/generation/outputs/"
    "release_generation_yearly_global.csv"
)
YEAR = 2023

# Ember's spellings that differ from the SIDE country names.
ALIASES = {
    "Philippines": "The Philippines",
    "Republic of Korea": "South Korea",
    "Russian Federation": "Russia",
    "United States of America": "United States",
}


def download() -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    print(f"downloading {URL}")
    with urllib.request.urlopen(URL, timeout=120) as response:
        CACHE.write_bytes(response.read())
    print(f"  {CACHE.relative_to(ROOT)}  ({CACHE.stat().st_size / 1e6:.1f} MB)")


def load_generation() -> "dict[tuple[str, int], float]":
    import pandas as pd

    frame = pd.read_csv(CACHE)
    frame = frame[
        (frame["Electricity source"] == "Total generation")
        & (frame["Area type"] == "Country or economy")
    ]
    frame = frame.assign(Area=frame["Area"].replace({v: k for k, v in ALIASES.items()}))
    frame = frame.rename(columns={"Generation (TWh)": "Generation_TWh"})
    return {
        (area, int(year)): float(total)
        for area, year, total in zip(frame.Area, frame.Year, frame.Generation_TWh)
    }


def side_countries() -> list[str]:
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        return [row["Country"].strip() for row in csv.DictReader(handle) if row["Country"].strip()]


def calibrate(series: "dict[tuple[str, int], float]") -> None:
    """Report, per year, how well Ember totals reproduce the published shares."""
    import numpy as np
    import pandas as pd

    countries = side_countries()
    absolute = pd.read_csv(ABSOLUTE, dtype=str, keep_default_na=False)
    relative = pd.read_csv(RELATIVE_SUSTAIN, dtype=str, keep_default_na=False).iloc[: len(countries)]

    def number(column):
        cleaned = column.astype(str).str.strip().str.replace(",", "", regex=False)
        return pd.to_numeric(cleaned.where(~cleaned.isin(["", "-"])), errors="coerce")

    renewable = number(absolute["Total renewable energy production (GWh)"]).to_numpy()
    share = number(relative.iloc[:, 47]).to_numpy()

    print("year   n   median gap   p90 gap")
    for year in range(2019, 2026):
        errors = []
        for index, country in enumerate(countries):
            total = series.get((country, year))
            if not np.isfinite(share[index]) or share[index] == 0 or total is None:
                continue
            implied = renewable[index] / (share[index] / 100)
            errors.append(abs(implied / (total * 1000) - 1))
        if errors:
            errors = np.array(errors)
            print(
                f"{year}  {len(errors):>2}   {np.median(errors) * 100:6.2f}%"
                f"      {np.quantile(errors, 0.9) * 100:6.2f}%"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="re-download the Ember file")
    parser.add_argument("--calibrate", action="store_true", help="print the vintage check and stop")
    args = parser.parse_args()

    if args.refresh or not CACHE.exists():
        download()
    series = load_generation()

    if args.calibrate:
        calibrate(series)
        return 0

    rows = []
    carried = []
    missing = []
    for country in side_countries():
        total = series.get((country, YEAR))
        source_year = YEAR
        if total is None:
            earlier = [year for (area, year) in series if area == country and year <= YEAR]
            if not earlier:
                missing.append(country)
                continue
            source_year = max(earlier)
            total = series[(country, source_year)]
            carried.append((country, source_year))
        rows.append(
            {
                "Country": country,
                "Total_electricity_generation_GWh": f"{total * 1000:.0f}",
                "Source_year": str(source_year),
            }
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=["Country", "Total_electricity_generation_GWh", "Source_year"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {OUT.relative_to(ROOT)}  ({len(rows)}/{len(side_countries())} countries, {YEAR})")
    for country, year in carried:
        print(f"  carried back: {country} -> {year}")
    if missing:
        print(f"  no Ember observation: {missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
