# 0029 — PROTECT without sub-pillars for 2027

- **Date:** 2026-12-27
- **Status:** accepted
- **Scope:** the 2027 CHIPS framework, dashboard, web export and web UI.
  Earlier editions are untouched.

## Context

The 2027 PROTECT pillar had three sub-pillars — Preparedness, Risk of Attack
and AI — each carrying one-third of the pillar. That gave a Preparedness
indicator twice the pillar weight of an indicator in either other group. An
A/B experiment compared the three-group framework with a flat pillar in which
all eight indicators count equally. Removing the groups changed 69 of 71
country scores and 60 of 71 PROTECT ranks; the largest score change was 4.78
points. Because 47 countries have at least one missing PROTECT indicator, the
experiment also exposed how group-level missing-data rules interact with the
number of indicators in each group.

The experiment is saved under `deliverables/protect-grouping-ab/`.

## Decision

For 2027 only, PROTECT has no sub-pillars. Its eight indicators each carry
1/8 of the pillar, and the pillar's share of CHIPS remains 12.5%. Preparedness,
Risk of Attack and AI are no longer framework groups. 2024–2026 keep the
three-group hierarchy unchanged.

Internally the engine still needs a container for a flat pillar. The 2027 spec
uses one container with the pillar's own name and all eight leaves at equal
weight. `H.is_flat_pillar` identifies it; dashboard tables, sub-pillar keys,
treemaps, country selectors and the web UI hide it so the pillar opens directly
onto its indicators.

## Consequences

- 2027 PROTECT scores change to the no-sub-pillar arm of
  `deliverables/protect-grouping-ab/`, and CHIPS scores that include PROTECT
  change with them. 2024–2026 are byte-identical.
- The dashboard and web app no longer present a PROTECT sub-pillar layer or
  count it in sub-pillar coverage.
- Enforced by `SIDE_dashboard/tests/test_chips.py::test_2027_extension`
  (eight equal weights, flat flag, no `PROTECT · …` sub-pillar keys).
