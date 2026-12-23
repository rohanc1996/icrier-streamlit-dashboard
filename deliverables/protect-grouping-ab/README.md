# PROTECT with and without sub-pillars — SIDE 2027

This folder is an A/B experiment, not a published SIDE result. It compares the
PROTECT pillar score and within-PROTECT rank under two hierarchies, holding the
2027 indicator values and indicator scoring fixed.

**A — with sub-pillars (current method).** Preparedness, Risk of Attack and AI
each receive one-third of the PROTECT pillar; indicators are equal-weighted
within each group.

**B — no sub-pillars.** The three groups are removed and each of the eight
PROTECT indicators receives one-eighth of the pillar.

The comparison therefore combines removing the groups with equal-weighting all
indicators. It is not a pure grouping effect: the current groups contain 2, 3
and 3 indicators, so they give a Preparedness indicator twice the pillar weight
of an indicator in either other group.

## Reading the CSV

`protect_grouping_ab_2027.csv` has one row per country.

- Scores are PROTECT pillar scores on a 0–100 scale.
- `score_difference_with_minus_without_points` = A − B. Positive means the
  sub-pillars raise that country's PROTECT score.
- Ranks are within PROTECT only: 1 is the highest score. Tied scores share the
  best rank (competition ranking: 1, 1, 3). Ranks use unrounded scores.
- `rank_improvement_when_ungrouped_places` = rank A − rank B. Positive means the
  country moves up when the sub-pillars are removed.
- `protect_indicators_present_of_8` counts indicators with data. It is the same
  in both arms.

Scores are rounded to two decimals in the CSV; differences are calculated from
unrounded scores and then rounded. The 2027 **Absolute** file and z-score
scaling are used. Pillar scores only; CHIPS and its ranks are out of scope.

## Missing data

All 71 countries score in both arms, but 47 have at least one missing
PROTECT indicator. Each arm applies the normal CHIPS missing-data rules inside
its own groups: a group is dropped if more than half its members are missing,
and remaining members are reweighted. Flattening changes those groups and
thresholds as well as the weights, so for countries with missing indicators the
difference also reflects missing-data redistribution.

## What changes

- 69 of 71 countries change score; 60 change rank.
- Mean absolute score difference: 1.10 points.
- Largest absolute difference: 4.78 points (Kazakhstan).

Re-run:

```bash
./.venv/bin/python scripts/analysis/protect_grouping_ab.py
```
