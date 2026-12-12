# 0022 — AI private investment is percent of GDP (and how it is labelled)

- **Date:** 2026-12-12
- **Status:** accepted
- **Scope:** reader-facing label in `SIDE_dashboard/core/loader.py`; no data
  files, no scoring change.

## Context

A reader flagged that "Estimated funding as a % of GDP" did not look like a
percentage and suspected a unit conversion. The values are correct:

- The 2027 Absolute column (`Total AI Private Investment in Millions`) is USD
  millions and matches the OWID/CSET series (`abs × 1e6 / OWID ≈ 1.000`).
- `SIDE 2027 - Relative.csv` → `AI private investment (% of GDP)` equals
  `abs_mn × 1e6 / GDP_2025 × 100` for every overlapping country (max relative
  deviation 4×10⁻⁶ from 6-significant-digit rounding). US 0.978%, Singapore
  2.48%, Sweden 1.26%.
- `SIDE 2026 - Relative.csv` still uses the old header
  `Total AI Private Investment in Millions`, but its values are also percent of
  GDP (`abs / GDP_2024 × 100`; US 0.37%). The header is wrong; the values are
  not. ADR 0012 corrected the 2027 label only, because 2026 is the frozen
  published record.

The confusion is compounded by the app: Absolute and Relative share one
canonical key, `Total AI Private Investment in Millions` — millions in one
base, percent in the other — and the friendly name was the bare
"AI private investment".

## Decision

1. **No rescale.** The stored values are percent of GDP in Relative and USD
   millions in Absolute. Do not "fix" them.
2. **Do not edit the frozen 2026 CSV header.** ADR 0012's 2027 correction
   stands; 2026 stays as published.
3. **The reader-facing label states the unit of the loaded base.** In
   `loader.load_app_data`, the friendly name is `AI private investment (% of GDP)`
   for a Relative file and `AI private investment (USD millions)` for an
   Absolute file. The canonical key and `chips_hierarchy.py` mapping are
   unchanged, so CHIPS scores are identical.
4. **Record the price-base caveat.** The numerator (OWID/CSET) is in constant
   2021 US$ while the denominator is current (2025) US$ GDP. The ratio
   therefore mixes price bases; the distortion is largest for high-inflation
   countries (Argentina, Türkiye). This is the published series, not a
   conversion error, and is noted here rather than adjusted.

## Consequences

- Dashboard dropdowns, charts and tables now read the unit from the label; no
  view code needed changing because every view renders `data.friendly_names`.
- Anyone reading the 2026 Relative file still sees the misleading header; this
  ADR is the pointer that explains it.
- Enforced by `test_ai_investment_label_units` in
  `SIDE_dashboard/tests/test_chips.py` and the range checks in
  `scripts/tests/test_2027_units.py`.
