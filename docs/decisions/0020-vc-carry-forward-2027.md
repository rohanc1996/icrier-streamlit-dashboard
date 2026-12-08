# 0020 — Partial VC carry-forward into the 2027 edition

- **Date:** 2026-12-08
- **Status:** accepted
- **Scope:** `data/SIDE 2027 - Absolute.csv`,
  `data/2027 pillar-wise/SIDE 2027 Absolute - Sustain.csv`,
  `data/SIDE 2027 - Relative.csv` (regenerated),
  `data/reference/2027 - carried forward.csv`. No 2024–2026 file changes.

## Context

The 2027 VC series (“VC investments in AI and environmental sustainability by
country”, USD million) covers 35 of 71 countries; the 2026 edition covers 46.
Fifteen countries have a positive 2026 value but a blank 2027 cell: Argentina,
China, Czechia, Egypt, Ghana, Greece, Ireland, Kazakhstan, Malaysia, Mexico,
Pakistan, Republic of Korea, Slovakia, South Africa and the United States.

Chile and Türkiye have 2026 values of `0.00` and no 2027 value. A separate check
found six 2026 zeros (the two above plus India, Netherlands, Norway and
Portugal) and confirmed they are genuine in both 2026 files: the dashboard loads
those same files through `core.loader.load_app_data`, so it cannot show a
non-zero 2026 value for them. The 2025 edition has non-zero VC values for all
six, but it measures “Venture Capital Investments in AI” without the
environmental-sustainability component and is not comparable (overlap ratios
range from 0.04× to 1,384×). The 2026 files stay frozen.

## Decision

1. **Carry the fifteen positive 2026 values into blank 2027 cells only**, in the
   combined Absolute file and the Sustain pillar sheet. Populated 2027 cells are
   never overwritten. Chile and Türkiye stay blank because the only available
   value is a zero.
2. **Regenerate the 2027 Relative column from the Absolute file** with
   `scripts/build_relative_2027.py`, so the carried values use the 2027 unit
   (plain USD per person) rather than the 2026 per-capita convention, which was
   1000× larger (ADR 0013).
3. **Record provenance as partial** in
   `data/reference/2027 - carried forward.csv` (`scope = partial (15 countries)`).
   The loader flags the whole indicator as carried forward, which is the
   conservative reading.
4. **Flag the vintage mix in the publication note**: the populated 2027 cells
   are 2026-vintage data; the fifteen carried cells are 2024/25-vintage data
   from the 2026 edition. They are not a 2027 observation.

## Consequences

- Absolute, pillar and Relative VC coverage rises from 35 to **50 of 71**. The
  United States (5,672), China (571), South Africa (350) and Mexico (289) enter
  the series; India, Portugal, the Netherlands and Norway are unchanged.
- SUSTAINABILITY scores and ranks move for the fifteen countries (US and China
  had previously scored without VC), and the 2027 coverage-audit deliverables
  now understate VC coverage until regenerated.
- Implemented by `scripts/analysis/carry_forward_vc_2027.py` (fill-only,
  refuses to overwrite) and `scripts/build_relative_2027.py`. Re-run
  `scripts/tests/frozen_years.py`, `scripts/tests/test_2027_units.py`,
  `scripts/tests/test_gdp_reference.py` and
  `SIDE_dashboard/tests/test_chips.py` after data changes.
