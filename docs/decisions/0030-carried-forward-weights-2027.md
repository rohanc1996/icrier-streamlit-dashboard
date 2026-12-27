# 0030 — Halve weights of fully carried-forward indicators for 2027

- **Date:** 2026-12-27
- **Status:** accepted
- **Scope:** the 2027 CHIPS framework. Earlier editions are untouched.

## Context

Several 2027 indicator series were copied from the 2026 report because their
sources had not published an update. A 2027 value that is entirely a
carry-forward should not count as much as a freshly sourced indicator in the
same group. An A/B test showed that halving these weights could change overall
ranks without changing indicator scores.

One 2027 carry-forward, VC investment, applies to only 15 countries. The other
11 apply to every country.

## Decision

For 2027 only, halve the framework weight of each indicator carried forward
from 2026 for every country, then renormalise within its existing indicator
group so the group still totals 100%. This applies after the 2027 membership
changes, including the flat PROTECT pillar. The 11 indicators are listed in
`CARRIED_FORWARD_WEIGHT_CUT_2027` in
`SIDE_dashboard/core/chips_hierarchy.py`.

VC investment is excluded. It was carried forward for only 15 countries;
halving its indicator weight would also reduce the weight of its freshly
sourced values in the other countries. Country-specific indicator weights are
not part of the CHIPS framework.

## Consequences

Mixed groups no longer use equal indicator weights: carried-forward leaves
receive half the weight of fresh leaves before normalisation. Groups in which
every member is carried forward keep their relative weights, because halving
every member cancels out. 2024–2026 scores are unchanged.

The constant is reconciled against the `scope = all` rows of
`data/reference/2027 - carried forward.csv` in `tests/test_chips.py`, which also
pins the resulting group weights and checks that the partial VC entry is not
included.
