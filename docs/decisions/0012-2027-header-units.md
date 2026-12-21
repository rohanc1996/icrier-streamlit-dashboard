# 0012 — 2027 header-unit corrections

- **Date:** 2026-12-03
- **Status:** accepted
- **Scope:** `SIDE 2027 - Absolute.csv`, `SIDE 2027 - Relative.csv`, the 2027
  pillar source labels, and the 2027 builders. Frozen editions are untouched.

## Context

An audit of every numeric column in the 2027 Absolute and Relative files found
headers that did not describe their values. Most were unit mismatches (a header
claiming millions where the column held raw counts or thousands), but several
were missing units, denominator/percentage mismatches, or source-label errors
in the pillar files. A handful of columns are genuinely corrupted or
definitionally unresolved; those are deferred rather than relabelled.

The 2027 CSVs are allowed to diverge from 2024–2026 where those editions share
the same old labels. The dashboard's canonical keys and the CHIPS scores must
not change.

## Decision

1. **The header describes the value.** For columns whose values are correct and
   only the label is wrong, the 2027 header is corrected and the values are left
   alone.
2. **One unit conversion is applied on load.** `Consumer Spend on Mobile Apps`
   is stored in thousands of USD in the 2027 CSV and converted to the canonical
   millions by the loader (`× 0.001`). The relative per-user column is rebuilt
   from the canonical millions, so its values become USD per user rather than
   the previous 1000× figure.
3. **Canonical keys stay fixed.** `EDITION_ADJUSTMENTS["2027"]` and
   `RELATIVE_TO_CANONICAL` map every corrected 2027 header back to the existing
   canonical name. `chips_hierarchy.py`, `themes.py`, `views/*` and the CHIPS
   scores therefore continue to use the same keys.
4. **2027 only.** `data/SIDE 2024/2025/2026 - *.csv` are the published record and
   are not changed. Where those editions share the old labels, their CSVs keep
   them.
5. **Missing units are added** to the seven columns that had none.

## Absolute 2027 changes

| Current header | New header |
|---|---|
| `Mobile Cellular Subscriptions in millions (absolute numbers)` | `Mobile Cellular Subscriptions (absolute numbers)` |
| `Number of smartphone users (million)` | `Number of smartphone users (absolute numbers)` |
| `Number of internet users (16-64 years) using social media for work related activities` | `% of social media users aged 16+ using social media for work-related activities` |
| `Consumer Spend on Mobile Apps (millions USD)` | `Consumer Spend on Mobile Apps (thousands USD)` |
| `Number of users of digital health applications` | `Number of users of digital health applications (millions)` |
| `Number of e-commerce users` | `Number of e-commerce users (millions)` |
| `Number of video on demand users` | `Number of video on demand users (millions)` |
| `Digitally delivered services (imports)` | `Digitally delivered services (imports, million USD)` |
| `Digitally delivered services (exports)` | `Digitally delivered services (exports, million USD)` |
| `ICT Goods imports` | `ICT Goods imports (million USD)` |
| `ICT Goods exports` | `ICT Goods exports (million USD)` |

## Relative 2027 changes

| Current header | New header | Why |
|---|---|---|
| `Number of AI users` | `% of population using AI` | values are `absolute ÷ population × 100` |
| `Total AI Private Investment in Millions` | `AI private investment (% of GDP)` | values are `absolute ÷ GDP × 1e8` |
| `Consumer Spend per internet user on Mobile Apps (millions USD)  PPP per internet user` | `Consumer spend per internet user on mobile apps (USD PPP)` | values are USD per user |
| `% of population using the internet` | `Share of population using the internet` | stored as a fraction 0–1 |
| `% of population using smartphones users` | `Share of population using smartphones` | stored as a fraction 0–1 |
| `Newly Funded AI Companies` | `Newly Funded AI Companies per 1,000 LLCs` | values are `count ÷ (LLC count ÷ 1,000)` |
| `Number of Start-ups per limited liability company` | `Number of Start-ups per 1,000 LLCs` | same denominator convention; column is blank in 2027 |

The AI-investment row above is clarified further in ADR 0022: the 2026 Relative
file keeps the old `Total AI Private Investment in Millions` label but already
holds percent of GDP, and the dashboard now shows an edition-aware unit label.

## Newly Funded AI Companies provenance

