# Findex 2024 smartphone leg — sensitivity of the 2027 Absolute scores

Which Findex 2024 column, and which population base, should turn the survey rate
into a smartphone-user count? This folder holds the four-way comparison, scored
through the published CHIPS hierarchy on the **Absolute** dataset.

`SIDE 2027 - Absolute.csv` is not modified. The script rebuilds the canonical
`Number of smartphone users` column in memory for each variant, leaves every
other indicator untouched, and runs the normal CHIPS aggregation. Because all
71 countries have a value in every variant, no score move below can come from
missing-data reweighting — it is the value.

Run:

```bash
./.venv/bin/python scripts/analysis/smartphone_findex_sensitivity.py
```

## Variants

Each Findex leg is averaged with the Statista 2026 count, using the published
missing-data rules (no shared-use answer = 0; Qatar, Rwanda and the UAE have no
Findex answer and use Statista only; Uzbekistan has no Statista count and uses
Findex only).

| ID | Findex 2024 measure | Applied to | Users, median change vs A |
|---|---|---|---|
| **A** (baseline, published 2027) | Shared use + main phone | UNDESA **15+**, 2026 | — |
| **B** | Shared use + main phone | UNDESA **total**, 2026 | +9.4% |
| **C** | Main phone only | UNDESA **15+**, 2026 | 0.0% (43 countries unchanged) |
| **D** | Main phone only | UNDESA **total**, 2026 | +9.1% |

"Shared use" = phone used was a smartphone (it may be shared with others);
"main phone" = the respondent's main mobile phone is a smartphone.

A reproduces the published column to **0.49 persons** (the file is rounded to
whole people), and its CHIPS scores match the dashboard to 1e-16. The baseline
is therefore the published method, not a re-implementation.

## Headline result

**The choice matters for the indicator, modestly for the Access sub-pillar, and
is inside rounding noise for the pillar and CHIPS.** The smartphone leaf carries
1.56% of the CHIPS weight (25% of Access, 25% of CONNECT, 25% of CHIPS), so even
its largest indicator moves cannot travel far.

Z-score scaling (dashboard default), movement versus A:

| Comparison | Indicator | Access | CONNECT | CHIPS |
|---|---|---|---|---|
| **B** shared use + main phone / total | 39 rank moves (max 6), ≤1.17 pts | 20 (max 3), ≤0.30 pts | 3 (max 1), ≤0.08 pts | 2 (max 1), ≤0.02 pts |
| **C** main phone only / 15+ | 14 (max 3), ≤0.55 pts | 3 (max 1), ≤0.13 pts | 1 (max 1), ≤0.03 pts | 0, ≤0.01 pts |
| **D** main phone only / total | 35 (max 3), ≤1.37 pts | 16 (max 3), ≤0.35 pts | 2 (max 1), ≤0.09 pts | 3 (max 1), ≤0.03 pts |

Full-range min-max gives the same picture with larger indicator moves (B ≤2.12,
C ≤4.58, D ≤3.45 points) and the same near-flat top: at most 4 CHIPS rank moves,
≤0.05 points.

The CHIPS moves are single-place swaps among countries already tied to 2 dp:
Nigeria (−1) and Peru (+1) under B; Chile (+1), Nigeria (−1), Peru (+1) under D;
none under C. No country moves more than one CHIPS place in any variant or
method.

At the published indicator precision (0.1 on 0–100) the leaf still changes for
many countries even when ranks do not: 62/71 under B, 28/71 under C and 65/71
under D (z-score). That is the level at which the choice is visible in the
tables.

Why the two comparisons behave so differently: B and D raise every Findex-based
country by roughly the inverse of its under-15 share (median +9%, up to +46% in
Uzbekistan, whose count has no Statista leg), while C only lowers the 28
countries where the shared-use question was asked (0 to −10.2%). In a raw-count indicator
the z-score is dominated by China and India, so most rank movement happens among
small and mid-sized countries.

## Flags

**Users above internet users.** The total-population base lifts the Findex leg
above the country's internet-user count in 9 countries under B and 6 under D.
Per `docs/decisions/0006`, this is exactly why the published method uses 15+.

- B: China, Ethiopia, India, Indonesia, Japan, Malaysia, Morocco, Pakistan, Viet Nam
- D: China, Ethiopia, Indonesia, Japan, Pakistan, Viet Nam

**No cap is applied.** These are reported in `variants_users.csv`
(`*_users_gt_internet`) and nowhere corrected. No variant puts smartphone users
above total population.

**Coverage.** Shared-use data exist for 28 of 71 countries, all lower/middle
income, so C is a 28-country adjustment and is confounded with income. The 43
countries without it are identical in A and C. Qatar, Rwanda and the UAE have no
Findex data, so A–D are identical there; Uzbekistan has no Statista count, so its
four variants move with the population base alone.

**Share-of-15+ above 100%.** In the baseline, UAE smartphone users are 113% of
the 15+ population because the Statista leg alone (11.0m) exceeds the 15+
population (9.7m). This is pre-existing and comes from the Statista count; the
published Relative column divides by total population and shows 97%. It does not
affect the Absolute scores, which use counts.

## What this does not cover

- **Relative dataset.** Scoring the Relative file (`share of population using
  smartphones`, count ÷ `Population_2025`) is deliberately out of scope here. An
  exploratory run showed the Relative indicators are far more sensitive to the
  population base (up to ~22 indicator ranks, ~9 Access ranks, ~3 CONNECT and
  ~2 CHIPS ranks) because shares are not dominated by China/India. Say the word
  if that pass should be added.
- **No method change.** These are sensitivity results, not a recommendation. If
  the team wants to revisit 15+ versus total, that is a new ADR.
- **Shared use + main phone is additive by assumption.** The two Findex
  questions are not disjoint: a smartphone owner can also use a shared
  smartphone, so the combined column can double count. "Shared use" answers
  "phone used was a smartphone"; "main phone" answers "main mobile phone is a
  smartphone". Variant C is the strictly-ownership reading; A/B are the
  inclusive reading.

## Files

| File | Contents |
|---|---|
| `variants_users.csv` | per country: Statista, both Findex measures, both populations, four counts, shares of 15+/total, overshoot flags |
| `scores_absolute_z.csv` | per country × variant: value, score and rank at indicator, Access, CONNECT and CHIPS (z-score) |
| `scores_absolute_full.csv` | same, full-range min-max |
| `deltas_absolute_z.csv` | B/C/D minus A, score points and rank places, z-score |
| `deltas_absolute_full.csv` | same, full-range min-max |
| `summary.csv` | movement per comparison × level × method, incl. indicator rounding changes and overshoot counts |
| `top_movers.csv` | ten largest indicator and Access movers per comparison and method |

Ranks use the published convention: the 0–100 score is rounded to 2 dp before
ranking within the level.

Source fields: Findex 2024 `con5a` ("phone used was a smartphone", shared use)
and `con9a` ("main mobile phone is a smartphone"), cached in
`scripts/data_sources/world_bank/cache/findex_smartphone_2024.json`.
