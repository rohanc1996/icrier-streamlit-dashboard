# 0010 — Viet Nam unicorn valuation for the 2027 edition

- **Date:** 2026-12-03
- **Status:** accepted

## Context

The 2027 unicorn source sheet
(`Valuation of Unicorns as a percent of GDP`) returns `#N/A` for Viet Nam,
leaving it as one of only two countries without a value (Iraq is the other).
Viet Nam's published series is stable: 5,270 mn USD in SIDE 2025 Absolute and
5,300 mn USD in SIDE 2026 Absolute, with the 2026 Relative at 1.15% of GDP.
Holding the 2025–26 level for 2027 is a reasonable, transparent assumption.

## Decision

- Use the **SIDE 2026 Absolute value, 5,300 mn USD**, as Viet Nam's 2027
  Absolute unicorn valuation. It is read from
  `data/SIDE 2026 - Absolute.csv` by the ingestion script, not typed in as an
  approximate 5.3 bn.
- Derive the Relative value on the 2027 convention:
  `5,300 mn × 1e6 / GDP_2025_USD × 100 = 1.0297%`, stored as **1.03** (two
  decimals, matching the rest of the column).
- Do **not** record it as a carry-forward. This is a single-country value from
  the latest published figure, not a whole-column carry.

## Consequences

- Unicorn coverage is **70/71** in both Absolute and Relative; only Iraq is
  missing (its source cell is `#N/A`).
- Absolute 5,300 and Relative 1.03 are mutually consistent on the GDP_2025
  base: 1.03% backs out to about 5,301 mn, a 0.03% rounding difference.
- The 2026 Relative of 1.15% implies a GDP base of roughly 461 bn against the
  476.3 bn in the reference file, so the 2026→2027 relative change carries a
  small base-vintage discontinuity. Absolute figures are unaffected.
- Applies to `data/SIDE 2027 - Absolute.csv`,
  `data/SIDE 2027 - Relative.csv` and
  `data/2027 pillar-wise/SIDE 2027 Absolute - Innovate.csv`; reproducible via
  `scripts/analysis/add_2027_unicorns.py`.
