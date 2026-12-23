#!/usr/bin/env python3
"""SIDE 2027 PROTECT: current sub-pillars versus no sub-pillars.

A (with sub-pillars) is the current 2027 framework: Preparedness, Risk of
Attack and AI each receive one-third of the PROTECT pillar, with equal weights
within each group.

B (no sub-pillars) removes those three groups and gives each of the eight
PROTECT indicators one-eighth of the pillar.

Both arms use the same indicator scores and the normal CHIPS aggregation. Only
the PROTECT hierarchy changes. Scores are 0-100 pillar scores; ranks are
within PROTECT only. No published data or dashboard output is modified.

Outputs (under ``deliverables/protect-grouping-ab/``):

    protect_grouping_ab_2027.csv  one row per country, both scores and ranks
    README.md                     the comparison and how to read the signs

Run:  ./.venv/bin/python scripts/analysis/protect_grouping_ab.py
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H, loader  # noqa: E402

DATA = ROOT / "data" / "SIDE 2027 - Absolute.csv"
OUT = ROOT / "deliverables" / "protect-grouping-ab"
CSV_PATH = OUT / "protect_grouping_ab_2027.csv"
README_PATH = OUT / "README.md"

FLAT_GROUP_NAME = "All PROTECT indicators (flat)"


def _protect(pillars: list[H.Pillar]) -> H.Pillar:
    matches = [pillar for pillar in pillars if pillar.name == "PROTECT"]
    if len(matches) != 1:
        raise ValueError(f"expected one PROTECT pillar, found {len(matches)}")
    return matches[0]


def _flat_equal_protect_spec(base_spec: list[dict]) -> list[dict]:
    """Replace PROTECT's three groups with one flat, equal-weight group."""
    spec = copy.deepcopy(base_spec)
    for pillar in spec:
        if pillar["name"] != "PROTECT":
            continue
        leaves = [
            (name, None)
            for sub_pillar in pillar["sub_pillars"]
            for name, _weight in sub_pillar["indicators"]
        ]
        pillar["sub_pillars"] = [
            {"name": FLAT_GROUP_NAME, "indicators": leaves}
        ]
        return spec
    raise ValueError("PROTECT not found in the 2027 spec")


def _indicator_names(pillar: H.Pillar) -> list[str]:
    return [
        leaf.name
        for sub_pillar in pillar.sub_pillars
        for leaf in sub_pillar.leaves
    ]


def _check_hierarchies(base: H.Pillar, flat: H.Pillar) -> None:
    """The arms must differ only in PROTECT's grouping and weights."""
    base_names = _indicator_names(base)
    flat_names = _indicator_names(flat)
    if base_names != flat_names or len(base_names) != 8:
        raise ValueError(
            f"PROTECT indicator sets differ: {base_names!r} vs {flat_names!r}"
        )
    if len(base.sub_pillars) != 3 or len(flat.sub_pillars) != 1:
        raise ValueError("unexpected PROTECT grouping in one of the arms")
    flat_leaves = flat.sub_pillars[0].leaves
    if any(abs(leaf.weight - 1 / 8) > 1e-12 for leaf in flat_leaves):
        raise ValueError("the no-sub-pillar arm is not equal-weighted")
    if abs(sum(sub.weight for sub in base.sub_pillars) - 1.0) > 1e-12:
        raise ValueError("current PROTECT sub-pillar weights do not total 1")
    if abs(sum(sub.weight for sub in flat.sub_pillars) - 1.0) > 1e-12:
        raise ValueError("flat PROTECT weight does not total 1")


def _protect_score(data, country, pillars, score_df) -> float | None:
    result = chips.aggregate_country(
        data, country, pillars=pillars, score_df=score_df
    )
    return _node(result.pillars, "PROTECT").score


def _node(nodes, name: str):
    return next(node for node in nodes if node.name == name)


def build_table() -> pd.DataFrame:
    data = loader.load_app_data(DATA)
    base_spec = H.spec_for_columns(data.numeric_df.columns)
    flat_spec = _flat_equal_protect_spec(base_spec)

    base_pillars, base_unresolved = H.resolve_hierarchy(
        data.numeric_df.columns, base_spec
    )
    flat_pillars, flat_unresolved = H.resolve_hierarchy(
        data.numeric_df.columns, flat_spec
    )
    if base_unresolved or flat_unresolved:
        raise ValueError(
            f"unresolved indicators: current={base_unresolved}, flat={flat_unresolved}"
        )

    base_protect = _protect(base_pillars)
    flat_protect = _protect(flat_pillars)
    _check_hierarchies(base_protect, flat_protect)

    # Indicator scores are identical in both arms; only PROTECT aggregation differs.
    score_df = chips.score_matrix(data, base_pillars)
    indicator_names = _indicator_names(base_protect)
    present_count = score_df[indicator_names].notna().sum(axis=1)

    rows = []
    for country, present in zip(data.country_list, present_count):
        with_groups = _protect_score(
            data, country, base_pillars, score_df
        )
        without_groups = _protect_score(
            data, country, flat_pillars, score_df
        )
        if with_groups is None or without_groups is None:
            raise ValueError(
                f"{country} has no PROTECT score in both arms "
                f"(with={with_groups}, without={without_groups})"
            )
        rows.append(
            {
                "country": country,
                "indicators_present": int(present),
                "with_groups": with_groups * 100,
                "without_groups": without_groups * 100,
            }
        )

    table = pd.DataFrame(rows)
    table["rank_with_groups"] = (
        table["with_groups"].rank(ascending=False, method="min").astype(int)
    )
    table["rank_without_groups"] = (
        table["without_groups"].rank(ascending=False, method="min").astype(int)
    )
    return table