- **Numerator:** Stanford HAI **2025 Global AI Vibrancy Ranking / Global AI
  Vibrancy Tool**, indicator “Newly Funded AI Companies” (Quid/NetBase count).
  The 2026 workbook records the source as
  `2025 Global AI Vibrancy Ranking -- 36 countries`; the Innovate pillar labels
  it `Vibrancy Index`.
- **Denominator:** the World Bank “Total number of firms” LLC series, expressed
  in thousands — the same denominator as `Number of Start-ups per limited
  liability company`.
- **Formula:** `relative = newly funded AI companies ÷ (LLC count ÷ 1,000)`,
  rounded to 2 decimal places. The value is therefore **per 1,000 LLCs**, not
  per single LLC.
- **Verification:** for the 32 countries with both values, back-solving
  `LLC = start-ups ÷ start-ups per LLC` reproduces the published relative value;
  the maximum difference is 0.005 and 97% are within 0.005.
- **2027 provenance:** carried forward from 2026 because the Vibrancy Index has
  no 2027 update (`data/reference/2027 - carried forward.csv`). The carried
  value uses the 2026 LLC series (latest available WB LLC year). Since ADR 0027
  that is the same convention as the 2027 `Number of Start-ups per 1,000 LLCs`
  denominator; the `Number of LLCs` column in
  `to get unicorns from - relative.csv` was corrected from its earliest-year
  values to the latest-year values.

## Pillar source-label fixes

These are metadata fixes in `data/2027 pillar-wise/`; the consolidated headers
were already correct.

| File | Current source label | New source label |
|---|---|---|
| `SIDE 2027 Absolute - Harness.csv` | `Value of digital transactions in billion dollars` | `Value of digital transactions in million dollars` |
| `SIDE 2027 Absolute - Protect.csv` | `Cybersecurity Revenue in billion USD` | `Cybersecurity Revenue in million USD` |
| `SIDE 2027 Absolute - Innovate.csv` | `Metaverse Revenues in bn $` | `Metaverse Revenues in mn $` |

## Implementation

- `scripts/build_2027_absolute.py` applies a `HEADER_FIXES` map to the output
  header and to every mapped target, so regeneration is idempotent.
- `scripts/build_relative_2027.py` extends `RENAMES` with the relative
  corrections; `build_gdp_2027.py` uses the corrected digitally-delivered
  exports header.
- `scripts/analysis/carry_forward_2027.py` writes the carried `Newly Funded AI
  Companies` value to the renamed column.
- `scripts/build_denominators.py`, `scripts/analysis/build_2027_denominator_bridge.py`
  and `scripts/analysis/reconcile_subscriptions.py` use the corrected
  mobile/smartphone headers.
- `SIDE_dashboard/core/loader.py` adds the 2027 aliases and unit-neutral
  friendly names. Edition adjustments are now only applied when their source
  header is actually present, which prevents a canonical relative column being
  rescaled a second time.
- `scripts/analysis/audit_2027_units.py` and
  `scripts/tests/test_2027_units.py` provide the audit and regression checks.

## Verification

- `scripts/tests/test_2027_units.py`: 50/50 checks pass.
- `scripts/tests/frozen_years.py`: all frozen editions unchanged.
- `scripts/tests/test_gdp_reference.py`: 18/18 pass.
- `SIDE_dashboard/tests/test_chips.py`: the only failure is the pre-existing
  unresolved `Data-centre water-stress exposure (0-100)` framework entry (the
  column is absent from the consolidated CSV on `HEAD` too). No new failure.
- 2027 CHIPS overall and pillar scores are byte-identical before/after under
  both `full` and `z` scaling, for both Absolute and Relative.

## Deferred

- `Number of Secure servers` and `Number of Secure servers per internet user` —
  the 2026/2027 series is corrupted (US 23.1bn vs the 2024/2025 series and World
  Bank benchmarks). Separate task.
- `Total funding till date … (Millions of USD)` — magnitude needs a Tracxn
  check.
- Hungary `Users of Digital Payments (in millions) = 464.0` — makes the relative
  `% of internet users who made or received a digital payment` 5315%. Data-point
  error, not a header.
- `Data-centre water-stress exposure (0-100)` is in the 2027 framework but
  absent from the consolidated CSV; pre-existing.
