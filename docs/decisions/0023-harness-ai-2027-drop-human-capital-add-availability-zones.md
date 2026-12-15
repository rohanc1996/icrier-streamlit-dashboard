# 0023 — HARNESS · AI for 2027: drop AI Human Capital, add Availability zones

- **Date:** 2026-12-15
- **Status:** accepted
- **Scope:** `data/SIDE 2027 - Absolute.csv`, `data/SIDE 2027 - Relative.csv`,
  the two 2027 Harness pillar sheets, `SIDE_dashboard/core/chips_hierarchy.py`,
  `SIDE_dashboard/core/loader.py`, the 2027 builders and tests. Earlier
  editions are untouched.

## Context

AI Human Capital (Tortoise Global AI Index) was added as a 2027 HARNESS · AI
leaf in ADR 0009 and carried into the Relative sheet in ADR 0014. The AI Talent
Pillar leaf already measures the same human-capital dimension, so the two were
judged repetitive. Separately, Availability zones hosting high AI capability
(Tier 1) GPUs was already in both 2027 edition files as an unscored Harness
input (count in Absolute, OECD share in Relative).

## Decision

1. **Drop AI Human Capital from 2027 only.** It is removed from the 2027 CHIPS
   spec, the 2027 edition and pillar CSVs, and the loader alias. The baseline
   framework does not carry it, so 2024–2026 are unaffected.
2. **Score Availability zones as a 2027 HARNESS · AI leaf**, using each edition
   as published: the Absolute run scores the count of Tier 1 availability
   zones; the Relative run scores the OECD share (% of total zones).
3. HARNESS · AI therefore remains **five equal leaves at 1/5 (20%) each**:
   Open Data score, Development: Open Source models score, AI Talent Pillar,
   Availability zones, AI tech-cycle trade exposure. Add Availability zones to
   `EDITION_2027_SENTINELS` and `_extend_2027`; do not change the baseline spec.
4. Availability zones stays in both edition files (its columns already exist)
   and is added as row 20 of `SIDE 2027 Relative - Harness.csv`.

## Consequences

- The leaf swap covers **38/71** countries for Availability zones. Applying the
  >50%-missing rule (3 of 5 absent), **Ecuador, Guatemala and Kazakhstan lose
  their AI sub-pillar score** in both editions, going from 71 to 68 countries
  with a scored AI sub-pillar. No country loses the HARNESS pillar score
  because the other sub-pillars remain present.
- The 2027 HARNESS · AI, HARNESS and overall CHIPS scores and ranks shift; this
  is a working-edition change, not a correction to the frozen 2024–2026 files.
- Availability zones is a count in Absolute and a share in Relative; the two
  are not monotone equivalents when total zones vary, so cross-edition
  comparison on this leaf is a unit/base question, as already documented for
  the other Relative gaps (ADR 0014).
- Enforced by `test_chips.py::test_2027_extension` (membership and equal
  weights) and the range checks in `scripts/tests/test_2027_units.py`.
