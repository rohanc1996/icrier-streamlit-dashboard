# 0031 — Energy start-ups for the 2027 edition

- **Date:** 2026-12-28
- **Status:** accepted

## Context

Both 2027 columns for the SUSTAINABILITY energy start-up leaf were empty.
`data/reference/corrected startup data.xlsx` provides three columns in SIDE
2026 country order (no country column): the number of energy start-ups
(latest, 2023 or 2022), a corrected share of energy start-ups that are
digital (2022 numerator and denominator when 2023 is missing), and the old
2026 share series. The old series matches the 2026 Relative column exactly at
its 2-dp rounding (max difference 0.0049); the corrected share differs for
seven countries: New Zealand, Portugal, Republic of Korea, Romania, Saudi
Arabia, Singapore and South Africa. It fixes the three 2026 shares above 1
(NZ 1.15, Portugal 3.56, Korea 3.00).

## Decision

1. **Absolute** `Number of energy and digital startups` = `count x corrected
   share` (Option A). This keeps the leaf definition, reproduces the 2026
   Absolute values for the other 63 populated countries at 2-dp rounding, and
   adopts the seven corrections.
2. **Relative** `Share of energy startups that are digital` = the corrected
   share as a fraction 0-1 (2026 convention).
3. **Precision**: source precision is kept in both columns; the 2026 edition
   published 2-dp rounded values.
4. **Zeros stay zeros**: 18 countries are genuine zeros (13 with count 0, 5
   with start-ups but 0% digital) and are written as `0`, matching 2026 and
   the missing-data rules. Only Costa Rica (`-` in the source) stays blank in
   both columns; coverage is 70/71.
5. **Carried forward with halved weight**: the series is a 2026-vintage
   carry-forward for all countries and is added to
   `data/reference/2027 - carried forward.csv` (`scope = all`) and
   `CARRIED_FORWARD_WEIGHT_CUT_2027` as
   `Share of energy startups that are digital -> Number of energy and digital
   startups` (ADR 0030). In the seven-member SUSTAINABILITY group the energy
   start-up leaf gets weight 1/10 and the three other carried-forward leaves
   too, while the three fresh leaves (smart-grid patents, VC, water stress)
   get 2/10 each.
6. **Mixed years** are recorded in the source-vintage rows: counts are 2023 or
   2022, and the share falls back to 2022 for both legs when 2023 is missing.

## Implementation

- `scripts/data_sources/startups/build_energy_startups_2027.py` reads the
  workbook, attaches the 2026 country order, asserts the old series matches
  2026 Relative, and writes
  `data/2027 individual indicators/energy_startups_2027.csv` with the product,
  share, raw count and old share.
- `scripts/build_energy_startups_2027.py` fills the two existing 2027
  columns in place (idempotent, line endings preserved, refuses to overwrite
  a differing populated cell without `--force`).
- The Sustain pillar sheet row 39 is backfilled with
  `scripts/sync_pillar_from_absolute.py`; `build_2027_absolute.py` rebuilds the
  combined file identically.
- No framework membership change: the leaf already exists.
