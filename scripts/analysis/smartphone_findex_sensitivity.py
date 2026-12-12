#!/usr/bin/env python3
"""Sensitivity of the SIDE 2027 smartphone indicator to the Findex 2024 leg.

Four variants of the Findex leg are averaged with the Statista 2026 count and
scored through the published CHIPS hierarchy on the **Absolute** dataset:

    A  shared use + main phone    x  UNDESA 15+ population, 2026
    B  shared use + main phone    x  UNDESA total population, 2026
    C  main phone only            x  UNDESA 15+ population, 2026
    D  main phone only            x  UNDESA total population, 2026

"Shared use" is the Findex question "phone used was a smartphone" (a phone the
respondent may share); "main phone" is "main mobile phone is a smartphone".
Their source field names are recorded once in ``load_inputs``.

A is the published 2027 method (``docs/decisions/0006``) and is the baseline.
Everything else in the 2027 Absolute file is held fixed: only the canonical
``Number of smartphone users (million)`` column is replaced on a copy, so any
score move is the value, never a change in coverage or reweighting.

No cap is applied. Total-population variants can put smartphone users above
internet users (9 countries for B, 6 for D); those countries are flagged in
``variants_users.csv`` and the README, not corrected.

Outputs (all under ``deliverables/smartphone-findex-base/``):

    variants_users.csv        per country: inputs, four counts, shares, flags
    scores_absolute_z.csv     scores/ranks at every level, z-score scaling
    scores_absolute_full.csv  same, full-range min-max
    deltas_absolute_z.csv     B/C/D minus A, z-score
    deltas_absolute_full.csv  B/C/D minus A, full-range min-max
    summary.csv               rank/score movement per comparison and level
    top_movers.csv            largest indicator and Access movers

Run:  ./.venv/bin/python scripts/analysis/smartphone_findex_sensitivity.py
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))
sys.path.insert(0, str(ROOT / "scripts" / "data_sources" / "itu"))

from core import chips, chips_hierarchy as H, loader  # noqa: E402
from fetch_undes import ISO3  # noqa: E402

ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
STATISTA = (
    ROOT
    / "data"
    / "2027 individual indicators"
    / "statista_2026 Smartphone Users by Country.csv"
)
FINDEX_CACHE = (
    ROOT
    / "scripts"
    / "data_sources"
    / "world_bank"
    / "cache"
    / "findex_smartphone_2024.json"
)
POP15_CACHE = (
    ROOT
    / "scripts"
    / "data_sources"
    / "undesa"
    / "cache"
    / "undes_population_15plus_2026.json"
)
POP_TOTAL_CACHE = (
    ROOT / "scripts" / "data_sources" / "itu" / "cache" / "undes_population.json"
)
OUT = ROOT / "deliverables" / "smartphone-findex-base"

SMARTPHONE_COLUMN = "Number of smartphone users (million)"
INTERNET_COLUMN = "Number of Internet Users (absolute numbers)"
BASE = "A_comb_15plus"

# (id, include shared use, population key)
VARIANTS = [
    ("A_comb_15plus", True, "15plus"),
    ("B_comb_total", True, "total"),
    ("C_main_15plus", False, "15plus"),
    ("D_main_total", False, "total"),
]
COMPARISONS = [
    ("B_comb_total", "B: shared use + main phone / total vs A"),
    ("C_main_15plus", "C: main phone only / 15+ vs A"),
    ("D_main_total", "D: main phone only / total vs A"),
]
LEVELS = ["indicator", "access", "connect", "chips"]
METHODS = [("z", "z-score"), ("full", "full min-max")]


def load_statista() -> dict[str, float | None]:
    """Statista 2026 smartphone users in millions, keyed by SIDE country."""
    df = pd.read_csv(STATISTA).iloc[:71]
    df["Users (millions)"] = pd.to_numeric(
        df["Users (millions)"]
        .astype(str)
        .str.replace(",", "")
        .replace({" —": pd.NA, "—": pd.NA}),
        errors="coerce",
    )
    return dict(zip(df["Country"], df["Users (millions)"]))


def load_populations() -> tuple[dict[str, float], dict[str, float]]:
    pop15 = json.loads(POP15_CACHE.read_text(encoding="utf-8"))["values"]
    wide = json.loads(POP_TOTAL_CACHE.read_text(encoding="utf-8"))
    pop_total = {iso: float(years["2026"]) for iso, years in wide.items()}
    return pop15, pop_total


@dataclass(frozen=True)
class Inputs:
    countries: list[str]
    statista: dict[str, float | None]
    shared: dict[str, float]
    main: dict[str, float]
    pop15: dict[str, float]
    pop_total: dict[str, float]
    internet: dict[str, float]


def load_inputs(data) -> Inputs:
    findex = json.loads(FINDEX_CACHE.read_text(encoding="utf-8"))["values"]
    pop15, pop_total = load_populations()
    internet_raw = pd.read_csv(ABSOLUTE, dtype=str, keep_default_na=False)
    internet = dict(
        zip(
            internet_raw["Country"].str.strip(),
            pd.to_numeric(
                internet_raw[INTERNET_COLUMN].str.replace(",", ""), errors="coerce"
            ),
        )
    )
    return Inputs(
        countries=list(data.country_list),
        statista=load_statista(),
        # Findex 2024 source fields: con5a = phone used was a smartphone
        # (shared use), con9a = main mobile phone is a smartphone.
        shared=findex["con5a"],
        main=findex["con9a"],
        pop15=pop15,
        pop_total=pop_total,
        internet=internet,
    )


def variant_counts(inputs: Inputs) -> dict[str, dict[str, float | None]]:
    """Build the four user counts, one dict of ``country -> count`` per variant."""
    out: dict[str, dict[str, float | None]] = {}
    for name, include_shared, pop_key in VARIANTS:
        pop = inputs.pop15 if pop_key == "15plus" else inputs.pop_total
        counts: dict[str, float | None] = {}
        for country in inputs.countries:
            iso = ISO3[country]
            findex_leg: float | None = None
            if iso in inputs.main:
                rate = inputs.main[iso]
                if include_shared:
                    rate += inputs.shared.get(iso, 0.0)
                findex_leg = rate / 100.0 * pop[iso]
            statista = inputs.statista.get(country)
            statista = None if statista is None or pd.isna(statista) else statista * 1e6
            legs = [v for v in (statista, findex_leg) if v is not None]
            counts[country] = sum(legs) / len(legs) if legs else None
        out[name] = counts
    return out


def score_variant(data, counts: dict[str, float | None], pillars, method: str):
    """Return ``{country: {level: (score, rank)}}`` plus the raw indicator value."""
    frame = data.numeric_df.copy()
    frame[SMARTPHONE_COLUMN] = frame["Country"].map(counts)
    proxy = _ProxyData(frame, data.country_list, data.higher_is_better)
    score_df = chips.score_matrix(proxy, pillars, method)
    leaf_name = next(
        leaf.name
        for leaf in H.all_leaves(pillars)
        if leaf.column == SMARTPHONE_COLUMN
    )
    indicator = score_df.set_index("Country")[leaf_name]
    values = frame.set_index("Country")[SMARTPHONE_COLUMN]

    raw: dict[str, dict[str, float | None]] = {}
    for country in data.country_list:
        res = chips.aggregate_country(
            proxy, country, pillars=pillars, score_df=score_df
        )
        connect = next(p for p in res.pillars if p.name == "CONNECT")
        access = next(sp for sp in connect.children if sp.name == "Access")
        raw[country] = {
            "indicator": indicator.get(country),
            "access": access.score,
            "connect": connect.score,
            "chips": res.chips.score,
        }

    ranked: dict[str, dict[str, tuple[float | None, float | None]]] = {}
    for level in LEVELS:
        series = pd.Series({c: raw[c][level] for c in data.country_list}, dtype=float)
        # Published convention: round the 0-100 score to 2 dp before ranking.
        ranks = (series * 100).round(2).rank(ascending=False, method="min")
        ranked[level] = {
            c: (series[c], ranks[c]) for c in data.country_list
        }
    return ranked, values


class _ProxyData:
    """Minimal stand-in for ``loader.AppData`` carrying only what chips needs."""

    def __init__(self, numeric_df: pd.DataFrame, country_list, higher_is_better):
        self.numeric_df = numeric_df
        self.country_list = country_list
        self.higher_is_better = higher_is_better


def fmt_count(value: float | None) -> str:
    return "" if value is None or pd.isna(value) else f"{value:.1f}"


def fmt_share(value: float | None) -> str:
    return "" if value is None or pd.isna(value) else f"{value:.6f}"


def write_variants(
    inputs: Inputs, counts: dict[str, dict[str, float | None]]
) -> pd.DataFrame:
    rows = []
    for country in inputs.countries:
        iso = ISO3[country]
        statista = inputs.statista.get(country)
        statista_users = (
            None if statista is None or pd.isna(statista) else statista * 1e6
        )
        row = {
            "Country": country,
            "ISO3": iso,
            "Statista_users_2026": fmt_count(statista_users),
            "Findex_shared_use_pct_15plus": (
                "" if iso not in inputs.shared else f"{inputs.shared[iso]:.4f}"
            ),
            "Findex_main_phone_pct_15plus": (
                "" if iso not in inputs.main else f"{inputs.main[iso]:.4f}"
            ),
            "Population_15plus_2026": fmt_count(inputs.pop15.get(iso)),
            "Population_total_2026": fmt_count(inputs.pop_total.get(iso)),
        }
        for name, _include_shared, pop_key in VARIANTS:
            value = counts[name][country]
            pop = inputs.pop15 if pop_key == "15plus" else inputs.pop_total
            row[f"{name}_users"] = fmt_count(value)
            row[f"{name}_share_of_total"] = fmt_share(
                None if value is None else value / inputs.pop_total[iso]
            )
            row[f"{name}_share_of_15plus"] = fmt_share(
                None if value is None else value / inputs.pop15[iso]
            )
            internet = inputs.internet.get(country)
            row[f"{name}_users_gt_internet"] = (
                ""
                if value is None or internet is None or pd.isna(internet)
                else "TRUE" if value > internet else "FALSE"
            )
            row[f"{name}_users_gt_population"] = (
                "" if value is None else "TRUE" if value > pop[iso] else "FALSE"
            )
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_csv(OUT / "variants_users.csv", index=False, encoding="utf-8")
    return frame


def write_scores(method: str, results: dict[str, dict]) -> pd.DataFrame:
    """Wide per-country frame: value, score and rank at all four levels."""
    rows = []
    countries = list(next(iter(results.values()))["values"].index) if results else []
    for country in countries:
        row = {"Country": country}
        for name, _shared, _pop in VARIANTS:
            row[f"{name}_value"] = results[name]["values"].get(country)
            for level in LEVELS:
                score, rank = results[name]["ranked"][level][country]
                row[f"{name}_{level}_score"] = score
                row[f"{name}_{level}_rank"] = rank
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_csv(
        OUT / f"scores_absolute_{method}.csv",
        index=False,
        encoding="utf-8",
        float_format="%.6f",
    )
    return frame


def write_deltas(method: str, scores: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, base in scores.iterrows():
        country = base["Country"]
        row = {"Country": country}
        for name, _label in COMPARISONS:
            for level in LEVELS:
                b_score = base[f"{BASE}_{level}_score"]
                o_score = base[f"{name}_{level}_score"]
                b_rank = base[f"{BASE}_{level}_rank"]
                o_rank = base[f"{name}_{level}_rank"]
                row[f"{name}__{level}__dscore_pts"] = (o_score - b_score) * 100
                row[f"{name}__{level}__drank"] = o_rank - b_rank
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame.to_csv(
        OUT / f"deltas_absolute_{method}.csv",
        index=False,
        encoding="utf-8",
        float_format="%.6f",
    )
    return frame


def summarise(
    method: str,
    label: str,
    scores: pd.DataFrame,
    flags: dict[str, tuple[int, int]],
) -> list[dict]:
    rows = []
    for name, comparison in COMPARISONS:
        for level in LEVELS:
            b_score = scores[f"{BASE}_{level}_score"]
            o_score = scores[f"{name}_{level}_score"]
            b_rank = scores[f"{BASE}_{level}_rank"]
            o_rank = scores[f"{name}_{level}_rank"]
            dscore = (o_score - b_score).abs() * 100
            drank = (o_rank - b_rank).abs()
            rounding = 0
            if level == "indicator":
                rounding = int(
                    ((o_score * 100).round(1) != (b_score * 100).round(1)).sum()
                )
            rows.append(
                {
                    "method": method,
                    "comparison": comparison,
                    "level": level,
                    "n_countries": int(b_score.notna().sum()),
                    "n_rank_changed": int((drank > 0).sum()),
                    "max_abs_rank_change": int(drank.max()),
                    "median_abs_score_change_pts": round(float(dscore.median()), 4),
                    "max_abs_score_change_pts": round(float(dscore.max()), 4),
                    "n_indicator_rounding_changed": rounding,
                    "n_users_gt_internet": flags[name][0],
                    "n_users_gt_population": flags[name][1],
                    "scaling": label,
                }
            )
    return rows


def top_mover_rows(method: str, scores: pd.DataFrame) -> list[dict]:
    rows = []
    for name, comparison in COMPARISONS:
        for level in ["indicator", "access"]:
            frame = pd.DataFrame(
                {
                    "Country": scores["Country"],
                    f"{BASE}_value": scores[f"{BASE}_value"]
                    if level == "indicator"
                    else np.nan,
                    f"{name}_value": scores[f"{name}_value"]
                    if level == "indicator"
                    else np.nan,
                    "score_baseline": scores[f"{BASE}_{level}_score"],
                    "score_variant": scores[f"{name}_{level}_score"],
                    "rank_baseline": scores[f"{BASE}_{level}_rank"],
                    "rank_variant": scores[f"{name}_{level}_rank"],
                }
            )
            frame["dscore_pts"] = (frame["score_variant"] - frame["score_baseline"]) * 100
            frame["drank"] = frame["rank_variant"] - frame["rank_baseline"]
            frame["abs_drank"] = frame["drank"].abs()
            frame["abs_dscore"] = frame["dscore_pts"].abs()
            frame = frame.sort_values(
                ["abs_drank", "abs_dscore"], ascending=False
            ).head(10)
            for i, (_, entry) in enumerate(frame.iterrows(), start=1):
                rows.append(
                    {
                        "method": method,
                        "comparison": comparison,
                        "level": level,
                        "position": i,
                        "country": entry["Country"],
                        "value_baseline": entry[f"{BASE}_value"],
                        "value_variant": entry[f"{name}_value"],
                        "score_baseline": entry["score_baseline"],
                        "score_variant": entry["score_variant"],
                        "rank_baseline": entry["rank_baseline"],
                        "rank_variant": entry["rank_variant"],
                        "dscore_pts": entry["dscore_pts"],
                        "drank": entry["drank"],
                    }
                )
    return rows


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    data = loader.load_app_data(ABSOLUTE)
    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    assert not unresolved, f"unresolved CHIPS indicators: {unresolved}"
    # The default spec carries published 0.33 x 3 groups (0.99) and one 0.98
    # group; the framework editor normalises those at aggregation time. This
    # script does not touch the spec, so only the resolved leaves matter here.

    inputs = load_inputs(data)
    counts = variant_counts(inputs)

    # Coverage: every variant must carry a value for every country, otherwise a
    # score move could come from missing-data reweighting instead of the value.
    for name in counts:
        missing = [c for c, v in counts[name].items() if v is None]
        assert not missing, f"{name} has no value for {missing}"

    # Baseline reproduction: A must equal the published 2027 Absolute column
    # (built as the integer-rounded average of the same two legs).
    published = data.numeric_df.set_index("Country")[SMARTPHONE_COLUMN]
    recomputed = pd.Series(counts[BASE])
    drift = (published - recomputed.reindex(published.index)).abs()
    assert float(drift.max()) < 1.0, (
        f"baseline does not reproduce the published smartphone column: "
        f"max drift {drift.max():.3f}"
    )

    # C vs A must differ only where the shared-use question was asked.
    shared_isos = set(inputs.shared)
    changed = {
        c
        for c in inputs.countries
        if abs(counts["C_main_15plus"][c] - counts["A_comb_15plus"][c]) > 1e-9
    }
    assert changed == {c for c in inputs.countries if ISO3[c] in shared_isos}, (
        "the main-only variant differs from the baseline outside the shared-use set"
    )

    # The total base must be at least the 15+ base everywhere.
    for iso, value in inputs.pop15.items():
        assert inputs.pop_total[iso] >= value, (
            f"total 2026 population below 15+ for {iso}"
        )

    flags: dict[str, tuple[int, int]] = {}
    for name in counts:
        over_internet = sum(
            1
            for country, value in counts[name].items()
            if inputs.internet.get(country) is not None
            and not pd.isna(inputs.internet[country])
            and value > inputs.internet[country]
        )
        over_pop = sum(
            1
            for country, value in counts[name].items()
            if value > inputs.pop_total[ISO3[country]]
        )
        flags[name] = (over_internet, over_pop)

    write_variants(inputs, counts)

    summary_rows: list[dict] = []
    top_rows: list[dict] = []
    for method, label in METHODS:
        results = {
            name: dict(zip(("ranked", "values"), score_variant(
                data, counts[name], pillars, method
            )))
            for name, _shared, _pop in VARIANTS
        }
        scores = write_scores(method, results)
        write_deltas(method, scores)
        top_rows.extend(top_mover_rows(method, scores))
        summary_rows.extend(summarise(method, label, scores, flags))

    pd.DataFrame(summary_rows).to_csv(
        OUT / "summary.csv", index=False, encoding="utf-8"
    )
    pd.DataFrame(top_rows).to_csv(
        OUT / "top_movers.csv", index=False, encoding="utf-8", float_format="%.4f"
    )

    print(f"Wrote {OUT.relative_to(ROOT)}/ (7 files)")
    print(f"  baseline drift vs published column: {drift.max():.3f} persons")
    print(
        f"  countries with shared-use data (used in C vs A): {len(shared_isos)}"
    )
    print("  smartphone users above internet users: "
          + ", ".join(f"{name}={flags[name][0]}" for name, _s, _p in VARIANTS))
    print("  smartphone users above population: "
          + ", ".join(f"{name}={flags[name][1]}" for name, _s, _p in VARIANTS))
    for row in summary_rows:
        if row["level"] in {"indicator", "access", "chips"}:
            print(
                f"  {row['scaling']:<12} {row['comparison']:<32} "
                f"{row['level']:<9} rank moves {row['n_rank_changed']:>2} "
                f"(max {row['max_abs_rank_change']}), "
                f"max score move {row['max_abs_score_change_pts']:.3f} pts"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
