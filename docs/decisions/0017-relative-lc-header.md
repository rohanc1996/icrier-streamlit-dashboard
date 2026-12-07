# 0017 — Relative 2027 LC basket header

- **Date:** 2026-12-07
- **Status:** accepted
- **Scope:** `SIDE 2027 - Relative.csv`, `scripts/build_relative_2027.py`,
  `SIDE_dashboard/core/loader.py`. Frozen editions are untouched.

## Context

The 2027 Relative file has two mobile-basket columns. The first is labelled
`Price of mobile data and voice basket (HC)  (% of GNI PC)` and the second
carried the inherited 2026 label
`Price of mobile data and voice basket (HC)  (% of GNI PC).1` — a duplicate HC
label with a spreadsheet's `.1` suffix. The second column does not hold HC
values: `scripts/build_relative_2027.py` builds it from the **LC** absolute
series, and the dashboard maps it to the canonical LC column.

The label survived because 2026 published the same `.1` suffix and the builder
resolved it by exact header match. It is misleading in 2027, where the pillar
sheets and the published headers otherwise name both baskets correctly.

## Decision

Rename the 2027 Relative header to name the series it actually contains:

| Current header | New header |
|---|---|
| `Price of mobile data and voice basket (HC)  (% of GNI PC).1` | `Price of mobile data and voice basket (LC)  (% of GNI PC)` |

The values are not changed, and the 2024–2026 files keep the old label.

## Evidence that the column is LC

- The column is built from `Price of mobile data and voice basket (LC) (PPP)`
  in `scripts/build_relative_2027.py` (`Spec` for the `.1` header).
- For the 42 countries where absolute HC and LC differ, the ratio of the two
  relative columns reproduces `HC_abs / LC_abs`; the maximum difference is
  `9.6e-06`.

## Consequences

- `scripts/build_relative_2027.py` uses the new header in its `Spec`, so a
  rebuild resolves the existing column instead of appending a duplicate.
- `SIDE_dashboard/core/loader.py` maps the new header to
  `Price of mobile data and voice basket (LC) (PPP)`; whitespace folding in
  `canonical_key` keeps the alias matching.
- `data/2027 pillar-wise/SIDE 2027 Relative - Connect.csv` uses the corrected
  label.
- Snapshot deliverables under `deliverables/` that still show the `.1` label are
  historical outputs and are not regenerated here.

## Verification

- `scripts/build_relative_2027.py --dry-run` resolves every column (its
  `resolve_header` assertions pass).
- The Relative file still has 87 columns; only one header cell changed.
- Cell-for-cell values are unchanged, so CHIPS scores are unaffected.
