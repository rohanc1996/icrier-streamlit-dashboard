# 0028 — Smart-grid patents for the 2027 edition

- **Date:** 2026-12-24
- **Status:** accepted

## Context

Both 2027 columns for the SUSTAINABILITY smart-grid patent leaf were empty:
Absolute `Patents filed (2000-2024) in Smart Grids` and Relative `Patents filed
(2000-2023) in Smart Grids as a % of enabling tech patents`. A refreshed
IRENA INSPIRE workbook, `data/reference/irena inspire patents.xlsx`, arrived
with two windows: a 2016–2025 block and a cumulative 2000–2025 block.

The workbook replaced an earlier copy in which the cumulative denominator was
headed "Total Patents (2000-2025)". The values are unchanged; the header now
reads **"Total Enabling Patents (2000-2025)"**, matching the leaf definition.
The 2015–2025 block is unused.

## Decision

1. **Absolute** takes the cumulative `Smart Grid Patents (2000-2025)` count
   (column G), renamed `Patents filed (2000-2025) in Smart Grids`. Coverage is
   **70/71**; Viet Nam is blank in the source and stays blank.
2. **Relative** is the cumulative share `Smart Grid Patents (2000-2025) ÷ Total
   Enabling Patents (2000-2025) × 100`, stored in **percentage points** (0–6.25)
   like the other share columns, under
   `Patents filed (2000-2025) in Smart Grids as a % of enabling tech patents`.
   Coverage is **60/71**: ten countries have a zero denominator (Bangladesh,
   Ghana, Iraq, Kuwait, Nigeria, Pakistan, Qatar, Rwanda, Sri Lanka, UAE) and
   are left blank rather than written as 0/0, and Viet Nam has no data. Counts
   of 0 with a positive denominator (Ethiopia, Guatemala, Kenya, Thailand,
   Uzbekistan) are valid and carry a share of 0.
3. **Extraction** lives in `scripts/data_sources/irena/build_patents_2027.py`,
   which maps the eight short country labels, treats `-` as missing, asserts
   no count exceeds its enabling total, and writes
   `data/2027 individual indicators/smart_grid_patents_2027.csv` carrying the
   numerator, the denominator and the derived share so every Relative value is
   auditable. `scripts/build_smart_grid_patents_2027.py` fills and renames the
   two columns in the combined files (idempotent; CRLF/LF preserved) and
   `scripts/sync_pillar_from_absolute.py` backfills the Sustain pillar sheet.
   The Relative column is not added to `build_relative_2027.py::SPECS` because
   it is a source-supplied ratio, not derived from the Absolute value.
4. **No framework change**: the leaf already exists at weight 0.17. The year
   change in both headers resolves through `canonical_key` to the same leaf;
   `EDITION_FRIENDLY_NAMES["2027"]` labels the Absolute series "Smart-grid
   patents (2000-2025)" without changing the label of earlier editions.
5. **Source window**: 2000–2025 cumulative for both legs (not the 2016–2025
   block), per the SIDE team's instruction on 2026-12-24.

## Sanity checks and consequences

- **Internal checks pass**: 71 unique countries/ISO codes; all counts are
  integers; smart grid ≤ enabling everywhere; cumulative ≥ the 2016–2025
  block; the workbook's own `%` equals numerator ÷ denominator exactly; share
  ranges 0–6.25% (Kazakhstan highest).
- **Not level-comparable with 2026.** The 2026 Absolute column had fractional
  values (e.g. Bangladesh 42.53, Iraq 46.01) and 14 countries with 40–117
  patents that are **0** in the new cumulative extract; Viet Nam had 44.65 in
  2026 and is blank now. A cumulative count cannot fall to zero, so the 2026
  column appears corrupted or misaligned. The 2026 Relative column is likewise
  not reproducible from this workbook (median ratio ≈6×, rank correlation 0.45
  against the new share). Both 2027 columns are therefore a break in level, not
  a restatement.
- Filling the leaf raises SUSTAINABILITY coverage (and therefore the 2027
  pillar and overall scores/ranks); countries without data keep the existing
  reweighting rule. Enforced by `scripts/tests/test_2027_units.py` (coverage,
  range, recomputation, zero-denominator blanks, Viet Nam blank, label) and
  `SIDE_dashboard/tests/test_chips.py` (Relative header mapping).
