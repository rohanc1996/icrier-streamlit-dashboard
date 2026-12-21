#!/usr/bin/env python3
"""Fill the 2027 Relative series from the Absolute file and the denominator table.

Writes into ``data/SIDE 2027 - Relative.csv``.  Only the columns listed in
``SPECS`` are touched; ``BLOC``, the twelve ``Unnamed`` columns and the three
columns built elsewhere are left exactly as they are:

- ``Total digitally delivered services ... percent of GDP`` — scripts/build_gdp_2027.py
- ``NCSI Index Score`` — copied from the Absolute file
- ``% of availability zones ...`` — scripts/data_sources/oecd/build_2027_oecd_compute.py

The recipes follow the 2026 Relative file.  Three of them were back-solved from
the published values because the headers do not state a denominator:

- Robotics is ``USD PPP per internet user`` (the 2026 implied factor matches the
  World Bank exchange-rate/PPP ratio to ~1%), not the raw million USD its
  header claims.  The header is renamed here.
- Email leaks is ``per 1000 internet users``.  The header is renamed here.
- The two traffic columns divide an annual EB total by a subscription count;
  the period is stated in the renamed headers.

The seven "PPP$ adjusted" columns multiply by ``PPP_factor_2025`` =
``FCRF / PPP``, the factor the 2026 file used (median reconciliation 1.84%).

2027 also switches AR/VR and Metaverse revenue from a per-smartphone-user to a
per-internet-user base, matching the other technology-revenue columns. Those
two headers are renamed here; the 2026 file keeps its smartphone denominator
(docs/decisions/0011).

Four columns added after the first 2027 build closed the leaves the Relative
file had left empty or missing (docs/decisions/0014): digitally delivered
services imports as % of GDP, AI tech-cycle trade exposure, drones revenue per
capita and the social-media-for-work share.  AI Human Capital was added there
too, then dropped from 2027 as repetition of AI Talent (ADR 0023).  Drones is a
documented proxy marked ``proxy=True``: its 2026 denominator is not
reproducible from the files we hold, so the back-test reports a rank
correlation rather than a level error.  Social media is carried as published
because the 2027 source already states a share, on a different base from 2026.
Start-ups per 1,000 LLCs is built from the World Bank LLC workbook's latest
available year per country (ADR 0027), replacing the earliest-year column that
had sat in the source sheet and reversing ADR 0014's decision to leave it
blank.

RAI conference submissions is expressed per 1,000 AI scholarly publications
using the 2024 OWID/CSET denominator (ADR 0024), replacing the raw total carried
in 2026.

Run:  python scripts/build_relative_2027.py --dry-run
      python scripts/build_relative_2027.py
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core.loader import RELATIVE_TO_CANONICAL, load_app_data  # noqa: E402

ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
RELATIVE = ROOT / "data" / "SIDE 2027 - Relative.csv"
DENOMINATORS = ROOT / "data" / "denominators.csv"
EDITION_YEAR = "2027"

# Headers renamed because they misdescribe the column.
RENAMES = {
    "Robotics revenue (millions of USD)": (
        "Robotics revenue (PPP$ adjusted) per internet user"
    ),
    "Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)": (
        "Total number of email leaks per 1000 internet users "
        "(Quarterly average) (2022 Q3 - 2025 Q3)"
    ),
    "Fixed-broadband Internet traffic per subscriber (GB)": (
        "Fixed-broadband Internet traffic per subscriber (GB per year)"
    ),
    "Mobile broadband internet traffic (GB per subscription)": (
        "Mobile broadband internet traffic (GB per subscription per year)"
    ),
    # 2027 switches AR/VR and Metaverse from a smartphone-user to an internet-user
    # base so every user-normalised technology-revenue column shares one
    # denominator (docs/decisions/0011).
    "AR/ VR revenues (PPP$ adjusted) per smartphone user": (
        "AR/ VR revenues (PPP$ adjusted) per internet user"
    ),
    "Metaverse revenue (PPP$ adjusted) per smartphone user": (
        "Metaverse revenue (PPP$ adjusted) per internet user"
    ),
    # 2027 header-unit corrections (docs/decisions/0012).
    "Number of Start-ups per limited liability company": (
        "Number of Start-ups per 1,000 LLCs"
    ),
    # 2027 proxy denominator (docs/decisions/0014).  The value is no longer per
    # capita of the same numerator, so the header says what it is.
    "Drones revenue (millions of USD)": "Drones revenue per capita (USD)",
    # The 2027 Absolute file states this column as a percent of social-media
    # users aged 16+ (ADR 0012); 2026 held a count of internet users aged 16-64.
    # It is already an intensity, so it is carried as published.
    "% of internet users (16-64 years) using social media for work related activities": (
        "% of social media users aged 16+ using social media for work-related activities"
    ),
    "Number of AI users": "% of population using AI",
    "Total AI Private Investment in Millions": "AI private investment (% of GDP)",
    "Consumer Spend per internet user on Mobile Apps (millions USD)  PPP per internet user": (
        "Consumer spend per internet user on mobile apps (USD PPP)"
    ),
    "% of population using the internet": (
        "Share of population using the internet"
    ),
    "% of population using smartphones users": (
        "Share of population using smartphones"
    ),
    "Newly Funded AI Companies": "Newly Funded AI Companies per 1,000 LLCs",
    # 2027 normalises RAI conference submissions by AI publications (ADR 0024).
    "Responsible AI - Conference Submissions on RAI Topics (Total)": (
        "Responsible AI - Conference Submissions on RAI Topics "
        "(per 1,000 AI publications)"
    ),
}


@dataclass(frozen=True)
class Spec:
    """One target column: ``absolute * scale / denominator [* PPP]``."""

    header: str
    absolute_column: str
    denominator: str = ""
    scale: float = 1.0
    ppp: bool = False
    copy: bool = False
    backtest_scale: float = 1.0
    # Denominator that does not match the 2026 column's own base: the level
    # breaks by construction, so the back-test reports rank agreement instead
    # of a percentage error (docs/decisions/0014).
    proxy: bool = False
    # False when the 2026 column measured something else and no comparison is
    # meaningful (docs/decisions/0014).
    backtest: bool = True


# Denominator keys resolved against data/denominators.csv.
SPECS: tuple[Spec, ...] = (
    # CONNECT · Affordability: % of monthly GNI per capita in PPP dollars.
    Spec(
        "Price of mobile data and voice basket (HC)  (% of GNI PC)",
        "Price of mobile data and voice basket (HC) (PPP)",
        "gni_ppp",
        1200,
    ),
    Spec(
        "Price of mobile data and voice basket (LC)  (% of GNI PC)",
        "Price of mobile data and voice basket (LC) (PPP)",
        "gni_ppp",
        1200,
    ),
    # 2027 publishes the smartphone price in nominal USD (GDIP's raw price),
    # so affordability uses nominal GNI per capita rather than the PPP series.
    # No PPP conversion is applied to either leg (docs/decisions/0026).
    Spec(
        "Price of cheapest smartphone (% of GNI per capita)",
        "Price of cheapest smartphone (PPP$)",
        "gni_usd",
        12,
        backtest=False,
    ),
    Spec(
        "Price of fixed broadband internet (% of GNI)",
        "Price of fixed broadband internet (PPP)",
        "gni_ppp",
        1200,
    ),
    # CONNECT · Quality
    Spec(
        "Median Mobile Download Speeds (Mbps)",
        "Median Mobile Download Speeds (Mbps)",
        copy=True,
    ),
    Spec(
        "Median Fixed Broadband Download Speed (Mbps)",
        "Median Fixed Broadband Download Speed (Mbps)",
        copy=True,
    ),
    # CONNECT · Access
    # The 2026 Relative file stores internet- and smartphone-user shares as a
    # fraction (0-1), not a percentage; the header says "%" but the published
    # convention is the fraction.  Match it.
    Spec(
        "% of population using the internet",
        "Number of Internet Users (absolute numbers)",
        "pop",
        1,
    ),
    Spec(
        "Mobile Cellular Subscriptions per 100 population",
        "Mobile Cellular Subscriptions in millions (absolute numbers)",
        "pop",
        100,
    ),
    Spec(
        "% of Population covered by LTE",
        "Population covered by LTE (Absolute numbers)",
        "pop",
        100,
        backtest_scale=1000,  # the 2026 Absolute column is in thousands
    ),
    Spec(
        "% of population using smartphones users",
        "Number of smartphone users (million)",
        "pop",
        1,
    ),
    # CONNECT · Access, 2027.  The Absolute column is a headcount -- women who
    # would need to start using the internet for the female rate to match the
    # male rate -- so the comparable form is per 1,000 internet users
    # (docs/decisions/0021).
    Spec(
        "Share of women needed per 1,000 internet users to achieve parity",
        "Gender gap - Number of women that need to use the internet "
        "(or stop using the internet, if negative) to achieve parity in internet "
        "penetration rate",
        "iu",
        1000,
    ),
    # HARNESS · Apps and platforms: % of internet users.
    Spec(
        "Percent of internet users using digital food delivery platforms",
        "Number of users of digital food delivery platforms (millions)",
        "iu",
        1e8,
    ),
    Spec(
        "Percent of internet users using digital health applications",
        "Number of users of digital health applications",
        "iu",
        1e8,
    ),
    Spec(
        "Percent of internet users using e-commerce users",
        "Number of e-commerce users",
        "iu",
        1e8,
    ),
    Spec(
        "Consumer Spend per internet user on Mobile Apps (millions USD)  PPP per internet user",
        "Consumer Spend on Mobile Apps (millions USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "Percent of internet users using video on demand users",
        "Number of video on demand users",
        "iu",
        1e8,
    ),
    # HARNESS · Apps and platforms.  The 2027 source is already a percentage --
    # of social-media users aged 16+, not of internet users (ADR 0012) -- so it
    # is carried unchanged.  That base differs from the 2026 column's (a count
    # of 16-64 internet users), so there is nothing to back-test and levels are
    # not comparable across editions (docs/decisions/0014).
    Spec(
        "% of internet users (16-64 years) using social media for work related activities",
        "Number of internet users (16-64 years) using social media for work related activities",
        copy=True,
        backtest=False,
    ),
    # HARNESS · Data Intensity: annual GB per subscription.
    Spec(
        "Fixed-broadband Internet traffic per subscriber (GB)",
        "Fixed-broadband Internet traffic (EB)",
        "fixed_subs",
        1e9,
    ),
    Spec(
        "Mobile broadband internet traffic (GB per subscription)",
        "Mobile broadband internet traffic (EB)",
        "mobile_subs",
        1e9,
    ),
    # HARNESS · Fintech
    Spec(
        "Value of digital payment transactions (PPP$ adjusted) per internet user",
        "Value of digital payment transactions (millions of dollars)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "% of internet users who made or received a digital payment",
        "Users of Digital Payments (in millions)",
        "iu",
        1e8,
    ),
    # HARNESS · Real Economy
    Spec(
        "ICT sector employment (% of Total Labour force)",
        "Employment: ICT sector (thousands)",
        "labour",
        100,
    ),
    Spec(
        "ICT Goods imports (% of GDP)",
        "ICT Goods imports",
        "gdp",
        1e8,
    ),
    Spec(
        "ICT Goods exports (% of GDP)",
        "ICT Goods exports",
        "gdp",
        1e8,
    ),
    # HARNESS · Real Economy.  Same scale as the ICT Goods pair: the source is
    # million USD, so 1e6 (to USD) x 100 (to percent).
    Spec(
        "Digitally delivered services (imports, million USD) as percent of GDP",
        "Digitally delivered services (imports)",
        "gdp",
        1e8,
    ),
    # HARNESS · Apps and platforms: the index is already a 0-1 score.
    Spec(
        "Online Services Index",
        "Online Services Index",
        copy=True,
    ),
    # INNOVATE · Investments and startups
    # Per 1,000 LLCs from the World Bank LLC workbook, latest available year
    # per country (ADR 0027). The 2026 column reproduces with the same latest-
    # year denominator (median error 0.67%), so the back-test stays on.
    Spec(
        "Number of Start-ups per limited liability company",
        "Number of Start-ups",
        "llc",
        1000,
    ),
    Spec(
        "Total funding till date of Startups having their Head Quarters or atleast one office location in India per startup (Millions of USD)",
        "Total funding till date of Startups having their Head Quarters or atleast one office location in India (Millions of USD)",
        "startups",
    ),
    # INNOVATE · Other emerging technology
    Spec(
        "Consumer IoT revenues (USD PPP$ adjusted) per internet user",
        "Consumer and Industrial IoT revenues (millions of USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "AR/ VR revenues (PPP$ adjusted) per smartphone user",
        "AR/ VR revenues (millions of USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "Metaverse revenue (PPP$ adjusted) per smartphone user",
        "Metaverse revenue (millions of USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "DeFi revenue (millions of USD PPP$ adjusted) per internet user",
        "DeFi revenue (millions of USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "Robotics revenue (millions of USD)",
        "Robotics revenue (millions of USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    # Drones revenue is sourced in million USD.  The 2026 Relative column's
    # implied denominator swings between 0.13 and 0.82 x population from one
    # country to the next, so it is not a per-capita view of the same numerator;
    # 2027 derives per capita and, again, order holds (2026 rank rho 0.96).
    Spec(
        "Drones revenue (millions of USD)",
        "Drones revenue (millions of USD)",
        "pop",
        1e6,
        proxy=True,
    ),
    Spec("Crypto Index Score", "Crypto Index Score", copy=True),
    # PROTECT
    Spec(
        "Cybersecurity revenue (PPP exchange rate adjusted ) in million $ , per internet users",
        "Cybersecurity revenue (Mn USD)",
        "iu",
        1e6,
        ppp=True,
    ),
    Spec(
        "Ransomware attacks detected per month as a % of internet users",
        "Ransomware attacks 30 day average",
        "iu",
        100,
    ),
    Spec(
        "Ransomware victims per million internet users",
        "Ransomware victims",
        "iu",
        1e6,
    ),
    Spec(
        "Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)",
        "Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)",
        "iu",
        1000,
    ),
    # CONNECT · AI and the AI score columns
    Spec("Number of AI users", "Number of AI users", "pop", 100),
    Spec("Open Data Score", "Open Data Score", copy=True),
    Spec("AI Infrastructure.1", "AI Infrastructure.1", copy=True),
    Spec(
        "Development: Open Source models score",
        "Development: Open Source models score",
        copy=True,
    ),
    Spec("AI Talent Pillar Score", "AI Talent Pillar Score", copy=True),
    # Already normalised in the Absolute file as a percent-of-GDP share, so the
    # Relative run carries it unchanged, like NCSI and the Online Services
    # Index (docs/decisions/0014).
    Spec(
        "AI tech cycle trade exposure (% of GDP)",
        "AI tech cycle trade exposure (% of GDP)",
        copy=True,
    ),
    Spec(
        "Total AI Private Investment in Millions",
        "Total AI Private Investment in Millions",
        "gdp",
        1e8,
    ),
    Spec("AI commercial", "AI commercial", copy=True),
    Spec("AI Innovation - Research", "AI Innovation - Research", copy=True),
    Spec("Safety and security", "Safety and security", copy=True),
    # 2027 reports RAI conference submissions per 1,000 AI scholarly
    # publications (ADR 0024). The numerator is 2026 data carried forward and
    # the denominator is 2024 OWID/CSET data, so this is an intensity proxy, not
    # a same-year share. The 2026 column was the raw total, so no level
    # back-test is meaningful.
    Spec(
        "Responsible AI - Conference Submissions on RAI Topics (Total)",
        "Responsible AI - Conference Submissions on RAI Topics (Total)",
        "ai_publications",
        1000,
        backtest=False,
    ),
    # SUSTAINABILITY.  Derived from the Absolute file and the denominator table,
    # so the 2027 values are reproducible rather than pasted from the source
    # workbook.  VC is plain USD per person: 1000x smaller than the 2026
    # Relative column, which was effectively thousands of USD per person, so
    # the back-test uses abs_scale=1000 to compare against it (ADR 0013).
    Spec(
        "E-waste generated (kg per capita) - directly from source",
        "E-waste generated (million kg)",
        "pop",
        1e6,
    ),
    Spec(
        "E-waste generated (kg per internet user) - calculated as total divided by internet users",
        "E-waste generated (million kg)",
        "iu",
        1e6,
    ),
    Spec(
        "VC investments in AI and environmental sustainability by country (USD million) per capita",
        "VC investments in AI and environmental sustainability by country (USD million)",
        "pop",
        1e6,
        backtest_scale=1e3,
    ),
    Spec(
        "Renewable energy share of electricity production (%)",
        "Total renewable energy production (GWh)",
        "elec_gen",
        100,
    ),
    Spec(
        "Relative AAL by Climate (% of Exposed value) for the Telecom Sector - Existing Climate",
        "AAL by Climate (Million USD) for the Telecom Sector- Existing Climate",
        "aal_exposed",
        1e8,
    ),
)

# Built by other scripts; never written here, but must already be populated.
BUILT_ELSEWHERE = {
    "Total digitally delivered services (million USD)": 71,
    "NCSI Index Score": 66,
    "Availability zones hosting high AI capability (Tier 1) GPUs": 38,
}

DENOMINATOR_COLUMNS = {
    "pop": ("Population_2025", 1.0),
    "iu": ("Internet_users_avg_findex24_statista26", 1.0),
    # No SPEC uses "smartphone" since 2027 switched AR/VR and Metaverse to "iu"
    # (docs/decisions/0011); kept because the denominator table still publishes
    # the count and the smartphone-share check in build_denominators uses it.
    "smartphone": ("Smartphone_users_avg_findex24_statista26", 1.0),
    "labour": ("Labour_force_2025", 1.0),
    "startups": ("Startups_tracxn", 1.0),
    "llc": ("LLC_count", 1.0),
    "gdp": ("GDP_2025_USD", 1.0),
    "gni_usd": ("GNI_pc_USD", 1.0),
    "fixed_subs": ("Fixed_broadband_subscriptions", 1.0),
    "mobile_subs": ("Mobile_subscriptions", 1.0),
    "elec_gen": ("Total_electricity_generation_GWh", 1.0),
    "aal_exposed": ("AAL_exposed_value_USD", 1.0),
    "ai_publications": ("AI_publications_2024", 1.0),
}


def fmt(value: float | None, sig: int = 6) -> str:
    """Format a ratio with ``sig`` significant digits, avoiding exponents."""
    if value is None or not math.isfinite(value):
        return ""
    if value == 0:
        return "0"
    text = f"{value:.{sig}g}"
    if "e" in text or "E" in text:
        text = f"{value:.12f}".rstrip("0").rstrip(".")
    return text


def resolve_header(header: list[str], spec: Spec) -> int:
    """Return the column index of ``spec``, tolerating the renamed variant."""
    for candidate in (spec.header, RENAMES.get(spec.header, spec.header)):
        if candidate in header:
            return header.index(candidate)
    raise SystemExit(f"column not found in the Relative file: {spec.header!r}")


def build_denominators(den):
    """Return the denominator lookup used by both the build and the back-test."""
    import pandas as pd

    series = {}
    for key, (column, scale) in DENOMINATOR_COLUMNS.items():
        series[key] = den[column].astype(float) * scale
    series["gni_ppp"] = (
        den["GNI_pc_USD"].astype(float) * den["PPP_factor_2025"].astype(float)
    )
    return series


def compute(spec: Spec, country: str, absolute, denominators, ppp, abs_scale: float = 1.0):
    import pandas as pd

    if spec.copy:
        value = absolute.at[country, spec.absolute_column]
        return None if pd.isna(value) else float(value)
    numerator = absolute.at[country, spec.absolute_column]
    if pd.isna(numerator):
        return None
    denominator = denominators[spec.denominator].get(country)
    if denominator is None or pd.isna(denominator) or float(denominator) == 0:
        return None
    value = float(numerator) * abs_scale * spec.scale / float(denominator)
    if spec.ppp:
        factor = ppp.get(country)
        if factor is None or pd.isna(factor):
            return None
        value *= float(factor)
    return value


def backtest() -> list[tuple[str, int, float, float | None]]:
    """Recompute the 2026 series with the same recipes and report the gap.

    Proxy specs are compared on rank correlation because their denominator
    differs from the 2026 column's by construction; a percentage error there
    measures the base change, not a mistake.
    """
    import pandas as pd

    abs26 = load_app_data(ROOT / "data" / "SIDE 2026 - Absolute.csv").numeric_df.set_index("Country")
    rel26 = load_app_data(ROOT / "data" / "SIDE 2026 - Relative.csv").numeric_df.set_index("Country")
    den26 = pd.read_csv(DENOMINATORS).set_index("Country")
    denominators = build_denominators(den26)
    ppp = den26["PPP_factor_2025"].astype(float)

    rows: list[tuple[str, int, float, float | None]] = []
    for spec in SPECS:
        if not spec.backtest:
            continue
        canonical = RELATIVE_TO_CANONICAL.get(spec.header, spec.header)
        if canonical not in rel26.columns:
            continue
        errors: list[float] = []
        pairs: list[tuple[float, float]] = []
        for country in abs26.index:
            if country not in den26.index:
                continue
            value = compute(
                spec,
                country,
                abs26,
                denominators,
                ppp,
                abs_scale=spec.backtest_scale,
            )
            actual = rel26.at[country, canonical]
            if value is None or pd.isna(actual) or actual == 0:
                continue
            errors.append(abs(value - actual) / abs(actual))
            pairs.append((value, float(actual)))
        if not errors:
            continue
        errors.sort()
        rho: float | None = None
        if spec.proxy and len(pairs) > 2:
            computed = pd.Series([p[0] for p in pairs]).rank()
            published = pd.Series([p[1] for p in pairs]).rank()
            rho = float(computed.corr(published))
        rows.append((spec.header, len(errors), errors[len(errors) // 2], rho))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Compute without writing")
    args = parser.parse_args()

    if EDITION_YEAR not in ABSOLUTE.name or EDITION_YEAR not in RELATIVE.name:
        raise SystemExit("this builder is restricted to the 2027 edition")

    import pandas as pd

    absolute = load_app_data(ABSOLUTE).numeric_df.set_index("Country")
    relative = load_app_data(RELATIVE).numeric_df.set_index("Country")
    den = pd.read_csv(DENOMINATORS).set_index("Country").reindex(absolute.index)
    denominators = build_denominators(den)
    ppp = den["PPP_factor_2025"].astype(float)

    assert len(SPECS) == 55, f"expected 55 columns to write, got {len(SPECS)}"
    for spec in SPECS:
        assert spec.absolute_column in absolute.columns, (
            f"Absolute column missing: {spec.absolute_column!r}"
        )
        if not spec.copy:
            assert spec.denominator in denominators, (
                f"unknown denominator key: {spec.denominator!r}"
            )
    for column, expected in BUILT_ELSEWHERE.items():
        assert column in relative.columns, f"{column} is missing from the Relative file"
        actual = int(relative[column].notna().sum())
        assert actual == expected, (
            f"{column} has {actual} values, expected {expected}; "
            "its producer has not run yet"
        )

    print("2026 back-test (same recipes, 2025 denominator table):")
    rows_bt = backtest()
    rows_bt.sort(key=lambda r: (1 - r[3]) if r[3] is not None else r[2], reverse=True)
    for header, count, median, rho in rows_bt:
        if rho is not None:
            print(f"  n={count:>2}  rank rho {rho:5.3f}  {header[:62]} (proxy)")
        else:
            flag = "  <-- check" if median > 0.20 else ""
            print(f"  n={count:>2}  median {median * 100:5.1f}%  {header[:62]}{flag}")

    rows = list(csv.reader(RELATIVE.open(newline="", encoding="utf-8-sig")))
    header = rows[0]
    # 2027 adds indicators the committed Relative file may not carry yet.  Append
    # their headers and widen every row so the cells can be written in place.
    for spec in SPECS:
        candidates = (spec.header, RENAMES.get(spec.header, spec.header))
        if any(candidate in header for candidate in candidates):
            continue
        header.append(spec.header)
        for row in rows[1:]:
            row.extend([""] * (len(header) - len(row)))
    country_index = header.index("Country")
    indexes = {spec.header: resolve_header(header, spec) for spec in SPECS}

    filled = 0
    coverage: dict[str, int] = {spec.header: 0 for spec in SPECS}
    for row in rows[1:]:
        if len(row) < len(header):
            row.extend([""] * (len(header) - len(row)))
        country = row[country_index].strip()
        assert country in absolute.index, f"country not in Absolute: {country!r}"
        for spec in SPECS:
            value = compute(spec, country, absolute, denominators, ppp)
            row[indexes[spec.header]] = fmt(value)
            if value is not None:
                coverage[spec.header] += 1
                filled += 1

    for old, new in RENAMES.items():
        if old in header:
            header[header.index(old)] = new

    print("\nCoverage below 71/71:")
    for spec in SPECS:
        if coverage[spec.header] < 71:
            print(f"  {coverage[spec.header]:>2}/71  {spec.header[:66]}")
    print(f"\nColumns written: {len(SPECS)}  |  cells filled: {filled}")

    if args.dry_run:
        print("Dry run: no files written")
        return 0

    with RELATIVE.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows(rows)
    print(f"Wrote {RELATIVE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
