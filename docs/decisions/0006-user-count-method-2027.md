# 0006 — Internet- and smartphone-user counts for the 2027 edition

- **Date:** 2026-12-01
- **Status:** accepted
- **Supersedes:** the internet-user rule in
  `0004-internet-smartphone-denominators-2027.md` (the smartphone rule there is
  unchanged).

## Context

The 2027 Connect pillar needs a count of internet users and a count of
smartphone users. Neither has a 2026 observation from a single official source:

- ITU's internet series has 2025 data for only 33 of the 71 SIDE countries and
  2024 for the rest.
- The 2024 Global Findex wave reports a 2024 rate for 68 of 71 countries
  (Qatar, Rwanda and the UAE are not surveyed).
- Statista publishes 2026 counts for all 71.

The 2026 edition averaged the ITU and Findex **rates** and scaled by total
population. That is dimensionally inconsistent — ITU is a total-population rate
and Findex is an age-15+ rate — and inflated the Findex leg by
`population / population_15+`, on a median of 9% (up to 26.7% in Kenya).

## Decision

### Internet users

    Statista users = Statista 2026 count
    Findex users   = Findex 2024 rate (% age 15+) x UNDESA 2025 total population
    Internet users = average(Statista users, Findex users)

The Findex rate is applied to the **whole** population, not to the 15+
population the survey covers. This is deliberate: the team's assumption is that
internet-use prevalence holds for the full population, including under-15s.
No separate age adjustment is made.

Where the resulting average exceeds UNDESA population, it is **capped at the
population**: a country cannot have more internet users than people. This
currently affects Qatar, Saudi Arabia and the UAE (pre-cap shares 100.5%,
100.2% and 101.4%).

### Smartphone users

    Statista users = Statista 2026 count
    Findex users   = Findex 2024 smartphone rate (% age 15+) x UNDESA 15+ population (2026)
    Smartphone users = average(Statista users, Findex users)

Smartphone ownership is applied to the **15+** population only. This is the
deliberate asymmetry: under-15 smartphone ownership is negligible, so applying
the adult rate to the whole population would overstate users. Applying the
total-population base would also push smartphone users above internet users in
nine countries, which is not credible.

Both percentages are scaled with **UN DESA WPP 2024** population, the same
source used elsewhere in the report.

## Evidence

- On the 33 countries where ITU has 2025 internet data, the Statista 2026 count
  is within ±3pp of ITU for 28 of them (mean absolute difference 1.9pp). The
  old ITU–Findex average was 2.3pp off and 11.6pp low for India.
- With this method no smartphone average exceeds UNDESA population
  (maximum 97.0%, Denmark), and smartphone users are 44.6–95.7% of internet
  users — no country has more smartphone users than internet users.
- Three internet averages would have exceeded UNDESA 2025 population and are
  capped to it: Qatar (100.5%), Saudi Arabia (100.2%), UAE (101.4%). All three
  come from the Statista leg (Qatar and the UAE have no Findex value) and the
  overshoot was 0.2–1.4pp.

## Consequences

- `data/denominators.csv` renames `Internet_users_2025` to
  `Internet_users_avg_findex24_statista26` and `Smartphone_users_2025` to
  `Smartphone_users_avg_findex24_statista26`. Both are copied verbatim from
  `SIDE 2027 - Absolute.csv`, so the Absolute and Relative series cannot drift.
- `build_denominators.py` prints a `FLAG` line for any country whose internet
  count exceeds `Population_2025`; with the cap in place none should appear. The
  hard assertion stays at 102%, and `build_internet_users_csv.py` prints every
  cap it applies.
- The ITU–Findex rows in `itu-transposed.csv` are retained as provenance but no
  longer feed the 2027 internet series.
- Values are 2026 counts. The 2024–2026 editions are untouched.
