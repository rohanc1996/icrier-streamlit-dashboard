# 0027 — World Bank LLC denominator for 2027 Relative start-ups

- **Date:** 2026-12-21
- **Status:** accepted

## Context

ADR 0014 left `Number of Start-ups per 1,000 LLCs` empty because the
registered-company denominator was not in the repository. The denominator is
`data/reference/WB number of llcs by country.xlsx` (World Bank `Total Number of
Limited Liability Companies`, 135 economies, 2006–2024, workbook modified
2025-10-14).

Two data issues had to be resolved before the column could be built:

- The `Number of LLCs` column in
  `data/2027 individual indicators/to get unicorns from - relative.csv` carried
  the **earliest** available year per country (45 of 63 values are 2006), not
  the latest. Back-solving the published 2026 Relative column shows it used the
  **latest** available year per country (median error 0.67% across 59
  countries), so the 2027 sheet would have broken comparability with 2026.
- `data/reference/WB listed company counts by year.csv` is WDI
  `CM.MKT.LDOM.NO` (listed domestic companies), not the LLC series; it is the
  source of the separate `Listed_companies` denominator.

## Decision

1. Build `LLC_count` and `LLC_source_year` in `data/denominators.csv` from the
   WB LLC workbook's **latest available year per economy**, mapping its
   spellings (`Korea, Rep.`, `Egypt, Arab Rep.`, `Slovak Republic`, and
   asterisked names such as `China***`) to SIDE countries.
2. Populate `Number of Start-ups per 1,000 LLCs` as
   `Number of Start-ups × 1000 ÷ LLC_count` in
   `scripts/build_relative_2027.py`, with the normal 2026 back-test retained.
3. Correct the `Number of LLCs` column in the 2027 source sheet to the latest
   values, keeping `Not found` for the 8 countries absent from the workbook:
   Argentina, Dominican Republic, Kenya, Kuwait, Qatar, South Africa, United
   States of America, Viet Nam.
4. Do not change the carried-forward `Newly Funded AI Companies per 1,000 LLCs`
   column: it already uses the 2026 latest-year LLC series (ADR 0012).
5. Record the source and per-country years in `data/denominators.csv` and the
   indicator sources/vintages sheet; supersede ADR 0014's decision to leave the
   column blank.

## Consequences

- Coverage is 63/71. Nineteen countries have a latest LLC count older than
  2024: Iraq 2016; Ukraine 2018; Egypt, Israel, Nigeria, Rwanda and UAE 2020;
  Canada, Chile, Ghana, Netherlands, Sri Lanka, Switzerland and Thailand 2022;
  Austria, Belgium, Germany, Philippines and Republic of Korea 2023. The
  remaining 44 use 2024.
- Levels are comparable with 2026 again; the 2026 back-test median error is
  0.7%.
- `scripts/build_denominators.py` asserts the 63/71 coverage, the eight missing
  countries and the 19 pre-2024 years; `scripts/tests/test_2027_units.py`
  checks the formula and coverage.
