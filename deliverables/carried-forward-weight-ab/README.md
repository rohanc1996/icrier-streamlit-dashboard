# Halving weights of fully carried-forward indicators — SIDE 2027

This folder is an A/B experiment, not a published SIDE result. It compares the
current 2027 CHIPS framework (A) with one in which every indicator carried
forward from 2026 for all countries has its framework weight halved (B).
Indicator values, scoring, pillar and sub-pillar allocations, and missing-data
rules are unchanged.

VC investment is excluded because it was carried forward for only 15 countries.
Partial coverage would give the indicator a different weight in different
countries. The source is `data/reference/2027 - carried forward.csv`, selecting
`scope = all` and `source_edition = 2026`.

## Reading the CSVs

`country_results_2027.csv` has one row per country:
- `chips_score_base` and `chips_score_test` are on the published 0–100 scale.
- `score_difference_base_minus_test` is A − B; positive means the weight cut
  lowered the country's score.
- `chips_rank_base` and `chips_rank_test`: 1 is the highest score, with ties
  sharing the best rank. Ranks use unrounded pillar scores.
- `rank_improvement_base_minus_test` is positive when a country moves **up**
  after the weight cut. Scores in the CSV are rounded to two decimals;
  differences use unrounded scores.

`pillar_results_2027.csv` has one row per country and pillar with the same
columns. `indicator_weights_2027.csv` lists each carried-forward indicator's
weight within its leaf group before and after the cut. This is the weight the
CHIPS hierarchy applies inside that group, not its share of the overall index.

## What changes

- 32 of 71 countries change CHIPS score; 14 change
  overall rank.
- Mean absolute CHIPS score difference: 0.05 points.
- Largest absolute score difference: 0.33
  points (Singapore).
- Largest overall rank move: 3 place(s).

### Largest overall rank moves

| Country | Rank A | Rank B | Places moved | Score difference (A − B) |
| --- | ---: | ---: | ---: | ---: |
| Romania | 26 | 29 | -3 | +0.00 |
| Switzerland | 29 | 26 | +3 | -0.22 |
| New Zealand | 37 | 35 | +2 | -0.07 |
| Nigeria | 35 | 37 | -2 | +0.00 |
| Denmark | 22 | 23 | -1 | -0.09 |
| Finland | 31 | 30 | +1 | -0.15 |
| Indonesia | 19 | 20 | -1 | +0.00 |
| Israel | 20 | 19 | +1 | -0.32 |

### Pillars

- CONNECT: 0 of 71 scored countries change rank; largest move 0 place(s).
- HARNESS: 0 of 71 scored countries change rank; largest move 0 place(s).
- INNOVATE: 32 of 71 scored countries change rank; largest move 5 place(s).
- PROTECT: 0 of 71 scored countries change rank; largest move 0 place(s).
- SUSTAINABILITY: 0 of 65 scored countries change rank; largest move 0 place(s).

## Indicators and weights

All 11 fully carried-forward indicators
matched the framework. Of these, 2 change weight because
they share their group with at least one indicator that was not carried
forward. The other 9 sit in groups where every member is carried forward:
halving every member and renormalising leaves the group's shares unchanged.

| Indicator | Group | Weight A | Weight B | Weight changed? |
| --- | --- | ---: | ---: | --- |
| Compute capacity | CONNECT · AI · AI | 33.33% | 33.33% | no (group cancels) |
| Open Data Score | HARNESS · AI · AI | 20.00% | 20.00% | no (group cancels) |
| Consumer Spend on Mobile Apps (millions USD) | HARNESS · Apps and platform · Apps and platform | 14.29% | 14.29% | no (group cancels) |
| Newly Funded AI Companies | INNOVATE · AI · Investment & commercial | 33.33% | 20.00% | yes |
| AI Research and Development- score | INNOVATE · AI · Research | 50.00% | 33.33% | yes |
| Public trust score | PROTECT · AI · AI | 33.33% | 33.33% | no (group cancels) |
| Responsible AI - Conference Submissions on RAI Topics (Total) | PROTECT · AI · AI | 33.33% | 33.33% | no (group cancels) |
| Safety and security | PROTECT · AI · AI | 33.33% | 33.33% | no (group cancels) |
| AAL by Climate (Million USD) for the Telecom Sector- Existing Climate | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 14.29% | no (group cancels) |
| E-waste generated (million kg) | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 14.29% | no (group cancels) |
| Total renewable energy production (GWh) | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 14.29% | no (group cancels) |

## Method checks

The script checks that resolved pillar, sub-pillar and indicator-group weights
total 1 in both arms, the indicator sets and order match, no non-carried
indicator changes weight, no carried
indicator gains weight, pillar weights are unchanged, and every selected
indicator resolves to a 2027 column. `tests.test_chips` is not affected because
no published framework or dashboard default is modified.

Re-run:

```bash
./.venv/bin/python scripts/analysis/carried_forward_weight_ab.py
```