def _write_csv(table: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "country": table["country"],
            "protect_indicators_present_of_8": table["indicators_present"],
            "protect_score_0_100_with_subpillars": table["with_groups"].round(2),
            "protect_score_0_100_no_subpillars_equal_indicators": (
                table["without_groups"].round(2)
            ),
            "score_difference_with_minus_without_points": (
                table["with_groups"] - table["without_groups"]
            ).round(2),
            "rank_1_highest_with_subpillars": table["rank_with_groups"],
            "rank_1_highest_no_subpillars": table["rank_without_groups"],
            "rank_improvement_when_ungrouped_places": (
                table["rank_with_groups"] - table["rank_without_groups"]
            ),
        }
    )
    out = out.sort_values("country", kind="stable").reset_index(drop=True)
    OUT.mkdir(parents=True, exist_ok=True)
    out.to_csv(CSV_PATH, index=False)
    return out


def _write_readme(table: pd.DataFrame, out: pd.DataFrame) -> None:
    n = len(table)
    score_changed = int(((table["with_groups"] - table["without_groups"]).abs() > 1e-12).sum())
    rank_changed = int((table["rank_with_groups"] != table["rank_without_groups"]).sum())
    any_missing = int((table["indicators_present"] < 8).sum())
    mean_abs = (table["with_groups"] - table["without_groups"]).abs().mean()
    largest = (table["with_groups"] - table["without_groups"]).abs().idxmax()
    largest_country = table.loc[largest, "country"]
    largest_delta = abs(
        table.loc[largest, "with_groups"] - table.loc[largest, "without_groups"]
    )

    text = f"""# PROTECT with and without sub-pillars — SIDE 2027

This folder is an A/B experiment, not a published SIDE result. It compares the
PROTECT pillar score and within-PROTECT rank under two hierarchies, holding the
2027 indicator values and indicator scoring fixed.

**A — with sub-pillars (current method).** Preparedness, Risk of Attack and AI
each receive one-third of the PROTECT pillar; indicators are equal-weighted
within each group.

**B — no sub-pillars.** The three groups are removed and each of the eight
PROTECT indicators receives one-eighth of the pillar.

The comparison therefore combines removing the groups with equal-weighting all
indicators. It is not a pure grouping effect: the current groups contain 2, 3
and 3 indicators, so they give a Preparedness indicator twice the pillar weight
of an indicator in either other group.

## Reading the CSV

`protect_grouping_ab_2027.csv` has one row per country.

- Scores are PROTECT pillar scores on a 0–100 scale.
- `score_difference_with_minus_without_points` = A − B. Positive means the
  sub-pillars raise that country's PROTECT score.
- Ranks are within PROTECT only: 1 is the highest score. Tied scores share the
  best rank (competition ranking: 1, 1, 3). Ranks use unrounded scores.
- `rank_improvement_when_ungrouped_places` = rank A − rank B. Positive means the
  country moves up when the sub-pillars are removed.
- `protect_indicators_present_of_8` counts indicators with data. It is the same
  in both arms.

Scores are rounded to two decimals in the CSV; differences are calculated from
unrounded scores and then rounded. The 2027 **Absolute** file and z-score
scaling are used. Pillar scores only; CHIPS and its ranks are out of scope.

## Missing data

All {n} countries score in both arms, but {any_missing} have at least one missing
PROTECT indicator. Each arm applies the normal CHIPS missing-data rules inside
its own groups: a group is dropped if more than half its members are missing,
and remaining members are reweighted. Flattening changes those groups and
thresholds as well as the weights, so for countries with missing indicators the
difference also reflects missing-data redistribution.

## What changes

- {score_changed} of {n} countries change score; {rank_changed} change rank.
- Mean absolute score difference: {mean_abs:.2f} points.
- Largest absolute difference: {largest_delta:.2f} points ({largest_country}).

Re-run:

```bash
./.venv/bin/python scripts/analysis/protect_grouping_ab.py
```
"""
    README_PATH.write_text(text, encoding="utf-8")


def main() -> None:
    table = build_table()
    out = _write_csv(table)
    _write_readme(table, out)
    print(f"Wrote {CSV_PATH.relative_to(ROOT)} ({len(out)} countries)")
    print(f"Wrote {README_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
