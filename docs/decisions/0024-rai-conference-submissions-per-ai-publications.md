# 0024 — RAI conference submissions per 1,000 AI publications

- **Date:** 2026-12-21
- **Status:** accepted
- **Scope:** `data/denominators.csv`, `data/SIDE 2027 - Relative.csv`,
  `scripts/build_denominators.py`, `scripts/build_relative_2027.py` and the 2027
  unit checks. Earlier editions are untouched.

## Context

In 2026 the Relative column "Responsible AI - Conference Submissions on RAI
Topics (Total)" was a copy of the Absolute count. Raw counts mostly reflect the
size of a country's AI research base, so the Relative sheet did not normalise
the indicator at all.

A country-level count of all AI scholarly publications is now available from
OWID/CSET (Country Activity Tracker, 2024, downloaded 2026-12-21). Dividing by
it puts countries on a comparable research-base footing.

## Decision

1. Add `AI_publications_2024` to `data/denominators.csv`, read from the
   OWID/CSET file and matched to SIDE countries by ISO-3 code (71/71).
2. Express the Relative indicator as **RAI conference submissions per 1,000 AI
   scholarly publications**: `count / AI_publications_2024 * 1000`. The US example
   is `669 / 50,810 * 1000 = 13.17`.
3. Rename the Relative header to "Responsible AI - Conference Submissions on RAI
   Topics (per 1,000 AI publications)" so it no longer reads like an absolute
   count. The loader maps the new header back to the canonical CHIPS key, and
   the Absolute column keeps the original "(Total)" header and raw values.
4. Accept the mixed vintages: the numerator is 2026 data carried forward from
   SIDE 2026, while the denominator is the latest available OWID/CSET year,
   2024. The numerator counts conference submissions on RAI topics, whereas the
   denominator covers journal articles, conference papers, working papers and
   preprints. The ratio is therefore a research-intensity proxy, not a same-year
   share. The denominator is English-only and under-covers Chinese research, per
   the source notes.

## Consequences

- 28 countries with a numerator get a ratio; all have a denominator. No
  country gains coverage.
- The 2026 back-test is skipped for this column because 2026 measured a raw
  total, not an intensity.
- Levels are not comparable with the 2026 Relative column, and small
  denominators make ratios noisy.
- Enforced by the RAI checks in `scripts/tests/test_2027_units.py` and the
  71/71 assertion in `build_denominators.py::load_ai_publications`.
