#!/usr/bin/env python3
"""Fetch male and female internet-use rates for the SIDE 2027 Connect pillar.

Source: World Bank API, World Development Indicators (source 2, last updated
2026-11-11).

Indicators:
    IT.NET.USER.MA.ZS  Individuals using the Internet (% of male population)
    IT.NET.USER.FE.ZS  Individuals using the Internet (% of female population)

Requested by ISO-3 code rather than by country name.  The hand-assembled
``data/2027 individual indicators/gender internet users.xlsx`` labels two rows
with the wrong country -- its "Nigeria" row holds Nicaragua's series and its
"Viet Nam" row holds Venezuela's -- so the API is the source of record here.

Run:  python scripts/data_sources/world_bank/fetch_gender_internet.py
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "itu"))

from fetch_undes import ISO3  # noqa: E402

INDICATORS = {
    "male": "IT.NET.USER.MA.ZS",
    "female": "IT.NET.USER.FE.ZS",
}
YEARS = "2000:2025"
SOURCE = "World Development Indicators (World Bank)"
CACHE = (
    Path(__file__).resolve().parent / "cache" / "gender_internet_wdi.json"
)
BASE = "https://api.worldbank.org/v2"


def _fetch_series(indicator: str) -> dict[str, dict[str, float]]:
    countries = ";".join(ISO3.values())
    url = (
        f"{BASE}/country/{countries}/indicator/{indicator}"
        f"?format=json&per_page=2000&date={YEARS}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    series: dict[str, dict[str, float]] = {}
    for row in payload[1] or []:
        value = row.get("value")
        if value is None:
            continue
        iso = row.get("countryiso3code") or (row.get("country") or {}).get("id")
        if not iso or iso not in ISO3.values():
            continue
        series.setdefault(iso, {})[str(row["date"])] = float(value)
    return series


def fetch(use_cache: bool = True) -> dict:
    if use_cache and CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))

    male = _fetch_series(INDICATORS["male"])
    female = _fetch_series(INDICATORS["female"])

    values: dict[str, dict[str, dict[str, float]]] = {}
    for iso in sorted(set(male) | set(female)):
        by_year: dict[str, dict[str, float]] = {}
        for year in sorted(set(male.get(iso, {})) | set(female.get(iso, {}))):
            entry: dict[str, float] = {}
            if year in male.get(iso, {}):
                entry["male"] = male[iso][year]
            if year in female.get(iso, {}):
                entry["female"] = female[iso][year]
            by_year[year] = entry
        values[iso] = by_year

    result = {
        "source": SOURCE,
        "indicators": INDICATORS,
        "years_requested": YEARS,
        "values": values,
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return result


def main() -> int:
    data = fetch(use_cache=False)
    both = sum(
        1
        for years in data["values"].values()
        if any("male" in v and "female" in v for v in years.values())
    )
    missing = sorted(set(ISO3.values()) - set(data["values"]))
    print(
        f"Cached {CACHE} ({len(data['values'])} of {len(ISO3)} countries; "
        f"{both} with both sexes); missing: {', '.join(missing) or 'none'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
