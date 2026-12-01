# 0008 — Building the 2027 Relative series

- **Date:** 2026-12-01
- **Status:** accepted

## Context

`data/SIDE 2027 - Relative.csv` had three populated columns and 63 blank ones.
The denominator table (0001–0005, 0007) and the user-count method (0006) now
support a well-defined subset of the 2026 column set.

`scripts/build_relative_2027.py` fills **42 columns**, taking the file to
**45 of 66** populated indicators:

- 42 computed from `SIDE 2027 - Absolute.csv` and `denominators.csv`;
- 3 built elsewhere and asserted non-empty before the run: `Total digitally
  delivered services` (build_gdp_2027.py), `NCSI Index Score` and `% of
  availability zones` (build_2027_oecd_compute.py).

## Recipes

| Group | Recipe |
|---|---|
| Prices (4) | `price × 1200 ÷ (GNI_pc × PPP_factor)`; smartphone `× 12` |
| Population shares (5) | `x ÷ Population_2025`, scaled |
| Internet-user shares (5) | `x ÷ Internet_users_avg_findex24_statista26` |
| Smartphone-user shares (2) | `x ÷ Smartphone_users_avg_findex24_statista26 × 1e6 × PPP` |
| Traffic (2) | `EB × 1e9 ÷ subscription count` (annual) |
| GDP shares (2) | `x × 1e6 ÷ GDP_2025` |
| Labour force (1) | `thousands ÷ Labour_force_2025 × 100` |
| Start-ups (1) | `funding ÷ Startups_tracxn` |
| PPP per user (5) + Robotics | `x × 1e6 ÷ user × PPP_factor` |
| Scores copied (15) | verbatim from Absolute |

### Three recipes the headers understate

- **Robotics** is USD PPP per internet user, not raw million USD. The implied
  country factor matches `FCRF/PPP` to ~1%, and the US/Austria/India/Nigeria
  ordering is impossible for a raw total. Copying raw would move 24 of 69
  countries by more than 20 points on a 0–100 scale (China 100 → 13,
  Netherlands 10 → 100).
- **Email leaks** is per 1000 internet users (implied factor 1000.0 ± 0.2%
  across all 71). Copying raw would move 7 of 71 countries by more than 20
  points (US 100 → 66, France 28 → 100).
- **Traffic** divides an annual EB total by a subscription count. The 2026
  column medians 3,309 GB per fixed subscription, ~12× a monthly figure, which
  fixes the period as annual.

All four are renamed in the 2027 file, and the loader maps the new headers back
to the same canonical indicators.

### Scale conventions copied from 2026

The published file mixes conventions, and the 2027 build matches it:

- internet- and smartphone-user shares are stored as a **fraction** (0–1), not a
  percentage, despite the "%" in the header;
- LTE coverage and AI users are **percent**;
- mobile subscriptions are **per 100 population**.

## Quality

- Computed values carry **6 significant figures**, not the 2026 file's 2 dp. The
  two-decimal rounding made the ransomware-attack column near-degenerate in the
  2026 re-analysis; score rounding still follows the published method.
- Idempotent: a second run produces a byte-identical file.
- Exactly the 42 spec columns change; `BLOC`, the 12 `Unnamed` columns and the 3
  externally built columns are byte-identical to before.
- `--dry-run` prints a 2026 back-test. Most columns reconcile within 2%; the
  known breaks are documented below.

## Known level breaks against 2026

| Column | 2026 back-test | Cause |
|---|---:|---|
| Total funding per startup | 22% | 2027 Tracxn counts are larger (0002) |
| % of population using smartphones | 18.5% | 2026 used a different penetration series |
| Mobile traffic per subscription | 17.9% | 2026 column does not reconcile with any subscription count |
| Prices | 9–13% | 1-dp rounding and the 2024→2025 income update |
| AR/VR, Metaverse | 7% | smartphone denominator differs, as above |
| Internet-user shares | 0.8–2% | method change in 0006 (median +2%, up to 12%) |
| Email leaks, Robotics | 2–4% | Absolute numerator was revised for 2027 |

These are vintage or definition changes, not arithmetic errors, and are left
unadjusted so the 2027 file is internally consistent.

## Consequences

- 21 indicators remain blank: 2 need a missing denominator (16–64 internet
  users; an LLC count), 7 need both a denominator and a numerator, and 12 have
  an empty 2027 Absolute numerator.
- The 2026 Relative file is untouched.
- 2027 is still not enabled in the web pipeline (`pipeline/export_editions.py`);
  that switch remains a separate decision.
