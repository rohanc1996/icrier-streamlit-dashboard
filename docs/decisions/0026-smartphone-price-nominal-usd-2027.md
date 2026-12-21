# 0026 — Cheapest smartphone price in nominal USD, 2027

- **Date:** 2026-12-21
- **Status:** accepted

## Context

The 2027 Absolute column `Price of cheapest smartphone (PPP$)` was carried
forward from the 2026 edition as a PPP-dollar series. The raw source,
`data/2027 individual indicators/gdip-smartphone-transposed.csv`, publishes the
cheapest smartphone price in **nominal USD** (`Cheapest smartphone price (USD)`);
GDIP does not publish PPP-dollar device prices.

The 2027 PPP$ series did not reconcile exactly with
`GDIP USD × PPP_factor_2025` (India: 281 vs 68.28 × 4.34 ≈ 296; Argentina: 244
vs 153.62 × 2.19 ≈ 336). Retaining it would have kept an undocumented PPP
conversion in the absolute measure.

## Decision

1. For the 2027 Absolute edition, use GDIP's raw nominal USD price directly in
   `Price of cheapest smartphone (USD)` (the published header no longer says
   PPP$). Values are not carried forward from 2026.
2. Recompute the 2027 Relative indicator
   `Price of cheapest smartphone (% of GNI per capita)` as
   `price_USD × 12 ÷ GNI_pc_USD`, using nominal GNI per capita (`GNI_pc_USD`)
   instead of the PPP GNI series. No PPP conversion is applied to either leg.
3. Keep the other three CONNECT affordability prices on their existing PPP
   basis; this change is specific to the smartphone indicator.
4. The loader aliases the 2027 USD header to the canonical framework key
   `Price of cheapest smartphone (PPP$)` so the CHIPS hierarchy and frozen
   2024–2026 editions still resolve to the same leaf. The dashboard overrides
   the 2027 reader-facing label to `Cheapest smartphone price (USD)`.
5. The CHIPS friendly indicator name becomes the neutral
   `Price of cheapest smartphone`; it no longer claims a PPP unit for every
   edition.

## Consequences

- 2027 smartphone prices change from PPP$ to nominal USD; 64/71 countries have a
  value (same seven missing as GDIP: Austria, Ethiopia, Ghana, Indonesia,
  Malaysia, Nigeria, Pakistan).
- Relative affordability values change because both the price and GNI legs are
  now nominal, matching GDIP's published USD price.
- The 2027 column is no longer listed in
  `data/reference/2027 - carried forward.csv`.
- The 2024–2026 published files are untouched.
