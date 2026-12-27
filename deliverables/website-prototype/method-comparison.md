# Scaling methods — score and rank comparison

Edition **2027 Absolute**, exported from the CHIPS
engine (`SIDE_dashboard/core/chips.py`) on 2026-12-27T11:44:09Z.

`full_minmax` = full-range min–max (`scaling.METHOD_FULL`); `z` = z-score, standardised then mapped through the logistic curve (`scaling.METHOD_Z`). Both keep every country on the same 0–1 scale.

## Five countries

| Country | full_minmax score | full_minmax rank | z score | z rank | Δ score |
| --- | --- | --- | --- | --- | --- |
| India | `0.38420000000000004` | 3 | `0.6181` | 3 | +0.2339 |
| Brazil | `0.2926` | 8 | `0.5457` | 8 | +0.2531 |
| Costa Rica | `0.2403` | 34 | `0.4501` | 52 | +0.2098 |
| United States of America | `0.6391` | 1 | `0.7742` | 1 | +0.1351 |
| Singapore | `0.3063` | 6 | `0.5555` | 6 | +0.2492 |

`Δ score` is `z - full_minmax`; it shows how much the 0–1 position moves
between methods. The rank columns are the published competition ranks
(1 = best, ties share the minimum).

## Rank agreement

Ranks are compared at each level. Per-indicator ranks are expected to agree (monotone transforms); aggregate ranks are measured, not assumed. Compared: **71** countries overall, **355** country×pillar pairs, **4166** country×indicator pairs.

| Level | Compared | Disagreements | Max abs delta | Share |
| --- | --- | --- | --- | --- |
| Overall CHIPS rank | 71 | 62 | 26.0 | 62 of 71 |
| Pillar ranks | 355 | 311 | 37.0 | 311 of 355 |
| Sub-pillar ranks | 980 | 744 | 58.0 | 744 of 980 |
| Indicator ranks | 4166 | 0 | 0 | — |

### Largest overall movements

| Country | ISO-3 | full_minmax rank | z rank | delta |
| --- | --- | --- | --- | --- |
| Australia | AUS | 51.0 | 25.0 | -26.0 |
| Hungary | HUN | 14.0 | 34.0 | +20.0 |
| Costa Rica | CRI | 34.0 | 52.0 | +18.0 |
| Israel | ISR | 36.0 | 18.0 | -18.0 |
| Saudi Arabia | SAU | 58.0 | 41.0 | -17.0 |
| Ukraine | UKR | 22.0 | 39.0 | +17.0 |

The full list of 62 movers is in `export-report.md`.

### Why composite ranks move

Within a single indicator the two scalings are monotone transforms of the same raw value, so their indicator ranks are identical (zero disagreements above). The composite CHIPS score is not a single transform: it is a weighted sum of per-indicator scores. Full-range min–max spreads each indicator linearly over its observed range, while z-score pushes values through the logistic curve, compressing both tails and pulling mid-pack countries toward 0.5. Weighted sums of two differently shaped curves therefore need not rank countries the same way.

This is engine behaviour, not an export artefact: the numbers here reproduce `SIDE_dashboard/core/rankings.py:composite_scaling_comparison` exactly (0 mismatches on all 71 overall ranks and 355 pillar ranks), and `SIDE_dashboard/tests/test_chips.py` asserts that composite ranks *can* differ between methods. Rank difference is therefore a finding for the site copy, not a bug to hide: the toggle changes the league table, not just the score column.

Pillar disagreements by pillar: CONNECT 62, HARNESS 64, INNOVATE 56, PROTECT 67, SUSTAINABILITY 62.

Indicator ranks are computed on the unrounded score matrix, which both methods transform monotonically. Of 4615 country×indicator rows per method, 4166 are ranked on both sides; the other 449 lack a raw value for that country and carry `rank: null` under both methods (the same rows in each).
