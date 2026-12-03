# 0011 — Internet-user denominator for AR/VR and Metaverse revenue in 2027

- **Date:** 2026-12-03
- **Status:** accepted

## Context

The 2026 Relative series divides AR/VR revenue and Metaverse revenue by
`Number of smartphone users`. Those were the only two user-normalised
technology-revenue columns on a smartphone base: consumer IoT, DeFi, Robotics,
cybersecurity, app spend and digital-payment value already divide by internet
users (0004, 0007).

That split is hard to defend. AR/VR and metaverse services are not
smartphone-only — headsets, PCs and consoles are part of the addressable
market — so smartphone users is a narrow, device-specific base. It also makes
the 2027 Relative file mix two user populations for otherwise comparable
indicators. Both counts now exist for all 71 countries and come from the same
Statista/Findex method (0006), so the switch needs no new source.

## Decision

1. In the **2027 Relative series only**, AR/VR and Metaverse revenue divide by
   `Internet_users_avg_findex24_statista26`, not the smartphone count:
   `revenue × 1e6 ÷ internet users × PPP_factor_2025`.
2. The two headers are renamed from `… per smartphone user` to
   `… per internet user`. `build_relative_2027.py` records the old → new
   mapping so the build stays idempotent, and `core/loader.py` maps both the
   2026 and 2027 headers to the same canonical indicator.
3. `data/SIDE 2024`, `2025` and `2026` are **not** restated; their published
   smartphone-base values stand. The smartphone count stays in
   `data/denominators.csv` because the "share of population using smartphones"
   indicator and its validation still use it.
4. No bridging/restated 2026 column is added to the frozen CSVs. A side-by-side
   bridge is kept in `deliverables/2027-internet-denominator/` for readers.

## Consequences

- Every 2027 value falls, because smartphone users are 45–97% of internet users
  (median 86%): the AR/VR median drops 21.18 → 17.15 PPP$, Metaverse 63.73 →
  53.83 PPP$. This is a denominator change, not a revenue decline.
- Within-indicator ordering is largely preserved (rank correlation 0.98) but
  not identical: UK falls 13 places on AR/VR, Korea gains 6; Saudi Arabia and
  Chile fall 9 on Metaverse. The ratio varies by country, so ranks move.
- CHIPS impact is small because each indicator is rescaled cross-sectionally:
  max 0.92 points on the 0–100 scale, 9 of 71 overall ranks change (max 2
  places) under z-score; 23 of 71 (max 3 places) under full min-max. The
  INNOVATE pillar moves up to 3.25 points (Chile, −3.25).
- **Level break vs 2026:** rebuilding the 2026 series on its own internet-user
  counts moves those values by a median 15.8% (p90 43.1%; Rwanda's smartphone
  count is only 24% of its internet users). The 2027 build's 2026 back-test
  error for these two columns rises from ~7% to ~18% because the back-test uses
  the 2025 denominator table. Cross-edition levels are therefore not
  comparable, consistent with the pipeline's existing "relative position within
  a year" caveat.
- Enforced in `scripts/build_relative_2027.py` (Spec denominator `"iu"` and
  the `RENAMES` entries) and `SIDE_dashboard/core/loader.py`
  (`RELATIVE_TO_CANONICAL`).
