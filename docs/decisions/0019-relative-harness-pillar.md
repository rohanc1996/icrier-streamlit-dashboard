# 0019 — Relative Harness pillar sheet, and the Harness corrections

- **Date:** 2026-12-08
- **Status:** accepted; AI Human Capital / Availability zones rows superseded by ADR 0023
- **Scope:** `data/2027 pillar-wise/SIDE 2027 Relative - Harness.csv` (new),
  `scripts/build_relative_pillar.py` (new),
  `data/2027 pillar-wise/SIDE 2027 Absolute - Harness.csv` (two `Year` cells),
  `data/2027 pillar-wise/indicator-remarks.csv`. No edition file changes.

## Context

The 2027 working sheets existed only for the Absolute edition: one sheet per
pillar, indicator rows by country columns. Connect gained a Relative sheet
(`SIDE 2027 Relative - Connect.csv`, commit `6367d65`) so the relative series can
be reviewed in the same layout. Harness had no such sheet, and the Harness
corrections were scattered across ADR 0009 (framework), 0012 (headers and units),
0014 (relative gaps) and 0018 (dataset-specific resolution).

## Decision

1. **Build the Relative Harness sheet** with a reusable builder,
   `scripts/build_relative_pillar.py --pillar Harness`. It resolves the CHIPS
   hierarchy against the Relative file's own columns (ADR 0018), copies values
   verbatim, and writes `#, Indicator, Year, Country, <71 countries>`. Rows are
   the 21 HARNESS leaves in absolute-sheet order, numbered sequentially 1–21.
   `--check` re-derives the sheet and compares it cell for cell.
2. **`Year` is composite**, as in the Connect sheet: the indicator's own data
   year from the absolute sheet, then its denominator vintage. Subscription and
   labour vintages vary by country, so those are stated as ranges.
3. **Fill the two missing absolute `Year` cells** — ICT Goods imports and
   exports — as 2025, the period in the Comtrade extract URL recorded in the
   exports row (`...&period=2025`).
4. **Record the relative remarks** beside the existing absolute ones. The
   sidecar gains a `Dataset` column (`Absolute` / `Relative`) because several
   relative labels match their absolute counterparts exactly; without it the
   `AI Human Capital` row is ambiguous. `remove_pillar_remarks.py` now merges
   rather than overwrites, so a re-run cannot delete relative remarks.

## The 21 rows

| # | Relative column | Year | Coverage |
|---|---|---|---|
| 1 | % of social media users aged 16+ using social media for work-related activities | 2026 | 51/71 |
| 2 | Percent of internet users using digital food delivery platforms | 2026; internet users: statista 2026, findex 2024 | 71/71 |
| 3 | Percent of internet users using digital health applications | 2026; internet users: statista 2026, findex 2024 | 71/71 |
| 4 | Percent of internet users using e-commerce users | 2026; internet users: statista 2026, findex 2024 | 71/71 |
| 5 | Consumer spend per internet user on mobile apps (USD PPP) | 2025; internet users: statista 2026, findex 2024; PPP 2024/2025 by country | 55/71 |
| 6 | Percent of internet users using video on demand users | 2026; internet users: statista 2026, findex 2024 | 71/71 |
| 7 | Online Services Index | 2026 | 71/71 |
| 8 | Fixed-broadband Internet traffic per subscriber (GB per year) | 2025; fixed subscriptions 2023-2025 by country | 53/71 |
| 9 | Mobile broadband internet traffic (GB per subscription per year) | 2025; mobile subscriptions 2024-2025 by country | 64/71 |
| 10 | Value of digital payment transactions (PPP$ adjusted) per internet user | 2026; internet users: statista 2026, findex 2024; PPP 2024/2025 by country | 71/71 |
| 11 | % of internet users who made or received a digital payment | 2026; internet users: statista 2026, findex 2024 | 71/71 |
| 12 | Digitally delivered services (imports, million USD) as percent of GDP | 2025; GDP 2025 | 71/71 |
| 13 | Total digitally delivered services (million USD) as percent of GDP USD | 2025; GDP 2025 | 71/71 |
| 14 | ICT Goods imports (% of GDP) | 2025; GDP 2025 | 62/71 |
| 15 | ICT Goods exports (% of GDP) | 2025; GDP 2025 | 62/71 |
| 16 | ICT sector employment (% of Total Labour force) | 2025; labour force 2021/2025 by country | 55/71 |
| 17 | Open Data Score | 2024 | 71/71 |
| 18 | Development: Open Source models score | 2025 | 68/71 |
| 19 | AI Human Capital | 2026 | 70/71 |
| 20 | AI Talent Pillar Score | 2025 | 68/71 |
| 21 | AI tech cycle trade exposure (% of GDP) | 2025 | 61/71 |

## Corrections carried by these sheets

**Absolute** (all previously decided; listed here so the pillar has one record):

- Online Services Index added; ICT Goods imports/exports replace the empty
  "Net exports" placeholder; net exports dropped as double counting; employment
  relabelled to ISIC information & communications (ADR 0009).
- Consumer spend stored in thousands USD, converted to millions on load;
  social-media, ICT Goods and digitally-delivered headers corrected (ADR 0012).
- `Year` added for ICT Goods (2025, from the Comtrade period).

**Relative**:

- Bases as in the table: population, internet users, GDP, labour force,
  subscriptions, or carried unchanged.
- Consumer spend: `thousands → millions` (`× 0.001`) then `× 1e6 / internet
  users × PPP` (ADR 0012).
- Social media is carried as a share of social-media users, not of 16–64
  internet users as in 2026 (ADR 0012, 0014).
- Row 13 keeps the legacy "Total digitally delivered services" label but carries
  **exports** (ADR 0018); row 12 is the new imports derivation (ADR 0014).
- AI Human Capital and tech-cycle exposure are copies of already-normalised
  Absolute series (ADR 0014). AI Human Capital was later dropped and
  Availability zones added as a leaf (ADR 0023); the relative sheet now carries
  the OECD share variant for Availability zones.

## Exclusions and open questions

- `Availability zones hosting high AI capability (Tier 1) GPUs` was a Harness
  input but **not a CHIPS leaf**; ADR 0023 makes it a scored 2027-only leaf
  (count in Absolute, OECD share in Relative) and adds it to the relative sheet.
- The remarks file carries an unresolved framework question: whether the
  Fintech indicators should move into Apps and platforms "only if the public
  sector wage indicator doesn't work". Not acted on here.

## Verification

- 21 rows × 71 countries = 1,491 cells, each identical to
  `SIDE 2027 - Relative.csv`; per-row coverage matches the Relative file.
- `--check` reproduces the written sheet.
- `build_2027_absolute.py` is a no-op after the year edits: it now keeps the
  file's own line ending and leaves a cell's existing representation alone when
  the value already agrees (`70.00` is not restyled to `70`).
- CHIPS scores are unchanged: the sheet is a view, not a build input.
- Auditing the years: the absolute sheet now has no undated Harness rows, and
  the audit's false "not recorded" for eight Harness rows (a lookup that skipped
  the ADR 0012 renames) is fixed.
