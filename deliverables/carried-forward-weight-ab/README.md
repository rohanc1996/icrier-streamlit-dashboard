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

- 70 of 71 countries change CHIPS score; 47 change
  overall rank.
- Mean absolute CHIPS score difference: 0.26 points.
- Largest absolute score difference: 0.63
  points (Switzerland).
- Largest overall rank move: 9 place(s).

### Largest overall rank moves

| Country | Rank A | Rank B | Places moved | Score difference (A − B) |
| --- | ---: | ---: | ---: | ---: |
| Peru | 45 | 54 | -9 | +0.60 |
| Kazakhstan | 59 | 51 | +8 | -0.49 |
| Italy | 25 | 32 | -7 | +0.50 |
| Finland | 34 | 28 | +6 | -0.37 |
| Switzerland | 31 | 25 | +6 | -0.63 |
| Romania | 26 | 31 | -5 | +0.33 |
| Croatia | 49 | 45 | +4 | -0.45 |
| Hungary | 39 | 35 | +4 | -0.55 |

### Pillars

- CONNECT: 40 of 71 scored countries change rank; largest move 8 place(s).
- HARNESS: 47 of 71 scored countries change rank; largest move 10 place(s).
- INNOVATE: 32 of 71 scored countries change rank; largest move 5 place(s).
- PROTECT: 65 of 71 scored countries change rank; largest move 31 place(s).
- SUSTAINABILITY: 56 of 71 scored countries change rank; largest move 21 place(s).

## Indicators and weights

All 12 fully carried-forward indicators
matched the framework. Of these, 12 change weight because
they share their group with at least one indicator that was not carried
forward. The other 0 sit in groups where every member is carried forward:
halving every member and renormalising leaves the group's shares unchanged.

| Indicator | Group | Weight A | Weight B | Weight changed? |
| --- | --- | ---: | ---: | --- |
| Compute capacity | CONNECT · AI · AI | 33.33% | 20.00% | yes |
| Open Data Score | HARNESS · AI · AI | 20.00% | 11.11% | yes |
| Consumer Spend on Mobile Apps (millions USD) | HARNESS · Apps and platform · Apps and platform | 14.29% | 7.69% | yes |
| Newly Funded AI Companies | INNOVATE · AI · Investment & commercial | 33.33% | 20.00% | yes |
| AI Research and Development- score | INNOVATE · AI · Research | 50.00% | 33.33% | yes |
| Public trust score | PROTECT · PROTECT · PROTECT | 12.50% | 7.69% | yes |
| Responsible AI - Conference Submissions on RAI Topics (Total) | PROTECT · PROTECT · PROTECT | 12.50% | 7.69% | yes |
| Safety and security | PROTECT · PROTECT · PROTECT | 12.50% | 7.69% | yes |
| AAL by Climate (Million USD) for the Telecom Sector- Existing Climate | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 10.00% | yes |
| E-waste generated (million kg) | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 10.00% | yes |
| Number of energy and digital startups | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 10.00% | yes |
| Total renewable energy production (GWh) | SUSTAINABILITY · Sustainability · Sustainability | 14.29% | 10.00% | yes |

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
