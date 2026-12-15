# 0009 — Harness changes for the 2027 edition

- **Date:** 2026-12-03
- **Status:** accepted; AI Human Capital leaf superseded by ADR 0023 (2026-12-15)

## Context

The 2027 Harness sheet was revised. Three questions had to be settled before the
new numbers could enter CHIPS:

- `Online Services Index` (UN E-Government Survey) arrived with full 71-country
  coverage but no home in the framework.
- The old sheet carried an empty placeholder row,
  `Digitally Manufacturing goods ? Net exports ? Computers, phones, chips,`,
  which had a planned `#24` but no data.
- `ICT sector employment` was relabelled as information & communications
  employment (ISIC Rev.4), which is a narrower population than ICT.

The sheet also carried `Digitally delivered services (Net exports)`, and the
Apps and platform group had drifted to six members at 0.17 each (1.02).

## Decision

- **Net exports are dropped.** Digitally delivered imports and exports are both
  in Real Economy, so net exports is their residual and would double-count.
- **Online Services Index joins HARNESS · Apps and platform** as an equal member.
  The group is now seven leaves at 1/7; the earlier 0.17 weights no longer total
  100% and are retired.
- **ICT Goods imports and ICT Goods exports join HARNESS · Real Economy**,
  replacing the empty placeholder. Real Economy is five equal leaves at 0.2.
- **Higher ICT Goods imports is better**, matching how digitally delivered
  services imports is already scored.
- The employment leaf keeps the canonical column
  `Employment: ICT sector (thousands)` and the spec name `ICT sector employment`,
  so the scope change lives in the data, not in the framework keys.

All three new indicators are declared in `EDITION_2027_SENTINELS`, so 2024–2026
resolve against the untouched baseline.

## Consequences

- CHIPS carries **65 leaves** for 2027 (58 before).
- Real Economy loses coverage: ICT Goods have 62/71 countries, employment 55/71.
  Four countries (Algeria, Ethiopia, Iraq, Ukraine) contribute only 2 of the 5
  leaves. Aggregation redistributes the missing weight; the group is not dropped
  because those countries still have two contributors.
- The Relative edition gains `Online Services Index` (copied — already a 0–1
  score) and `ICT Goods imports/exports (% of GDP)`, built from `GDP_2025_USD`.
- Enforced by `SIDE_dashboard/tests/test_chips.py::test_2027_extension` (leaf
  count, membership, equal weights) and
  `scripts/build_relative_2027.py` (45 written columns).
