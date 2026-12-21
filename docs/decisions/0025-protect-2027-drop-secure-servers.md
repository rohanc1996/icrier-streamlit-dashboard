# 0025 — PROTECT · Preparedness for 2027: drop Number of Secure servers

- **Date:** 2026-12-21
- **Status:** accepted
- **Scope:** `data/SIDE 2027 - Absolute.csv`, `data/SIDE 2027 - Relative.csv`,
  `data/2027 pillar-wise/SIDE 2027 Absolute - Protect.csv`,
  `SIDE_dashboard/core/chips_hierarchy.py`, the 2027 builders, reference
  sidecars and tests. Earlier editions are untouched.

## Context

`Number of Secure servers` (World Bank IT.NET.SECR.P6) had no 2027 update and
its 2027 values were carried forward from the 2026 edition. The 2027 unit and
carry-forward audits also flagged the series as a known corrupted source
(extreme spread and implausible country values). It is no longer a usable
measure of Preparedness for the 2027 edition.

## Decision

1. **Drop `Number of Secure servers` from 2027 only.** Remove its Absolute and
   Relative columns from the 2027 edition files, the PROTECT pillar sheet and
   the 2027 CHIPS spec (`_extend_2027`). The baseline framework keeps the leaf
   so 2024–2026 score exactly as published.
2. **PROTECT · Preparedness becomes two equal leaves at 1/2 (50%) each:**
   Cybersecurity Revenue and NCSI Index Score. The 2027 NCSI addition already
   reset the group to equal weights; dropping Secure servers renormalises the
   two remaining leaves.
3. Remove the series from `2027 - carried forward.csv`,
   `2027 - indicator sources and vintages.csv`, `indicator-remarks.csv` and the
   2027 builders. The loader's relative alias and display-label fix stay,
   because the frozen 2026 Relative file still uses them.

## Consequences

- 2027 leaf count falls from 66 to 65; Preparedness weights are 0.50 / 0.50.
- 2027 Preparedness, PROTECT and CHIPS scores/ranks change for countries whose
  Secure servers score differed from the two remaining leaves. 2024–2026 are
  byte-identical.
- Enforced by `SIDE_dashboard/tests/test_chips.py::test_2027_extension`
  (65 leaves, Preparedness at 1/2, Secure servers absent from 2027 but present
  in the baseline).
