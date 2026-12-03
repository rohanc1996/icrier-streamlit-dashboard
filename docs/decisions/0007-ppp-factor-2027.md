# 0007 — PPP factor for the 2027 Relative series

- **Date:** 2026-12-01
- **Status:** accepted

## Context

Seven 2027 Relative columns are labelled **"PPP$ adjusted"**: mobile-app spend,
digital-payment value, IoT revenue, DeFi revenue and cybersecurity revenue (per
internet user), plus AR/VR and Metaverse revenue (per internet user since 0011;
per smartphone user in the 2026 file). Robotics
is not labelled that way but behaves identically. Each converts a current-US$
value to international dollars before dividing by its user count.

Without that conversion the columns cannot be built. `data/denominators.csv`
carried no PPP series.

The conversion is **not** the PPP conversion factor on its own. Back-solving the
2026 Relative file gives `official exchange rate / PPP conversion factor`
(`PA.NUS.FCRF / PA.NUS.PPP`):

| Country | Factor implied by 2026 file | `FCRF/PPP` 2025 |
|---|---:|---:|
| United States | 1.000 | 1.000 |
| India | 4.30 | 4.34 |
| Brazil | 2.19 | 2.19 |
| Nigeria | 7.89 | 7.79 |
| Egypt | 6.75 | 6.49 |
| Austria | 1.27 | 1.22 |

Across all 71 countries the median error is **1.84%** (p90 5.25%) with 2025
values; 2024 gives 4.0% and 2023 gives 5.7%, which identifies the vintage.

End-to-end, `absolute × 1e6 ÷ user count × factor` reproduces the 2026
PPP-adjusted columns at 1.7–2.0% median error (DeFi 4.7%); the USA matches to
0.0002%.

## Decision

1. Two new reference snapshots, in the same WDI-wide layout as the existing
   extracts: `data/reference/WB PPP conversion factor by year.csv`
   (`PA.NUS.PPP`) and `data/reference/WB official exchange rate by year.csv`
   (`PA.NUS.FCRF`), 1960–2025, `Last Updated Date` 2026-11-11.
2. `scripts/data_sources/world_bank/fetch_ppp.py` fetches and writes them,
   caching the raw JSON under `scripts/data_sources/world_bank/cache/` so a
   rebuild works offline. The World Bank API is behind Cloudflare and rate-limits
   plain clients; the fetch sends a User-Agent and retries with backoff.
3. `build_denominators.py` adds `PPP_factor_2025` = `FCRF / PPP` and
   `PPP_factor_source_year`. 2025 is preferred for each leg, falling back to the
   latest observation.
4. Validation: 71/71 non-blank, factor within 0.5–15; exactly three carry-backs.

## Consequences

- Seven relative columns gain their multiplier; Robotics uses the same factor
  but keeps a renamed header (see 0008).
- The factor range is 0.893 (Switzerland) to 7.786 (Nigeria). Using `PA.NUS.PPP`
  alone would understate the adjustment by 2–8×.
- Three countries use a 2024 leg: Ethiopia and Viet Nam (exchange rate), the UAE
  (PPP factor). `PPP_factor_source_year` records it.
- The World Bank revises PPP factors; the snapshot is dated so a later edition
  can tell which vintage it used.
