#!/usr/bin/env python3
"""Build ``data/denominators.csv`` — the denominator table for the 2027
relative series.

One row per SIDE country (71), in ``data/SIDE 2027 - Absolute.csv`` order.

Columns
-------
``Country``          Canonical SIDE country name.
``GNI_pc_USD``       GNI per capita, Atlas method, current US$ for 2025.
                     **Two exceptions:** Kuwait (41,110) and the UAE
                     (51,550) use their last observation, 2024, because WDI
                     has no 2025 value.  This file carries no year column, so
                     those two rows are not distinguishable on its face; see
                     "Known gaps" below.
``Listed_companies`` Listed domestic companies, total (CM.MKT.LDOM.NO) for
                     2025, from ``data/derived/listed_companies_2025_estimates.csv``.
                     That file reports the 46 WDI observations as-is and fills
                     the 19 stale countries from exchange/WFE/regulator
                     sources; carry-forward is only a fallback where no
                     exchange figure exists (none needed for 2025). See
                     ``docs/decisions/0001-listed-companies-2025.md``.
                     ``Listed_companies_method`` records which of ``reported``
                     / ``carry_forward`` / ``exchange`` / ``missing`` applies,
                     and ``Listed_companies_source_year`` the year the value
                     actually refers to.  Six never-reporting countries stay
                     blank.
``Startups_tracxn``  Total number of startups, Tracxn snapshot supplied for the
                     2027 edition. This is the denominator for the Relative
                     series' "Total funding ... per startup" indicator (and the
                     same count is the numerator of "Start-ups per limited
                     liability company"). It is asserted to equal the
                     ``Number of Start-ups`` column of
                     ``data/SIDE 2027 - Absolute.csv`` so the absolute and
                     relative series cannot drift apart.
``Labour_force_2025`` Total labour force, thousands. Source is WDI
                     ``SL.TLF.TOTL.IN``, which is the ILO **modelled**
                     estimates rebased onto World Bank population — the same
                     series the 2026 Relative ``ICT sector employment (% of
                     Total Labour force)`` column was built from. 70/71 at
                     2025; Ukraine is carried back to its last observation
                     (2021) because WDI has nothing after the invasion.
                     ``Labour_force_source_year`` records the year the value
                     actually refers to.
``GDP_2025_USD``     Nominal GDP 2025, current US$, via ``gdp_reference``.
``Population_2025``  Total population 2025 from UN DESA WPP 2024 (Medium
                     variant), via the ITU population cache.
``Internet_users_avg_findex24_statista26``  Number of internet users, count
                     (not per 100). Built as the average of the Statista 2026
                     count and the Findex 2024 rate applied to UNDESA 2025
                     total population (``docs/decisions/0006``). Copied
                     verbatim from the ``Number of Internet Users (absolute
                     numbers)`` column of ``data/SIDE 2027 - Absolute.csv``.
                     This is the denominator of the Relative series' "% of
                     internet users" and "per internet user" indicators,
                     including AR/VR and Metaverse revenue since 2027
                     (``docs/decisions/0011``).
``Smartphone_users_avg_findex24_statista26``  Number of smartphone users, count
                     (not millions). Built as the average of the Statista 2026
                     count and the Findex 2024 rate applied to the UNDESA 15+
                     population (``docs/decisions/0006``). Copied verbatim from
                     the ``Number of smartphone users (absolute numbers)`` column of
                     ``data/SIDE 2027 - Absolute.csv``, which holds raw counts
                     (India 816.6m, USA 235.5m). It was
                     the denominator of "AR/VR revenue per smartphone user"
                     and "Metaverse revenue per smartphone user" in the 2026
                     Relative file; the 2027 series uses internet users instead
                     (``docs/decisions/0011``), so the column now supports the
                     smartphone-population indicator and its validation.
``Mobile_subscriptions``  Mobile-cellular subscriptions, count (not millions),
                     for ``Mobile_subscriptions_source_year``. Taken from
                     ``data/reference/Mobile-cellular subscriptions.csv`` in the
                     year the 2027 Absolute indicator actually refers to
                     (``Mobile data year`` in the ITU sheet), not a blanket
                     2025. This is the denominator of the Relative series'
                     "Mobile broadband internet traffic (GB per subscription)"
                     and the numerator of "Mobile Cellular Subscriptions per
                     100 population".
``Mobile_subscriptions_source_year``  The ITU data year that value refers to:
                     2025 for 68 countries, 2024 for Chile, Saudi Arabia and
                     Serbia. Not the SIDE edition year.
``Fixed_broadband_subscriptions``  Fixed-broadband subscriptions, count (not
                     per 100), from ``data/reference/Fixed-broadband
                     subscriptions.csv``. This is the denominator of the
                     Relative series' "Fixed-broadband Internet traffic per
                     subscriber (GB)" column.
``Fixed_broadband_subscriptions_source_year``  2025 for 68 countries; Japan
                     carries back to 2023, Norway and the United Kingdom to
                     2024, because ITU has not published 2025 for them.
``PPP_factor_2025``  Multiplier that converts a current-US$ value to 2025
                     international dollars: ``PA.NUS.FCRF / PA.NUS.PPP``
                     (official exchange rate divided by the PPP conversion
                     factor). 1.0 for the United States. This is the factor the
                     2026 Relative file used for its seven "PPP$ adjusted"
                     columns and for Robotics: back-solving those columns gives
                     this ratio with a median error of 1.84% across the 71
                     countries (2025 vintage; 2024 is 4.0% off). It is **not**
                     the PPP conversion factor on its own — using that alone
                     understates the adjustment by a factor of 2-8.
                     ``PPP_factor_source_year`` records the year used; it is
                     2024 where either leg is carried back.

Sources
-------
- ``data/reference/WB GNI per capita by year.csv``      (NY.GNP.PCAP.CD)
- ``data/reference/WB listed company counts by year.csv`` (CM.MKT.LDOM.NO),
  via ``data/derived/listed_companies_2025_estimates.csv``
- ``data/reference/tracxn startups counts.csv``
- ``data/reference/WB labour force by year.csv``           (SL.TLF.TOTL.IN)
- ``data/reference/GDP data for SIDE 2027.xlsx - side subset USD.csv``
- ``scripts/data_sources/itu/cache/undes_population.json``
- ``data/reference/Mobile-cellular subscriptions.csv``      (ITU totals)
- ``data/reference/Fixed-broadband subscriptions.csv``      (ITU totals)
- ``data/reference/WB PPP conversion factor by year.csv``    (PA.NUS.PPP)
- ``data/reference/WB official exchange rate by year.csv``   (PA.NUS.FCRF)
- ``data/2027 individual indicators/itu-transposed.csv`` ``Mobile data year``
- ``data/SIDE 2027 - Absolute.csv`` internet-user, smartphone-user and
  mobile-subscription columns
- ``data/2027 individual indicators/annual-scholarly-publications-on-artificial-intelligence.filtered/annual-scholarly-publications-on-artificial-intelligence.csv``
  (OWID/CSET AI scholarly publications, 2024)
- ``data/reference/WB number of llcs by country.xlsx`` (World Bank "Total
  Number of Limited Liability Companies", latest available year per country;
  see ADR 0027). Unlike the other denominators, this one is deliberately not
  pinned to 2025: the workbook's latest year is 2024 for most countries and
  earlier for 19, so ``LLC_source_year`` records the actual year of each value.

Known gaps (2025 coverage)
--------------------------
GNI per capita: 69/71 at 2025 (Kuwait and UAE at 2024).
Labour force: 70/71 at 2025; Ukraine at 2021 (WDI publishes nothing later).
Listed companies: 60/71 at 2025 once estimates are included — 46 reported
   and 14 from exchange/WFE/regulator sources.
   Never reported: Algeria, Dominican Republic, Ethiopia, Guatemala, Iraq,
   Serbia.
   No comparable 2025 figure found: Belgium, Ecuador, Netherlands, Portugal,
   Ukraine.
Mobile subscriptions: 71/71 at the indicator's own data year (68 at 2025,
   3 at 2024). Norway's indicator year is 2025 but the reference extract has no
   Norwegian 2025 value, so the Absolute-file value is used and the year is kept
   as 2025.
Fixed broadband: 68/71 at 2025, with three carry-backs (Japan 2023, Norway
   2024, United Kingdom 2024). No country is blank.
PPP factor: 71/71. 68 countries use 2025 for both legs; Ethiopia and Viet Nam
   carry the exchange rate back to 2024, the UAE the PPP factor to 2024.
``AAL_exposed_value_USD``  Exposed value of telecom capital at risk from the
   current climate, USD, from ``data/2027 individual indicators/
   aal-transposed.csv`` (extracted from the GIRI AAL workbook). Denominator of
   the Relative "Relative AAL by Climate (% of Exposed value)" indicator.
``Total_electricity_generation_GWh``  Total national electricity generation,
   GWh, built by ``scripts/data_sources/ember/fetch_generation.py`` and read
   from ``data/derived/ember_total_generation.csv``. 2023 vintage, the year
   that reproduces the published renewable shares most closely. Ukraine has no
   Ember 2023 value, so 2022 is used; ``Electricity_generation_source_year``
   records the year. Denominator of the Relative "Renewable energy share of
   electricity production (%)" indicator.
``AI_publications_2024``  All AI scholarly publications, country counts for 2024,
   from OWID/CSET (Center for Security and Emerging Technology, Country
   Activity Tracker), downloaded 2026-12-21. Matched to SIDE countries by ISO-3
   code. Denominator of the Relative "Responsible AI - Conference Submissions
   on RAI Topics (Total)" indicator, expressed per 1,000 AI publications
   (ADR 0024). The numerator is 2026 data carried forward, so the ratio
   deliberately mixes a 2024 denominator with a 2026 numerator.
Run:  python scripts/build_denominators.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "data_sources" / "itu"))

from fetch_undes import ISO3  # noqa: E402
from gdp_reference import gdp_usd  # noqa: E402

REFERENCE = ROOT / "data" / "reference"
ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
OUT = ROOT / "data" / "denominators.csv"

GNI_PATH = REFERENCE / "WB GNI per capita by year.csv"
LISTED_ESTIMATES = ROOT / "data" / "derived" / "listed_companies_2025_estimates.csv"
STARTUPS_PATH = REFERENCE / "tracxn startups counts.csv"
LABOUR_PATH = REFERENCE / "WB labour force by year.csv"
POP_CACHE = ROOT / "scripts" / "data_sources" / "itu" / "cache" / "undes_population.json"
MOBILE_PATH = REFERENCE / "Mobile-cellular subscriptions.csv"
FIXED_PATH = REFERENCE / "Fixed-broadband subscriptions.csv"
PPP_PATH = REFERENCE / "WB PPP conversion factor by year.csv"
EXCHANGE_RATE_PATH = REFERENCE / "WB official exchange rate by year.csv"
ITU_SHEET = ROOT / "data" / "2027 individual indicators" / "itu-transposed.csv"
AAL_EXPOSED_PATH = ROOT / "data" / "2027 individual indicators" / "aal-transposed.csv"
EMBER_GENERATION_PATH = ROOT / "data" / "derived" / "ember_total_generation.csv"
AI_PUBLICATIONS_PATH = (
    ROOT
    / "data"
    / "2027 individual indicators"
    / "annual-scholarly-publications-on-artificial-intelligence.filtered"
    / "annual-scholarly-publications-on-artificial-intelligence.csv"
)
LLC_PATH = REFERENCE / "WB number of llcs by country.xlsx"

# The WB LLC workbook uses WDI spellings and footnoted names for a handful of
# SIDE countries. Trailing asterisks are stripped before this lookup.
LLC_ALIASES = {
    "Egypt": "Egypt, Arab Rep.",
    "Republic of Korea": "Korea, Rep.",
    "Slovakia": "Slovak Republic",
}
LLC_MISSING = {
    "Argentina",
    "Dominican Republic",
    "Kenya",
    "Kuwait",
    "Qatar",
    "South Africa",
    "United States of America",
    "Viet Nam",
}

GNI_YEAR = "2025"
LISTED_YEAR = "2025"
POP_YEAR = "2025"
LABOUR_YEAR = "2025"
GDP_YEAR = "2025"
FIXED_YEAR = "2025"
PPP_YEAR = "2025"
EMBER_YEAR = "2023"

# The subscription extracts use three ITU spellings that differ from the SIDE
# 2027 Absolute file.
REFERENCE_ALIASES = {
    "Czech Republic": "Czechia",
    "Dominican Rep.": "Dominican Republic",
    "Korea (Rep. of)": "Republic of Korea",
    "United States": "United States of America",
}

# The Absolute indicator is a per-100 rate multiplied by UN DESA population
# (see scripts/data_sources/itu/build_itu_csv.py), while the reference extract
# holds ITU's reported totals. ITU's own rate and total disagree for Serbia by
# 1.9%, so the denominator follows the scored Absolute value there. Everywhere
# else the two agree to within one subscription.
MOBILE_ABS_OVERRIDES = {"Serbia"}

MOBILE_ABS_COLUMN = "Mobile Cellular Subscriptions (absolute numbers)"
MOBILE_DATA_YEAR_ROW = "Mobile data year"

# WDI uses its own country spellings for five SIDE countries.
WDI_ALIASES = {
    "Egypt": "Egypt, Arab Rep.",
    "Republic of Korea": "Korea, Rep.",
    "Slovakia": "Slovak Republic",
    "Türkiye": "Turkiye",
    "United States of America": "United States",
}

# The wide WDI extracts start with four metadata rows before the header.
WDI_METADATA_ROWS = 4

FIELDS = [
    "Country",
    "GNI_pc_USD",
    "Listed_companies",
    "Listed_companies_method",
    "Listed_companies_source_year",
    "Startups_tracxn",
    "Labour_force_2025",
    "Labour_force_source_year",
    "GDP_2025_USD",
    "Population_2025",
    "Internet_users_avg_findex24_statista26",
    "Smartphone_users_avg_findex24_statista26",
    "Mobile_subscriptions",
    "Mobile_subscriptions_source_year",
    "Fixed_broadband_subscriptions",
    "Fixed_broadband_subscriptions_source_year",
    "PPP_factor_2025",
    "PPP_factor_source_year",
    "AAL_exposed_value_USD",
    "Total_electricity_generation_GWh",
    "Electricity_generation_source_year",
    "AI_publications_2024",
    "LLC_count",
    "LLC_source_year",
]

INTERNET_USERS_COLUMN = "Number of Internet Users (absolute numbers)"
SMARTPHONE_USERS_COLUMN = "Number of smartphone users (absolute numbers)"


def load_reference_wide(path: Path) -> dict[str, dict[str, str]]:
    """Return ``{SIDE country: {year: raw cell}}`` for a wide ITU extract.

    Cells are kept as strings and blanks (``""`` / ``-``) are dropped, so a
    missing year can never be read as zero. Country names are mapped from the
    extract's ITU spellings to the SIDE spellings used in the Absolute file.
    """
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    header = [cell.strip() for cell in rows[0]]
    years = [cell for cell in header[1:] if cell]
    series: dict[str, dict[str, str]] = {}
    for row in rows[1:]:
        if not row or not row[0].strip():
            continue
        country = REFERENCE_ALIASES.get(row[0].strip(), row[0].strip())
        series[country] = {
            year: cell.strip().replace(",", "")
            for year, cell in zip(years, row[1:])
            if cell.strip() not in ("", "-")
        }
    return series


def load_mobile_data_years() -> dict[str, str]:
    """Return ``{country: ITU data year}`` for the Absolute mobile indicator.

    The Absolute column is ITU's per-100 rate times UN DESA population for the
    year the rate refers to, so the rate's year is the denominator's year.
    """
    with ITU_SHEET.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = [cell.strip() for cell in next(reader)]
        countries = [cell.strip() for cell in header[1:]]
        for row in reader:
            if row and row[0].strip() == MOBILE_DATA_YEAR_ROW:
                return {
                    country: cell.strip()
                    for country, cell in zip(countries, row[1:])
                    if cell.strip()
                }
    raise SystemExit(f"{MOBILE_DATA_YEAR_ROW} not found in {ITU_SHEET}")


def load_absolute_mobile() -> dict[str, str]:
    """Return the scored mobile-subscription counts from the 2027 Absolute file."""
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return {
            row["Country"].strip(): row[MOBILE_ABS_COLUMN].strip().replace(",", "")
            for row in reader
            if row["Country"].strip()
        }


def load_listed_estimates() -> dict[str, dict[str, str]]:
    """Return the 2025 listed-company table keyed by SIDE country name."""
    with LISTED_ESTIMATES.open(newline="", encoding="utf-8-sig") as handle:
        return {row["Country"].strip(): row for row in csv.DictReader(handle)}


def load_tracxn() -> dict[str, str]:
    """Return the Tracxn startup counts keyed by SIDE country name.

    The source repeats its ``Country`` header, so it is read positionally:
    column 0 holds the canonical SIDE name, column 2 the count.
    """
    with STARTUPS_PATH.open(newline="", encoding="utf-8-sig") as handle:
        rows = csv.reader(handle)
        next(rows)
        return {
            row[0].strip(): row[2].strip()
            for row in rows
            if row and row[0].strip()
        }


def side_countries() -> list[str]:
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return [row["Country"].strip() for row in reader if row["Country"].strip()]


def absolute_startups() -> dict[str, str]:
    """Return ``Number of Start-ups`` from the 2027 Absolute file, by country."""
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return {
            row["Country"].strip(): row["Number of Start-ups"].strip()
            for row in reader
            if row["Country"].strip()
        }


def absolute_user_counts() -> dict[str, tuple[str, str]]:
    """Return (internet users, smartphone users) from the 2027 Absolute file.

    Both values are raw country counts. The smartphone column is labelled
    "(absolute numbers)" in the 2027 file; it is copied verbatim so the
    denominator equals the 2027 Absolute numerator of the same indicator.
    """
    with ABSOLUTE.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        return {
            row["Country"].strip(): (
                row[INTERNET_USERS_COLUMN].strip(),
                row[SMARTPHONE_USERS_COLUMN].strip(),
            )
            for row in reader
            if row["Country"].strip()
        }


def load_aal_exposed() -> dict[str, str]:
    """Return the AAL exposed value (USD) per country from the GIRI extract."""
    with AAL_EXPOSED_PATH.open(newline="", encoding="utf-8-sig") as handle:
        return {
            row["Country"].strip(): row["Exposed value (USD)"].strip().replace(",", "")
            for row in csv.DictReader(handle)
            if row["Country"].strip()
        }


def load_ember_generation() -> dict[str, tuple[str, str]]:
    """Return ``{country: (generation GWh, source year)}`` from the Ember build."""
    with EMBER_GENERATION_PATH.open(newline="", encoding="utf-8-sig") as handle:
        return {
            row["Country"].strip(): (
                row["Total_electricity_generation_GWh"].strip().replace(",", ""),
                row["Source_year"].strip(),
            )
            for row in csv.DictReader(handle)
            if row["Country"].strip()
        }


def load_ai_publications(countries: list[str]) -> dict[str, str]:
    """Return ``{SIDE country: 2024 AI scholarly publications}`` by ISO-3 code."""
    with AI_PUBLICATIONS_PATH.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    by_code = {
        row["Code"].strip(): row["AI scholarly publications - Field: All"].strip()
        for row in rows
        if row["Code"].strip()
    }
    result: dict[str, str] = {}
    for country in countries:
        code = ISO3.get(country)
        value = by_code.get(code, "")
        assert code and value, f"no 2024 AI publications value for {country} ({code})"
        assert value.isdigit() and int(value) > 0, (
            f"bad 2024 AI publications value for {country}: {value!r}"
        )
        result[country] = value
    return result


def load_llc_counts(countries: list[str]) -> dict[str, tuple[float, str]]:
    """Return ``{SIDE country: (LLC count, source year)}`` from the WB workbook.

    The workbook is long by economy-year. We take the **latest available year**
    per economy — the same vintage convention that reproduces the published
    2026 Relative ``Number of Start-ups per limited liability company`` series
    (median error 0.67%, ADR 0027) — not the earliest row, which is what the
    2027 source sheet's ``Number of LLCs`` column mistakenly carried.
    """
    import openpyxl

    workbook = openpyxl.load_workbook(LLC_PATH, data_only=True, read_only=True)
    rows = list(workbook.active.iter_rows(values_only=True))
    header = [str(cell).strip() if cell is not None else "" for cell in rows[0]]
    economy_at = header.index("Economy")
    year_at = header.index("Year")
    value_at = header.index("Total Number of\nLimited Liability Companies")

    latest: dict[str, tuple[int, float]] = {}
    for row in rows[1:]:
        if not row or row[economy_at] in (None, ""):
            continue
        if row[year_at] in (None, "") or row[value_at] in (None, ""):
            continue
        economy = str(row[economy_at]).strip().rstrip("*").strip()
        year = int(row[year_at])
        value = float(row[value_at])
        if economy not in latest or year > latest[economy][0]:
            latest[economy] = (year, value)

    result: dict[str, tuple[float, str]] = {}
    for country in countries:
        economy = LLC_ALIASES.get(country, country)
        if economy not in latest:
            assert country in LLC_MISSING, (
                f"no LLC count for {country} (WB name {economy!r})"
            )
            continue
        year, value = latest[economy]
        result[country] = (value, str(year))
    assert len(result) == 63, f"expected 63 LLC counts, got {len(result)}"
    return result


def load_wdi_wide(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    """Return (years, rows keyed by WDI country name) for a WDI wide extract."""
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = list(csv.reader(handle))
    header = reader[WDI_METADATA_ROWS]
    years = [cell.strip() for cell in header[4:] if cell.strip()]
    rows: dict[str, list[str]] = {}
    for row in reader[WDI_METADATA_ROWS + 1 :]:
        if not row or not row[0].strip():
            continue
        rows[row[0].strip()] = row[4:]
    return years, rows


def value_for(
    name: str,
    preferred_year: str,
    years: list[str],
    rows: dict[str, list[str]],
) -> tuple[str, float | None]:
    """Return (year_of_value, value) — preferred year, else the latest available.

    An empty value with no observation at all returns ("", None).
    """
    row = rows[WDI_ALIASES.get(name, name)]
    index = years.index(preferred_year)
    preferred = row[index].strip() if index < len(row) else ""
    if preferred:
        return preferred_year, float(preferred)
    latest: tuple[str, float] | None = None
    for year, cell in zip(years, row):
        text = cell.strip()
        if text:
            latest = (year, float(text))
    return latest if latest is not None else ("", None)


def as_int(value: float | None) -> str:
    if value is None:
        return ""
    rounded = round(value)
    if abs(value - rounded) < 1e-6:
        return str(int(rounded))
    return repr(value)


def as_thousands(value: float | None) -> str:
    """Convert a person count to thousands, keeping one decimal."""
    if value is None:
        return ""
    return as_int(round(value / 1000.0, 1))


def resolve_mobile(
    country: str,
    data_years: dict[str, str],
    reference: dict[str, dict[str, str]],
    absolute: dict[str, str],
) -> tuple[float, str]:
    """Return (subscription count, source year) for the mobile denominator.

    The value is the reference extract's figure for the year the Absolute
    indicator refers to. Serbia is the exception: ITU's reported total and the
    per-100 rate behind the scored indicator disagree by 1.9%, and the
    denominator must equal the numerator, so the Absolute value wins.
    Countries whose data year the extract does not cover fall back to the
    Absolute value as well, keeping the year the indicator actually uses.
    """
    year = data_years.get(country)
    if not year:
        raise SystemExit(
            f"no {MOBILE_DATA_YEAR_ROW} for {country} in {ITU_SHEET}; "
            "the mobile denominator cannot be aligned to the scored indicator"
        )
    value = reference.get(country, {}).get(year)
    if country in MOBILE_ABS_OVERRIDES or value is None:
        return float(absolute[country]), year
    return float(value), year


def resolve_fixed(
    country: str, reference: dict[str, dict[str, str]]
) -> tuple[float | None, str]:
    """Return (subscription count, source year) for the fixed-broadband series.

    ``FIXED_YEAR`` where ITU has published it, otherwise the latest earlier
    observation. The source year is recorded either way, so a carry-back is
    visible in the CSV rather than silent.
    """
    series = reference.get(country, {})
    years = sorted(year for year in series if year <= FIXED_YEAR)
    if not years:
        return None, ""
    year = years[-1]
    return float(series[year]), year


def main() -> int:
    countries = side_countries()
    gni_years, gni_rows = load_wdi_wide(GNI_PATH)
    labour_years, labour_rows = load_wdi_wide(LABOUR_PATH)
    ppp_years, ppp_rows = load_wdi_wide(PPP_PATH)
    fx_years, fx_rows = load_wdi_wide(EXCHANGE_RATE_PATH)
    listed = load_listed_estimates()
    startups = load_tracxn()
    absolute_startups_by_country = absolute_startups()
    user_counts = absolute_user_counts()
    population = json.loads(POP_CACHE.read_text(encoding="utf-8"))
    mobile_reference = load_reference_wide(MOBILE_PATH)
    fixed_reference = load_reference_wide(FIXED_PATH)
    mobile_data_years = load_mobile_data_years()
    absolute_mobile = load_absolute_mobile()
    aal_exposed = load_aal_exposed()
    ember_generation = load_ember_generation()
    ai_publications = load_ai_publications(countries)
    llc_counts = load_llc_counts(countries)

    records: list[dict[str, str]] = []
    gni_carried_back: list[tuple[str, str, float]] = []
    labour_carried_back: list[tuple[str, str, float]] = []
    listed_blank: list[str] = []
    mobile_years: list[tuple[str, str]] = []
    fixed_carried_back: list[tuple[str, str]] = []
    ppp_carried_back: list[tuple[str, str]] = []
    generation_carried_back: list[tuple[str, str]] = []

    for country in countries:
        gni_year, gni_value = value_for(country, GNI_YEAR, gni_years, gni_rows)
        if gni_year != GNI_YEAR:
            gni_carried_back.append((country, gni_year, gni_value or 0.0))

        labour_year, labour_value = value_for(
            country, LABOUR_YEAR, labour_years, labour_rows
        )
        if labour_year != LABOUR_YEAR:
            labour_carried_back.append((country, labour_year, labour_value or 0.0))

        entry = listed[country]
        listed_value = entry["Listed_companies_2025"].strip()
        if not listed_value:
            listed_blank.append(country)

        gdp = gdp_usd(country, GDP_YEAR)
        pop = population.get(ISO3[country], {}).get(POP_YEAR)
        internet_users, smartphone_users = user_counts[country]
        mobile_value, mobile_year = resolve_mobile(
            country, mobile_data_years, mobile_reference, absolute_mobile
        )
        mobile_years.append((country, mobile_year))
        fixed_value, fixed_year = resolve_fixed(country, fixed_reference)
        if fixed_year != FIXED_YEAR:
            fixed_carried_back.append((country, fixed_year))

        ppp_year, ppp_value = value_for(country, PPP_YEAR, ppp_years, ppp_rows)
        fx_year, fx_value = value_for(
            country, PPP_YEAR, fx_years, fx_rows
        )
        if ppp_value is None or fx_value is None:
            ppp_factor: float | None = None
            ppp_source_year = ""
        else:
            ppp_factor = fx_value / ppp_value
            ppp_source_year = min(ppp_year, fx_year)
        if ppp_source_year and ppp_source_year != PPP_YEAR:
            ppp_carried_back.append((country, ppp_source_year))

        generation, generation_year = ember_generation[country]
        exposed = aal_exposed[country]
        if generation_year != EMBER_YEAR:
            generation_carried_back.append((country, generation_year))

        records.append(
            {
                "Country": country,
                "GNI_pc_USD": as_int(gni_value),
                "Listed_companies": listed_value,
                "Listed_companies_method": entry["Method"].strip(),
                "Listed_companies_source_year": entry["Source_year"].strip(),
                "Startups_tracxn": startups[country],
                "Labour_force_2025": as_thousands(labour_value),
                "Labour_force_source_year": labour_year,
                "GDP_2025_USD": as_int(gdp),
                "Population_2025": as_int(pop),
                "Internet_users_avg_findex24_statista26": internet_users,
                "Smartphone_users_avg_findex24_statista26": smartphone_users,
                "Mobile_subscriptions": as_int(mobile_value),
                "Mobile_subscriptions_source_year": mobile_year,
                "Fixed_broadband_subscriptions": as_int(fixed_value),
                "Fixed_broadband_subscriptions_source_year": fixed_year,
                "PPP_factor_2025": (
                    f"{ppp_factor:.10g}" if ppp_factor is not None else ""
                ),
                "PPP_factor_source_year": ppp_source_year,
                "AAL_exposed_value_USD": exposed,
                "Total_electricity_generation_GWh": generation,
                "Electricity_generation_source_year": generation_year,
                "AI_publications_2024": ai_publications[country],
                "LLC_count": (
                    as_int(llc_counts[country][0]) if country in llc_counts else ""
                ),
                "LLC_source_year": (
                    llc_counts[country][1] if country in llc_counts else ""
                ),
            }
        )

    _validate(
        records,
        countries,
        listed_blank,
        listed,
        absolute_startups_by_country,
        user_counts,
        absolute_mobile,
    )
    for row in records:
        exposed_value = row["AAL_exposed_value_USD"]
        assert exposed_value, f"missing AAL exposed value for {row['Country']}"
        assert float(exposed_value) > 0, f"non-positive AAL exposed value for {row['Country']}"
        generation_value = row["Total_electricity_generation_GWh"]
        assert generation_value, f"missing electricity generation for {row['Country']}"
        assert float(generation_value) > 0, f"non-positive generation for {row['Country']}"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)

    print(f"Wrote {OUT.relative_to(ROOT)}  ({len(records)} rows)")
    print(f"  GNI per capita {GNI_YEAR}: {len(records) - len(gni_carried_back)}/71")
    for country, year, value in gni_carried_back:
        print(f"    carried back: {country} -> {year} {as_int(value)}")
    print(f"  Labour force {LABOUR_YEAR}: {71 - len(labour_carried_back)}/71")
    for country, year, value in labour_carried_back:
        print(f"    carried back: {country} -> {year} {as_thousands(value)}")
    print(f"  Startups (Tracxn): {len(records)}/71 (matches 2027 Absolute)")
    print(f"  Internet users {INTERNET_USERS_COLUMN}: {len(records)}/71")
    print(f"  Smartphone users {SMARTPHONE_USERS_COLUMN}: {len(records)}/71")
    print(f"  Listed companies {LISTED_YEAR}: {71 - len(listed_blank)}/71")
    for method in ("reported", "carry_forward", "exchange", "missing"):
        count = sum(1 for r in records if r["Listed_companies_method"] == method)
        print(f"    {method}: {count}")
    print(f"    blank for {len(listed_blank)} countries: {', '.join(listed_blank)}")
    mobile_at_2025 = sum(1 for _country, year in mobile_years if year == "2025")
    print(f"  Mobile subscriptions: 71/71 at the indicator's data year ({mobile_at_2025} at 2025)")
    for country, year in mobile_years:
        if year != "2025":
            print(f"    data year {year}: {country}")
    print(f"  Fixed broadband {FIXED_YEAR}: {71 - len(fixed_carried_back)}/71")
    for country, year in fixed_carried_back:
        print(f"    carried back: {country} -> {year}")
    print(f"  PPP factor {PPP_YEAR}: 71/71")
    for country, year in ppp_carried_back:
        print(f"    one leg from {year}: {country}")
    print(f"  AAL exposed value (USD): {len(records)}/71")
    print(f"  Total electricity generation {EMBER_YEAR}: {71 - len(generation_carried_back)}/71")
    for country, year in generation_carried_back:
        print(f"    carried back: {country} -> {year}")
    print(f"  AI publications 2024 (OWID/CSET): {len(records)}/71")
    print(f"  LLC counts (latest WB year): {len(llc_counts)}/71")
    for row in records:
        if row["LLC_source_year"] and row["LLC_source_year"] != "2024":
            print(
                f"    FLAG older than 2024: {row['Country']} "
                f"({row['LLC_source_year']}) = {row['LLC_count']}"
            )
    return 0


def _validate(
    records: list[dict[str, str]],
    countries: list[str],
    listed_blank: list[str],
    listed: dict[str, dict[str, str]],
    absolute_startups_by_country: dict[str, str],
    user_counts: dict[str, tuple[str, str]],
    absolute_mobile: dict[str, str],
) -> None:
    assert len(records) == 71, f"expected 71 rows, got {len(records)}"
    assert [r["Country"] for r in records] == countries, "country order drifted"
    for row in records:
        assert row["Country"], "empty country name"
        assert row["GNI_pc_USD"], f"missing GNI per capita for {row['Country']}"
        assert row["GDP_2025_USD"], f"missing GDP for {row['Country']}"
        assert row["Population_2025"], f"missing population for {row['Country']}"
        labour = row["Labour_force_2025"]
        assert labour, f"missing labour force for {row['Country']}"
        labour_value = float(labour)
        assert labour_value > 0, f"non-positive labour force for {row['Country']}"
        ratio = labour_value * 1000.0 / float(row["Population_2025"])
        assert 0.20 <= ratio <= 0.80, (
            f"labour force for {row['Country']} is {ratio:.1%} of population"
        )
        value = row["Startups_tracxn"]
        assert value.isdigit() and int(value) > 0, (
            f"bad Tracxn startup count for {row['Country']}: {value!r}"
        )
        assert value == absolute_startups_by_country.get(row["Country"]), (
            f"Tracxn count for {row['Country']} disagrees with "
            f"the 2027 Absolute Number of Start-ups "
            f"({value} vs {absolute_startups_by_country.get(row['Country'])})"
        )

        internet = row["Internet_users_avg_findex24_statista26"]
        smartphone = row["Smartphone_users_avg_findex24_statista26"]
        assert internet.isdigit() and int(internet) > 0, (
            f"bad internet-user count for {row['Country']}: {internet!r}"
        )
        assert smartphone.isdigit() and int(smartphone) > 0, (
            f"bad smartphone-user count for {row['Country']}: {smartphone!r}"
        )
        assert (internet, smartphone) == user_counts[row["Country"]], (
            f"user counts for {row['Country']} drifted from the 2027 Absolute file"
        )
        internet_share = int(internet) / float(row["Population_2025"])
        assert 0.10 <= internet_share <= 1.02, (
            f"internet users for {row['Country']} is {internet_share:.1%} of population"
        )
        if internet_share > 1.0:
            # Deliberate flag, not an error: the Statista leg can exceed UNDESA
            # population. See docs/decisions/0006-user-count-method-2027.md.
            print(
                f"  FLAG {row['Country']}: internet users are "
                f"{internet_share:.1%} of Population_2025"
            )
        smartphone_share = int(smartphone) / int(internet)
        assert 0.25 <= smartphone_share <= 1.10, (
            f"smartphone users for {row['Country']} is "
            f"{smartphone_share:.1%} of internet users"
        )

        mobile = row["Mobile_subscriptions"]
        assert mobile.isdigit() and int(mobile) > 0, (
            f"bad mobile-subscription count for {row['Country']}: {mobile!r}"
        )
        mobile_share = int(mobile) / float(row["Population_2025"])
        assert 0.15 <= mobile_share <= 2.50, (
            f"mobile subscriptions for {row['Country']} is "
            f"{mobile_share:.2f} per head"
        )
        # The denominator must equal the scored numerator. The reference
        # extract can differ by one subscription through rounding, and Serbia
        # uses the Absolute value outright (see MOBILE_ABS_OVERRIDES).
        absolute = int(absolute_mobile[row["Country"]])
        drift = int(mobile) - absolute
        assert abs(drift) <= 1, (
            f"mobile subscriptions for {row['Country']} drifted from the 2027 "
            f"Absolute indicator ({mobile} vs {absolute})"
        )
        if row["Country"] in MOBILE_ABS_OVERRIDES:
            assert drift == 0, f"{row['Country']} should use the Absolute value"
        assert row["Mobile_subscriptions_source_year"] in {"2024", "2025"}, (
            f"unexpected mobile data year for {row['Country']}: "
            f"{row['Mobile_subscriptions_source_year']!r}"
        )

        fixed = row["Fixed_broadband_subscriptions"]
        assert fixed.isdigit() and int(fixed) > 0, (
            f"bad fixed-broadband count for {row['Country']}: {fixed!r}"
        )
        fixed_share = int(fixed) / float(row["Population_2025"])
        assert 0.0005 <= fixed_share <= 0.75, (
            f"fixed broadband for {row['Country']} is {fixed_share:.4f} per head"
        )
        assert int(fixed) <= int(mobile), (
            f"fixed broadband exceeds mobile subscriptions for {row['Country']}"
        )
        assert row["Fixed_broadband_subscriptions_source_year"] in {
            "2023",
            "2024",
            "2025",
        }, (
            f"unexpected fixed-broadband source year for {row['Country']}: "
            f"{row['Fixed_broadband_subscriptions_source_year']!r}"
        )

    carried = [
        (row["Country"], row["Labour_force_source_year"])
        for row in records
        if row["Labour_force_source_year"] != LABOUR_YEAR
    ]
    assert carried == [("Ukraine", "2021")], (
        f"unexpected labour-force carry-backs: {carried}"
    )
    mobile_carried = [
        (row["Country"], row["Mobile_subscriptions_source_year"])
        for row in records
        if row["Mobile_subscriptions_source_year"] != "2025"
    ]
    assert mobile_carried == [
        ("Chile", "2024"),
        ("Saudi Arabia", "2024"),
        ("Serbia", "2024"),
    ], f"unexpected mobile data years: {mobile_carried}"
    fixed_carried = [
        (row["Country"], row["Fixed_broadband_subscriptions_source_year"])
        for row in records
        if row["Fixed_broadband_subscriptions_source_year"] != FIXED_YEAR
    ]
    assert fixed_carried == [
        ("Japan", "2023"),
        ("Norway", "2024"),
        ("United Kingdom", "2024"),
    ], f"unexpected fixed-broadband carry-backs: {fixed_carried}"

    for row in records:
        factor = row["PPP_factor_2025"]
        assert factor, f"missing PPP factor for {row['Country']}"
        factor_value = float(factor)
        assert factor_value > 0, f"non-positive PPP factor for {row['Country']}"
        assert 0.5 <= factor_value <= 15.0, (
            f"PPP factor for {row['Country']} is {factor_value:.3f}"
        )
    ppp_carried = [
        (row["Country"], row["PPP_factor_source_year"])
        for row in records
        if row["PPP_factor_source_year"] != PPP_YEAR
    ]
    assert sorted(ppp_carried) == sorted(
        [
            ("Ethiopia", "2024"),
            ("United Arab Emirates", "2024"),
            ("Viet Nam", "2024"),
        ]
    ), f"unexpected PPP carry-backs: {ppp_carried}"
    methods = {row["Listed_companies_method"] for row in records}
    assert methods <= {"reported", "carry_forward", "exchange", "missing"}, methods
    reported = sum(1 for r in records if r["Listed_companies_method"] == "reported")
    assert reported == 46, f"expected 46 reported listed-company values, got {reported}"
    missing = [r for r in records if r["Listed_companies_method"] == "missing"]
    never = [country for country in countries if not listed[country]["WDI_last_year"].strip()]
    assert len(never) == 6, f"expected 6 never-reporting countries, got {len(never)}"
    assert len(listed_blank) == len(missing), "blank count disagrees with method"
    for row in records:
        if row["Listed_companies_method"] == "missing":
            assert not row["Listed_companies"], f"{row['Country']} missing but has a value"
        else:
            assert row["Listed_companies"], f"no listed-company value for {row['Country']}"

    llc_missing = [row["Country"] for row in records if not row["LLC_count"]]
    assert set(llc_missing) == LLC_MISSING, (
        f"unexpected LLC gaps: {sorted(set(llc_missing) ^ LLC_MISSING)}"
    )
    assert len([row for row in records if row["LLC_count"]]) == 63
    for row in records:
        if not row["LLC_count"]:
            assert not row["LLC_source_year"]
            continue
        llc = float(row["LLC_count"])
        year = int(row["LLC_source_year"])
        assert llc > 0, f"non-positive LLC count for {row['Country']}"
        assert 2006 <= year <= 2024, (
            f"unexpected LLC source year for {row['Country']}: {year}"
        )
    older = sorted(
        (row["LLC_source_year"], row["Country"])
        for row in records
        if row["LLC_count"] and row["LLC_source_year"] != "2024"
    )
    assert len(older) == 19, f"expected 19 pre-2024 LLC counts, got {len(older)}"


if __name__ == "__main__":
    raise SystemExit(main())
