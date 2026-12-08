#!/usr/bin/env python3
"""Fetch UN DESA WPP 2024 female population for the SIDE 2027 gender indicator.

Source: WPP 2024 bulk download, ``WPP2024_TotalPopulationBySex.csv.gz`` -- the
same file ``scripts/data_sources/itu/fetch_undes.py`` builds the total
population cache from.  This fetcher keeps ``PopFemale`` (medium variant,
persons) for the 71 SIDE countries and caches it separately, so
``undes_population.json`` stays untouched.

The gender-parity indicator needs the female population of the *same* year as
the WDI internet-use rates, which is why the cache keeps every year and not
just 2025.

Run:  python scripts/data_sources/undesa/fetch_undes_female.py
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "itu"))

from fetch_undes import ISO3, URL  # noqa: E402

CACHE = Path(__file__).resolve().parent / "cache" / "undes_population_female.json"
ISO_CODES = set(ISO3.values())
MIN_YEAR = 2015


def fetch(use_cache: bool = True) -> dict[str, dict[str, float]]:
    if use_cache and CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))

    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        raw = gzip.decompress(resp.read())
    text = raw.decode("utf-8-sig", "ignore")

    population: dict[str, dict[str, float]] = {}
    for row in csv.DictReader(io.StringIO(text)):
        if row.get("Variant") != "Medium":
            continue
        iso = row.get("ISO3_code")
        if iso not in ISO_CODES:
            continue
        try:
            year = int(row["Time"])
            thousands = float(row["PopFemale"])
        except (KeyError, TypeError, ValueError):
            continue
        if year < MIN_YEAR or thousands <= 0:
            continue
        population.setdefault(iso, {})[str(year)] = thousands * 1000

    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(
        json.dumps(population, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return population


def main() -> int:
    data = fetch(use_cache=False)
    print(f"Cached {CACHE} ({len(data)} countries)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
