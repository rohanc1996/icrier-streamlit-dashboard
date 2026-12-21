# 0014 — Closing the 2027 Relative-series gaps

- **Date:** 2026-12-07
- **Status:** accepted

## Context

The first 2027 Relative build (ADR 0008, 0011) filled 50 columns and left six
CHIPS leaves with no numbers in the Relative edition. Three had no column at
all (`AI Human Capital`, `AI tech cycle trade exposure`, `Digitally delivered
services (imports)`); three had template columns that were never filled
(`Drones revenue`, `Number of Start-ups per 1,000 LLCs`, social media for
work).

The Absolute edition scored 0.891 mean coverage on 65 leaves (59 median per
country). Relative sat at 0.818 and 53, so the two runs were not measuring the
same indicator set even where the data existed.

The 2026 Relative file shows how three of them were built, but the recipes are
not all reproducible:

- **Drones.** The 2026 column is per capita of *some* numerator: dividing the
  2026 Absolute series by population leaves a per-country ratio that ranges
  0.13–0.82 x population, so the two files do not carry the same numerator.
  Ranking is still preserved (rank rho 0.957 between the derived and published
  series).
- **Start-ups per 1,000 LLCs.** Implied company counts are USA 21.5M, UK 5.5M,
  Austria 122k — plausible registries, but no such series exists in the repo.
  Against Tracxn start-ups the rank correlation is 0.33; against population
  0.58. The column is therefore not reproducible.
- **Social media for work.** ADR 0012 restated the 2027 source from a count of
  internet users aged 16-64 (the 2026 definition) to a percentage of
  social-media users aged 16+. The 2027 number is already an intensity on a
  different base.

## Decision

1. **Digitally delivered services (imports)** is derived like its ICT Goods
   neighbours: `million USD x 1e8 / GDP_2025_USD`. USA 538,243.8 -> 1.749% of
   GDP; the sibling exports column reproduces the published 2.67% exactly, so
   the denominator and scale are pinned. Import intensity is reported, not net
   exports (ADR 0009 dropped those as double counting).
2. **AI Human Capital** (0–100 index) and **AI tech-cycle trade exposure**
   (already % of GDP) are copied from the Absolute file, like NCSI and the
   Online Services Index. The Relative run therefore carries two
   already-normalised AI leaves; it is a within-column question, not a size
   question.
3. **Drones revenue** is derived per capita (`million USD x 1e6 / population`)
   and the header is renamed `Drones revenue per capita (USD)`. This is a
   proxy: the 2026 numerator is not the same one, so levels break. Order holds
   (rho 0.957), and a country-level bridge is published in
   `deliverables/2027-relative-gaps/`.
4. **Social media for work** is carried unchanged from the Absolute file, under
   the header `% of social media users aged 16+ using social media for
   work-related activities`. There is no back-test: the 2026 base differs, so
   levels and ranks are not comparable across editions.
5. **Number of Start-ups per 1,000 LLCs stays empty in 2027.** The registered-
   company denominator is not in the repo. The column remains, blank, so the
   missing leaf is visible rather than silently dropped; finding a company
   count is a separate decision. *(Superseded by ADR 0027: the WB LLC workbook
   is now in the repo and the column is built from its latest year per
   country.)*
6. The two renamed headers are mapped back to their canonical names in
   `core/loader.py::RELATIVE_TO_CANONICAL`, so the framework keys are
   unchanged. `scripts/build_relative_2027.py` marks the drones spec
   `proxy=True` (back-test reports rank rho) and the social spec
   `backtest=False`.

## Consequences

- Coverage moves from 0.818 to 0.863 mean, and from 53 to 58 median leaves per
  country. The five remaining gaps are the two empty SUSTAIN leaves, the empty
  start-ups column, and the sparse Responsible AI and AI-vibrancy series.
- **32 of 71 overall ranks move**, by at most 3 places (Qatar −3, UAE −3,
  Germany −2, France +2, New Zealand +2). The largest score shift is 0.92
  points on the 0–100 scale. HARNESS moves most (mean 0.9 points), because
  imports, drones, social media and the AI leaves sit there or feed INNOVATE.
- Drones and social-media levels are **not comparable with 2026**; the bridge
  table shows both the published and the re-derived 2026 figures so a reader
  can see the break rather than infer a trend.
- Ireland's imports intensity is 65% of GDP. That is the multinational
  services effect, not a units bug, and it is why the test bound is 0–100.
- The Relative file's exports leaf still resolves through the column headed
  `Total digitally delivered services ... as percent of GDP`, which is exports
  over GDP. Renaming it is a separate, loader-touching change.
- Enforced by the five range checks added to `scripts/tests/test_2027_units.py`
  and by the builder's `SPECS`/back-test flags.
