#!/usr/bin/env python3
"""Fetch the World Bank PPP conversion factor and official exchange rate.

Writes two dated WDI-wide snapshots used by ``scripts/build_denominators.py``:

- ``data/reference/WB PPP conversion factor by year.csv``  (PA.NUS.PPP)
- ``data/reference/WB official exchange rate by year.csv``  (PA.NUS.FCRF)

Both keep the layout of the other WDI extracts in ``data/reference`` (four
metadata rows, then a header of years from 1960), so ``load_wdi_wide()`` reads
them unchanged.  The raw API responses are cached under
``scripts/data_sources/world_bank/cache`` so a rebuild does not depend on the
network.

Why both indicators: the 2027 Relative series converts current-USD values to
international dollars with ``FCRF / PPP``, not ``PPP`` alone.  Back-solving the
2026 PPP-adjusted columns reproduces that ratio (median error 1.84% across the
71 SIDE countries; the USA is exactly 1.0).

The World Bank API sits behind Cloudflare and rate-limits plain clients, so the
request carries a User-Agent and retries with backoff.

Run:  python scripts/data_sources/world_bank/fetch_ppp.py
"""
from __future__ import annotations

import csv
import gzip
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = ROOT / "data" / "reference"
CACHE = Path(__file__).resolve().parent / "cache"

FIRST_YEAR = 1960
LAST_YEAR = 2025

INDICATORS = {
    "PA.NUS.PPP": REFERENCE / "WB PPP conversion factor by year.csv",
    "PA.NUS.FCRF": REFERENCE / "WB official exchange rate by year.csv",
}

CACHE_FILES = {
    "PA.NUS.PPP": CACHE / "pa_nus_ppp.json.gz",
    "PA.NUS.FCRF": CACHE / "pa_nus_fcrf.json.gz",
}

API = (
    "https://api.worldbank.org/v2/country/all/indicator/{code}"
    "?format=json&per_page=20000&date={first}:{last}&page={page}"
)


def fetch_indicator(code: str) -> dict:
    """Return the API payload for ``code``, using the cache when present."""
    cache = CACHE_FILES[code]
    if cache.exists():
        with gzip.open(cache, "rt", encoding="utf-8") as handle:
            return json.load(handle)

    CACHE.mkdir(parents=True, exist_ok=True)
    page = 1
    pages = 1
    metadata: dict = {}
    rows: list[dict] = []
    while page <= pages:
        url = API.format(code=code, first=FIRST_YEAR, last=LAST_YEAR, page=page)
        for attempt in range(4):
            try:
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "side-denominators/1.0",
                        "Accept": "application/json",
                    },
                )
                with urllib.request.urlopen(request, timeout=120) as response:
                    payload = json.load(response)
                break
            except urllib.error.HTTPError as error:
                if attempt == 3:
                    raise SystemExit(f"{code}: HTTP {error.code} after 4 attempts")
                time.sleep(3 * (attempt + 1))
        metadata = payload[0]
        pages = metadata["pages"]
        rows.extend(payload[1])
        page += 1

    payload = [metadata, rows]
    with gzip.open(cache, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)
    return payload


def write_wide(code: str, payload: dict, out_path: Path) -> None:
    """Write one indicator as a WDI-wide CSV in the reference-file layout."""
    metadata, rows = payload
    last_updated = metadata.get("lastupdated", "")
    yseries: set[str] = set()
    by_code: dict[str, dict] = {}
    indicator_name = ""
    indicator_code = code
    for row in rows:
        indicator_name = row["indicator"]["value"]
        indicator_code = row["indicator"]["id"]
        country_code = row["countryiso3code"]
        if not country_code:
            continue
        yseries.add(row["date"])
        entry = by_code.setdefault(
            country_code, {"name": row["country"]["value"], "values": {}}
        )
        entry["values"][row["date"]] = row["value"]

    years = sorted(yseries)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["Data Source", "World Development Indicators"])
        writer.writerow([])
        writer.writerow(["Last Updated Date", last_updated])
        writer.writerow([])
        writer.writerow(
            ["Country Name", "Country Code", "Indicator Name", "Indicator Code"] + years
        )
        for country_code in sorted(by_code, key=lambda c: by_code[c]["name"]):
            entry = by_code[country_code]
            cells = []
            for year in years:
                value = entry["values"].get(year)
                cells.append("" if value is None else f"{float(value):.15g}")
            writer.writerow(
                [entry["name"], country_code, indicator_name, indicator_code] + cells
            )

    print(f"Wrote {out_path.relative_to(ROOT)}  ({len(by_code)} economies, {len(years)} years)")


def main() -> int:
    for code, out_path in INDICATORS.items():
        payload = fetch_indicator(code)
        write_wide(code, payload, out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
