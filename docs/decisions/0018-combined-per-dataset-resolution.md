# 0018 — Per-dataset CHIPS resolution in the combined view

- **Date:** 2026-12-08
- **Status:** accepted
- **Scope:** `SIDE_dashboard/views/chips_explorer.py`,
  `SIDE_dashboard/core/chips.py`, `SIDE_dashboard/tests/test_chips.py`.
  No data files change.

## Context

The combined view (50/50 Relative × Absolute) resolved the CHIPS hierarchy
once, against the sidebar-selected dataset, and passed those same leaf objects
to both runs. That only works while every `leaf.column` exists in both frames.
It stopped being true when 2027 added digitally delivered services:

| Leaf | Absolute column | Relative column |
|---|---|---|
| Digitally delivered services (exports) | `Digitally delivered services (exports)` (post-`EDITION_ADJUSTMENTS`) | `Total digitally delivered services (million USD)` (post-`RELATIVE_TO_CANONICAL`) |

`chips.score_matrix` indexed `numeric_df[leaf.column]` unconditionally, so the
Relative run raised `KeyError` and the combined checkbox crashed the page. The
same mismatch exists in 2026, where the frozen Relative file carries the
duplicate HC header instead of LC (ADR 0017), so combined was broken there too.

## Decision

1. The combined view resolves the hierarchy **against each dataset's own
   columns** and never reuses one run's leaves for the other. Leaf names,
   order and weights are identical across editions and across the two base
   files (58 leaves for 2026, 65 for 2027), so blending, treemap merging and
   `blended_country_scores` remain valid.
2. `score_matrix` treats a leaf whose column is absent from the frame as
   missing (`NaN`), the same as an unresolved leaf. A schema gap must never
   raise, and missing data stays explicit rather than silently borrowed from
   the other file.
3. Per-dataset resolution is the intended path, not a fallback: the Relative
   file already carries exports as `Total digitally delivered services
   (million USD) as percent of GDP USD` (71/71 values), so resolving against
   its own headers recovers the indicator rather than scoring it missing.
4. The 2026 Relative LC series stays unresolved. ADR 0017 leaves the frozen
   2024–2026 labels untouched, and relative-only 2026 already scores LC as
   missing; combined 2026 now matches that behaviour (about 1.6pp lower median
   coverage on the Relative side) instead of crashing.

## Consequences

- Combined mode is robust to column-name drift between editions and between
  the Relative and Absolute files, without touching frozen data.
- A leaf that genuinely exists in only one base file lowers that side's
  coverage instead of aborting the page, consistent with the missing-data
  rules in `core/chips.py`.
- The synthetic `KeyError` regression is pinned by a test that runs
  Absolute-resolved pillars against each edition's Relative frame.
- Enforced in `views/chips_explorer.py` (`_combined_datasets` and the four
  call sites), `core/chips.py::score_matrix` (absent-column guard) and
  `tests/test_chips.py::test_cross_dataset_pillars`.
