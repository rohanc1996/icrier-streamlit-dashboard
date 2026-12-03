# 2026 → 2027 AR/VR and Metaverse denominator bridge

The 2027 Relative series divides AR/VR and Metaverse revenue by **internet
users**; the frozen 2026 series divides by **smartphone users**
(`docs/decisions/0011`). The 2026 CSV is not restated, so this table carries the
comparison instead.

`bridge-2026-2027.csv` has one row per country:

| Column | Meaning |
| --- | --- |
| `Internet_users_2026`, `Smartphone_users_2026` | Counts from `SIDE 2026 - Absolute.csv` |
| `Smartphone_share_of_internet` | 2026 smartphone count ÷ 2026 internet count |
| `ARVR_2026_per_smartphone` | Published 2026 Relative value |
| `ARVR_2026_per_internet` | Same value with the smartphone count swapped for internet users (PPP and numerator held fixed) |
| `ARVR_2027_per_internet` | Published 2027 Relative value |
| `Metaverse_*` | Same three columns for Metaverse revenue |

Rebuild with:

```bash
./.venv/bin/python scripts/analysis/build_2027_denominator_bridge.py
```

Read 2026 only down a column, not across: the two 2026 columns differ by the
denominator alone. The 2026 → 2027 change mixes the denominator switch with
real revenue and PPP updates.
