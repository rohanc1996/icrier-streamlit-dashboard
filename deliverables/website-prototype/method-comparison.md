# Scaling methods — score and rank comparison

Edition **2027 Absolute**, exported from the CHIPS
engine (`SIDE_dashboard/core/chips.py`) on 2026-12-28T11:39:20Z.

`full_minmax` = full-range min–max (`scaling.METHOD_FULL`); `z` = z-score, standardised then mapped through the logistic curve (`scaling.METHOD_Z`). Both keep every country on the same 0–1 scale.

## Five countries

| Country | full_minmax score | full_minmax rank | z score | z rank | Δ score |
| --- | --- | --- | --- | --- | --- |
| India | `0.3831` | 3 | `0.6223` | 3 | +0.2392 |
| Brazil | `0.2892` | 8 | `0.5471` | 8 | +0.2579 |
| Costa Rica | `0.2403` | 26 | `0.4501` | 52 | +0.2098 |
| United States of America | `0.6445000000000001` | 1 | `0.7785` | 1 | +0.1340 |
| Singapore | `0.3009` | 5 | `0.5543` | 6 | +0.2534 |

`Δ score` is `z - full_minmax`; it shows how much the 0–1 position moves
between methods. The rank columns are the published competition ranks
(1 = best, ties share the minimum).

## Rank agreement

Ranks are compared at each level. Per-indicator ranks are expected to agree (monotone transforms); aggregate ranks are measured, not assumed. Compared: **71** countries overall, **355** country×pillar pairs, **4236** country×indicator pairs.

| Level | Compared | Disagreements | Max abs delta | Share |
| --- | --- | --- | --- | --- |
| Overall CHIPS rank | 71 | 62 | 26.0 | 62 of 71 |
| Pillar ranks | 355 | 316 | 37.0 | 316 of 355 |
| Sub-pillar ranks | 980 | 749 | 58.0 | 749 of 980 |
| Indicator ranks | 4236 | 0 | 0 | — |

### Largest overall movements

| Country | ISO-3 | full_minmax rank | z rank | delta |
| --- | --- | --- | --- | --- |
| Australia | AUS | 50.0 | 24.0 | -26.0 |
| Costa Rica | CRI | 26.0 | 52.0 | +26.0 |
| Hungary | HUN | 17.0 | 35.0 | +18.0 |
| Israel | ISR | 34.0 | 17.0 | -17.0 |
| Saudi Arabia | SAU | 56.0 | 39.0 | -17.0 |
| Ukraine | UKR | 23.0 | 40.0 | +17.0 |

The full list of 62 movers is in `export-report.md`.

### Why composite ranks move

Within a single indicator the two scalings are monotone transforms of the same raw value, so their indicator ranks are identical (zero disagreements above). The composite CHIPS score is not a single transform: it is a weighted sum of per-indicator scores. Full-range min–max spreads each indicator linearly over its observed range, while z-score pushes values through the logistic curve, compressing both tails and pulling mid-pack countries toward 0.5. Weighted sums of two differently shaped curves therefore need not rank countries the same way.

This is engine behaviour, not an export artefact: the numbers here reproduce `SIDE_dashboard/core/rankings.py:composite_scaling_comparison` exactly (0 mismatches on all 71 overall ranks and 355 pillar ranks), and `SIDE_dashboard/tests/test_chips.py` asserts that composite ranks *can* differ between methods. Rank difference is therefore a finding for the site copy, not a bug to hide: the toggle changes the league table, not just the score column.

Pillar disagreements by pillar: CONNECT 62, HARNESS 64, INNOVATE 56, PROTECT 67, SUSTAINABILITY 67.

Indicator ranks are computed on the unrounded score matrix, which both methods transform monotonically. Of 4615 country×indicator rows per method, 4236 are ranked on both sides; the other 379 lack a raw value for that country and carry `rank: null` under both methods (the same rows in each).
