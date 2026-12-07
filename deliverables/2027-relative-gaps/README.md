# 2027 Relative gaps — bridge

`bridge-2026-2027.csv` shows, for every SIDE country, the published 2026
Relative value, that value recomputed with the 2027 recipe (drones only), and
the 2027 value. It accompanies `docs/decisions/0014-relative-2027-gaps.md`.

| Column | Meaning |
|---|---|
| `published_2026` | Value in `data/SIDE 2026 - Relative.csv` (frozen) |
| `derived_2026_2027_recipe` | 2026 Absolute series run through the 2027 recipe; blank where the base changed |
| `value_2027` | Value now in `data/SIDE 2027 - Relative.csv` |

Two things to read carefully:

- **Drones.** The 2026 column is per capita of a numerator that does not match
  the Absolute file's, so the derived 2026 column differs in level while
  tracking it in rank (rho 0.96). Compare 2027 with `derived_2026`, not with
  `published_2026`, when asking whether a country moved.
- **Social media for work.** The 2026 column is a share of internet users aged
  16-64; the 2027 column is a share of social-media users aged 16+ (ADR 0012).
  No common denominator exists in the repo, so `derived_2026_2027_recipe` is
  blank and the two years should not be differenced.

Regenerate with:

```bash
./.venv/bin/python scripts/analysis/build_relative_gap_bridge.py
```
