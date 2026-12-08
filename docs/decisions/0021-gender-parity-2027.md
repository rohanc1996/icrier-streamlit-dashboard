# 0021 — Gender parity in internet use, 2027 edition

- **Date:** 2026-12-08
- **Status:** accepted

## Context

The 2027 Absolute file carries a gender column inherited from 2025 that is
empty, and the 2024 edition carried a different one: *"Gender gap in % of
population using the internet (percentage points)"*, filled for 19 countries.
Neither version is reproducible from a source in the repo, and the 2024 values
do not agree with the ITU/WDI split — Argentina is published at 9 points, while
WDI 2024 gives 90.2% male and 89.1% female, a 1.1-point gap; Japan 14 against
6.0, Mexico 16 against 1.8.

A hand-assembled workbook was supplied
(`data/2027 individual indicators/gender internet users.xlsx`): male and female
internet-use rates for the 71 SIDE countries, 2000–2025, visually matching WDI
`IT.NET.USER.MA.ZS` / `.FE.ZS`. It is usable but not safe to read directly — its
country labels disagree with its own data on two rows. The row labelled
*Nigeria* holds Nicaragua's series (male 9.61537, female 10.0280 in 2006, an
exact WDI match; Nigeria has no gender split at all) and the row labelled
*Viet Nam* holds Venezuela's (47.4759 / 50.6182 in 2012, also exact). Viet Nam
does have a real 2020–2024 series which the workbook loses.

## Decision

1. **The 2027 indicator is a count, not a percentage-point gap**: the number of
   women who would need to start using the internet (or stop, if negative) for
   the female rate to equal the male rate.

       women_needed = female_population(year) x (male_rate - female_rate) / 100

   Reported in whole persons, appended to the CONNECT block. Positive is a
   shortfall of women; negative means more women than men are online.

2. **Rates come from the World Bank API**, `IT.NET.USER.MA.ZS` and
   `.FE.ZS`, requested by ISO-3 code for 2000–2025
   (`scripts/data_sources/world_bank/fetch_gender_internet.py`). The workbook is
   not parsed: keying on ISO-3 is what removes the two mislabelled rows, and it
   recovers Viet Nam.

3. **Population comes from the same WPP 2024 bulk file as the total
   population**, `WPP2024_TotalPopulationBySex.csv.gz`, column `PopFemale`
   (medium variant, persons), cached separately by
   `scripts/data_sources/undesa/fetch_undes_female.py`. The existing total
   population cache is untouched.

4. **Year floor of 2020.** A country takes its latest year at or after 2020 with
   both rates present; the year is recorded per country in
   `data/derived/gender_parity/gender_parity_2027.csv`. Older observations are
   left blank rather than published as if current — this blanks Algeria (2018),
   Australia (2017), Ghana (2010), New Zealand (2012) and the United States
   (2015). Nigeria, Rwanda and South Africa have no gender-disaggregated series
   in any year. 63 of 71 countries are filled.

5. **The 2024 and 2025 columns stay frozen.** The 2024 numbers are a different
   definition from an undocumented source; restating a published year is not a
   side effect of adding a 2027 indicator. The 2025 zeros are placeholders and
   also stay.

6. **The damaged 2026 header is repaired for 2027 only.** A find-and-replace
   turned "need" into "neeGenderd" and dropped the leading "Gender", which
   silently defeated the loader's friendly-name and `HIGHER_IS_BETTER = False`
   lookups. `HEADER_FIXES` in `scripts/build_2027_absolute.py` restores the
   label; the 2026 file keeps its published header.

7. **The Relative series restates the count per 1,000 internet users**
   (`Share of women needed per 1,000 internet users to achieve parity` =
   `women_needed ÷ Internet_users_avg_findex24_statista26 × 1,000`), using the
   standard `iu` denominator the rest of that file uses. Per 1,000 rather than a
   fraction because a fraction reads as 0.007 / 0.147 / 0.113. The denominator
   is a user base, not a subset, so the header says *per 1,000 internet users*,
   never *% of*.

8. **It is a CHIPS leaf in CONNECT · Access, for 2027 only.** CONNECT · Access
   goes from four equal weights (25% each) to five (20% each), applied in
   `chips_hierarchy._extend_2027` and gated by the existing 2027 sentinels. The
   gender header is deliberately **not** added to `EDITION_2027_SENTINELS`:
   detection is any-match, and the 2025 file carries the same cleaned header, so
   it would make 2025 inherit the whole 2027 extension.

## Consequences

- The indicator is auditable end to end: the derived CSV carries the year, both
  rates and the female population behind each number, and
  `data/2027 individual indicators/gender-gap-transposed.csv` holds the same
  series in the folder's indicator-rows × country-columns layout, together with
  the internet-user denominator and the per-country data year — enough to
  reproduce either the Absolute count or the Relative rate from one file.
- Re-running the two fetchers refreshes the series; nothing is hand-edited. When
  WDI publishes 2026 splits, `MIN_YEAR` stays 2020 and the per-country year moves
  forward on its own.
- The published series is not comparable with 2024's percentage-point column.
  Any chart that puts 2024 and 2027 on one axis needs a note saying so.
- Enforced by `scripts/tests/test_gender_parity.py` (recomputation, coverage,
  frozen editions, the relative identity and the framework placement) and
  `scripts/build_gender_parity_2027.py`.

## Consequences of the framework placement

- All 2027 CONNECT scores move, because Access is reweighted from 25/25/25/25 to
  20 each and gains a leaf. Pillar ranks can move with them; 2024–2026 are
  untouched (`scripts/tests/frozen_years.py`).
- Nigeria, Rwanda and South Africa have no value, so their Access sub-score is
  computed from four leaves instead of five — CHIPS redistributes the missing
  weight, so no country is scored as zero, but the effective weights differ.
- The **Absolute** edition scores the headcount, the **Relative** edition the
  per-1,000 rate. Both resolve to the same leaf through
  `loader.RELATIVE_TO_CANONICAL`, exactly as `Number of internet users` and
  `Share of population using the internet` already do. The Absolute version is
  scale-dependent (India carries by far the largest count) — the same trade-off
  the other Access counts already accept.
- The `iu` denominator is the 2025 blend while the rates are 2020–2025 per
  country; every other Relative SPEC mixes years the same way, and the derived
  table keeps the numerator's own year visible.
