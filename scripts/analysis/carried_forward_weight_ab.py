#!/usr/bin/env python3
"""SIDE 2027: halve the CHIPS weights of fully carried-forward indicators.

A is the current 2027 CHIPS framework.  B halves the framework weight of every
indicator recorded in ``data/methodology/2027/carried-forward.csv`` with scope
``all`` (the partially carried VC indicator is excluded), then redistributes
within the same sub-pillar or internal group.  Group and pillar allocations do
not change.

Outputs (under ``deliverables/carried-forward-weight-ab/``):

    before_after_results_2027.csv  standalone before/after country table
    country_results_2027.csv   CHIPS scores and ranks under both arms
    pillar_results_2027.csv    pillar scores and ranks under both arms
    indicator_weights_2027.csv base and test indicator weights
    README.md                  the comparison and how to read it

Run:  ./.venv/bin/python scripts/analysis/carried_forward_weight_ab.py
"""
from __future__ import annotations

import copy
import csv
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H, loader  # noqa: E402

DATA = ROOT / "data" / "SIDE 2027 - Absolute.csv"
CARRIED = ROOT / "data" / "methodology" / "2027" / "carried-forward.csv"
OUT = ROOT / "deliverables" / "carried-forward-weight-ab"
COUNTRY_CSV = OUT / "country_results_2027.csv"
STANDALONE_CSV = OUT / "before_after_results_2027.csv"
PILLAR_CSV = OUT / "pillar_results_2027.csv"
WEIGHT_CSV = OUT / "indicator_weights_2027.csv"
README = OUT / "README.md"

PILLARS = ["CONNECT", "HARNESS", "INNOVATE", "PROTECT", "SUSTAINABILITY"]


def _read_carried_forward() -> tuple[set[str], list[dict]]:
    with CARRIED.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    selected = [
        row for row in rows
        if row["scope"].strip().lower() == "all"
        and row["source_edition"].strip() == "2026"
    ]
    if not selected:
        raise ValueError("no fully carried-forward 2026 indicators found")
    if any(row["scope"].strip().lower() == "partial" for row in selected):
        raise ValueError("partial carry-forward selected")
    return {row["indicator"].strip() for row in selected}, selected


def _name_to_column(pillars: list[H.Pillar]) -> dict[str, str]:
    mapping = {leaf.name: leaf.column for leaf in H.all_leaves(pillars)}
    if any(column is None for column in mapping.values()):
        raise ValueError("an indicator did not resolve to a dataset column")
    return mapping  # type: ignore[return-value]


def _leaf_weights(indicators: list[tuple[str, float | None]]) -> list[float]:
    weights = [1.0 / len(indicators) if w is None else float(w)
               for _name, w in indicators]
    total = sum(weights)
    return [w / total for w in weights]


def _halve_carried(
    indicators: list[tuple[str, float | None]],
    carried: set[str],
    name_to_column: dict[str, str],
) -> tuple[list[tuple[str, float | None]], bool]:
    columns = [name_to_column[name] for name, _weight in indicators]
    if not any(column in carried for column in columns):
        return indicators, False
    weights = _leaf_weights(indicators)
    weights = [
        weight * (0.5 if column in carried else 1.0)
        for weight, column in zip(weights, columns)
    ]
    total = sum(weights)
    weights = [weight / total for weight in weights]
    return [(name, weight) for (name, _base), weight in zip(indicators, weights)], True


def _test_spec(
    base_spec: list[dict],
    carried: set[str],
    name_to_column: dict[str, str],
) -> tuple[list[dict], set[str]]:
    """Halve carried indicators inside each leaf group; leave other groups be."""
    spec = copy.deepcopy(base_spec)
    changed_groups: set[str] = set()
    for pillar in spec:
        for sub_pillar in pillar["sub_pillars"]:
            if sub_pillar.get("internal_groups"):
                for group in sub_pillar["internal_groups"]:
                    indicators, changed = _halve_carried(
                        group["indicators"], carried, name_to_column
                    )
                    if changed:
                        group["indicators"] = indicators
                        changed_groups.add(
                            f"{pillar['name']} · {sub_pillar['name']} · {group['name']}"
                        )
            else:
                indicators, changed = _halve_carried(
                    sub_pillar["indicators"], carried, name_to_column
                )
                if changed:
                    sub_pillar["indicators"] = indicators
                    changed_groups.add(
                        f"{pillar['name']} · {sub_pillar['name']}"
                    )
    return spec, changed_groups


def _weight_rows(
    base_pillars: list[H.Pillar],
    test_pillars: list[H.Pillar],
    carried: set[str],
) -> pd.DataFrame:
    def collect(pillars):
        records = []
        for pillar in pillars:
            for sub_pillar in pillar.sub_pillars:
                groups = sub_pillar.groups if sub_pillar.groups else [sub_pillar]
                for group in groups:
                    leaves = group.leaves
                    for leaf in leaves:
                        records.append({
                            "indicator": leaf.column,
                            "pillar": pillar.name,
                            "sub_pillar": sub_pillar.name,
                            "group": group.name,
                            "weight": leaf.weight,
                        })
        return records

    base = pd.DataFrame(collect(base_pillars))
    test = pd.DataFrame(collect(test_pillars))
    merged = base.merge(
        test, on=["indicator", "pillar", "sub_pillar", "group"],
        suffixes=("_base", "_test"), validate="one_to_one",
    )
    merged["carried_forward"] = merged["indicator"].isin(carried)
    merged["changed"] = (merged["weight_base"] - merged["weight_test"]).abs() > 1e-12
    return merged


def _check_arms(
    base_spec: list[dict],
    test_spec: list[dict],
    base_pillars: list[H.Pillar],
    test_pillars: list[H.Pillar],
    carried: set[str],
    weights: pd.DataFrame,
) -> None:
    for label, pillars in (("base", base_pillars), ("test", test_pillars)):
        if abs(sum(p.weight for p in pillars) - 1.0) > 1e-12:
            raise ValueError(f"{label} pillar weights do not total 1")
        for pillar in pillars:
            if abs(sum(sp.weight for sp in pillar.sub_pillars) - 1.0) > 1e-12:
                raise ValueError(f"{label} {pillar.name} sub-pillars do not total 1")
            for sub_pillar in pillar.sub_pillars:
                groups = sub_pillar.groups or [sub_pillar]
                if sub_pillar.groups and abs(
                    sum(group.weight for group in sub_pillar.groups) - 1.0
                ) > 1e-12:
                    raise ValueError(
                        f"{label} {pillar.name} · {sub_pillar.name} groups do not total 1"
                    )
                for group in groups:
                    if abs(sum(leaf.weight for leaf in group.leaves) - 1.0) > 1e-12:
                        raise ValueError(
                            f"{label} {pillar.name} · {sub_pillar.name} · "
                            f"{group.name} weights do not total 1"
                        )
    base_names = [leaf.column for leaf in H.all_leaves(base_pillars)]
    test_names = [leaf.column for leaf in H.all_leaves(test_pillars)]
    if base_names != test_names:
        raise ValueError("the indicator sets or order differ between arms")
    if (weights["weight_base"].sum() < 0) or (weights["weight_test"].sum() < 0):
        raise ValueError("negative indicator weight")
    group_keys = ["pillar", "sub_pillar", "group"]
    group_has_carried = weights.groupby(group_keys)["carried_forward"].transform("any")
    if (weights["changed"] & ~group_has_carried).any():
        raise ValueError("a weight changed in a group with no carried indicator")
    if weights.loc[~weights["carried_forward"], "changed"].any():
        non_carried = weights[~weights["carried_forward"]]
        if (non_carried["changed"] & ~group_has_carried.loc[non_carried.index]).any():
            raise ValueError("a non-carried indicator changed outside a mixed group")
    if weights.loc[weights["carried_forward"], "weight_test"].gt(
        weights.loc[weights["carried_forward"], "weight_base"] + 1e-12
    ).any():
        raise ValueError("a carried-forward indicator gained weight")
    for base_pillar, test_pillar in zip(base_pillars, test_pillars):
        if abs(base_pillar.weight - test_pillar.weight) > 1e-12:
            raise ValueError(f"{base_pillar.name} pillar weight changed")
    base_by_column = {leaf.column: leaf.weight for leaf in H.all_leaves(base_pillars)}
    test_by_column = {leaf.column: leaf.weight for leaf in H.all_leaves(test_pillars)}
    for column in carried:
        if column not in base_by_column:
            raise ValueError(f"carried-forward indicator not in framework: {column}")
        if test_by_column[column] > base_by_column[column] + 1e-12:
            raise ValueError(f"{column} weight increased")


def _rank_table(table: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    out = table.copy()
    for column in columns:
        rank_col = f"rank__{column}"
        scored = out[column].notna()
        out[rank_col] = pd.NA
        out.loc[scored, rank_col] = (
            out.loc[scored, column].rank(ascending=False, method="min").astype(int)
        )
    return out


def _country_results(
    base: pd.DataFrame, test: pd.DataFrame
) -> pd.DataFrame:
    merged = base[["Country", "chips", "rank"]].merge(
        test[["Country", "chips", "rank"]], on="Country",
        suffixes=("_base", "_test"), validate="one_to_one",
    )
    merged["score_difference_base_minus_test"] = (
        merged["chips_base"] - merged["chips_test"]
    ) * 100
    merged["chips_base"] = merged["chips_base"] * 100
    merged["chips_test"] = merged["chips_test"] * 100
    merged["rank_improvement_base_minus_test"] = (
        merged["rank_base"] - merged["rank_test"]
    ).astype("Int64")
    merged["rank_base"] = merged["rank_base"].astype("Int64")
    merged["rank_test"] = merged["rank_test"].astype("Int64")
    merged = merged.rename(columns={
        "Country": "country",
        "chips_base": "chips_score_base",
        "chips_test": "chips_score_test",
        "rank_base": "chips_rank_base",
        "rank_test": "chips_rank_test",
    })
    return merged.sort_values("country", kind="stable").reset_index(drop=True)


def _standalone_results(countries: pd.DataFrame) -> pd.DataFrame:
    """A self-describing before/after table, sorted by the current rank."""
    out = pd.DataFrame({
        "Country": countries["country"],
        "SIDE 2027 CHIPS score - current weights (0-100)": countries[
            "chips_score_base"
        ],
        "SIDE 2027 CHIPS score - all-country 2026 carry-forwards halved (0-100)": (
            countries["chips_score_test"]
        ),
        "Score change after adjustment (points, positive = higher)": countries[
            "chips_score_test"
        ] - countries["chips_score_base"],
        "SIDE 2027 CHIPS rank - current weights (1 = highest)": countries[
            "chips_rank_base"
        ],
        "SIDE 2027 CHIPS rank - all-country 2026 carry-forwards halved (1 = highest)": (
            countries["chips_rank_test"]
        ),
        "Rank improvement after adjustment (places, positive = moved up)": countries[
            "rank_improvement_base_minus_test"
        ],
    })
    for column in out.columns:
        if column.startswith(("SIDE 2027 CHIPS score", "Score change")):
            out[column] = out[column].round(2)
    return out.sort_values(
        ["SIDE 2027 CHIPS rank - current weights (1 = highest)", "Country"],
        kind="stable",
    ).reset_index(drop=True)


def _pillar_results(
    base: pd.DataFrame, test: pd.DataFrame
) -> pd.DataFrame:
    rows = []
    for pillar in PILLARS:
        merged = base[["Country", pillar]].merge(
            test[["Country", pillar]], on="Country",
            suffixes=("_base", "_test"), validate="one_to_one",
        )
        merged = _rank_table(merged, [f"{pillar}_base", f"{pillar}_test"])
        merged["score_difference_base_minus_test"] = (
            merged[f"{pillar}_base"] - merged[f"{pillar}_test"]
        ) * 100
        merged[f"{pillar}_base"] = merged[f"{pillar}_base"] * 100
        merged[f"{pillar}_test"] = merged[f"{pillar}_test"] * 100
        merged["rank_improvement_base_minus_test"] = (
            merged[f"rank__{pillar}_base"] - merged[f"rank__{pillar}_test"]
        ).astype("Int64")
        merged[f"rank__{pillar}_base"] = merged[f"rank__{pillar}_base"].astype("Int64")
        merged[f"rank__{pillar}_test"] = merged[f"rank__{pillar}_test"].astype("Int64")
        merged.insert(0, "pillar", pillar)
        merged = merged.rename(columns={
            "Country": "country",
            f"{pillar}_base": "score_base",
            f"{pillar}_test": "score_test",
            f"rank__{pillar}_base": "rank_base",
            f"rank__{pillar}_test": "rank_test",
        })
        rows.append(merged)
    return pd.concat(rows, ignore_index=True)


def _fmt_country_moves(table: pd.DataFrame, n: int = 8) -> str:
    moved = table[table["rank_improvement_base_minus_test"] != 0].copy()
    moved["movement"] = moved["rank_improvement_base_minus_test"].abs()
    moved = moved.sort_values(
        ["movement", "country"], ascending=[False, True]
    ).head(n)
    lines = []
    for row in moved.itertuples(index=False):
        sign = "+" if row.rank_improvement_base_minus_test > 0 else ""
        lines.append(
            f"| {row.country} | {row.chips_rank_base} | {row.chips_rank_test} | "
            f"{sign}{row.rank_improvement_base_minus_test} | "
            f"{row.score_difference_base_minus_test:+.2f} |"
        )
    return "\n".join(lines)


def _write_readme(
    countries: pd.DataFrame,
    pillars: pd.DataFrame,
    weights: pd.DataFrame,
) -> None:
    n = len(countries)
    score_changed = int(
        (countries["score_difference_base_minus_test"].abs() > 1e-12).sum()
    )
    rank_changed = int(
        (countries["rank_improvement_base_minus_test"] != 0).sum()
    )
    moved = countries["rank_improvement_base_minus_test"].abs()
    max_move = int(moved.max())
    score_moved = countries["score_difference_base_minus_test"].abs()
    largest = countries.loc[score_moved.idxmax()]
    mean_abs = countries["score_difference_base_minus_test"].abs().mean()
    unchanged_carried = weights[
        weights["carried_forward"] & ~weights["changed"]
    ]
    changed_carried = weights[
        weights["carried_forward"] & weights["changed"]
    ]

    weight_lines = []
    for row in weights[weights["carried_forward"]].sort_values(
        ["pillar", "sub_pillar", "group", "indicator"]
    ).itertuples(index=False):
        weight_lines.append(
            f"| {row.indicator} | {row.pillar} · {row.sub_pillar} · {row.group} | "
            f"{row.weight_base * 100:.2f}% | {row.weight_test * 100:.2f}% | "
            f"{'yes' if row.changed else 'no (group cancels)'} |"
        )

    pillar_lines = []
    for pillar in PILLARS:
        part = pillars[pillars["pillar"] == pillar]
        scored = part["rank_base"].notna() & part["rank_test"].notna()
        part = part[scored]
        changed_n = int((part["rank_improvement_base_minus_test"] != 0).sum())
        max_pillar_move = int(part["rank_improvement_base_minus_test"].abs().max())
        pillar_lines.append(
            f"- {pillar}: {changed_n} of {len(part)} scored countries change rank; "
            f"largest move {max_pillar_move} place(s)."
        )

    text = f"""# Halving weights of fully carried-forward indicators — SIDE 2027

This folder is an A/B experiment, not a published SIDE result. It compares the
current 2027 CHIPS framework (A) with one in which every indicator carried
forward from 2026 for all countries has its framework weight halved (B).
Indicator values, scoring, pillar and sub-pillar allocations, and missing-data
rules are unchanged.

VC investment is excluded because it was carried forward for only 15 countries.
Partial coverage would give the indicator a different weight in different
countries. The source is `data/methodology/2027/carried-forward.csv`, selecting
`scope = all` and `source_edition = 2026`.

## Reading the CSVs

`country_results_2027.csv` has one row per country:
- `chips_score_base` and `chips_score_test` are on the published 0–100 scale.
- `score_difference_base_minus_test` is A − B; positive means the weight cut
  lowered the country's score.
- `chips_rank_base` and `chips_rank_test`: 1 is the highest score, with ties
  sharing the best rank. Ranks use unrounded pillar scores.
- `rank_improvement_base_minus_test` is positive when a country moves **up**
  after the weight cut. Scores in the CSV are rounded to two decimals;
  differences use unrounded scores.

`pillar_results_2027.csv` has one row per country and pillar with the same
columns. `indicator_weights_2027.csv` lists each carried-forward indicator's
weight within its leaf group before and after the cut. This is the weight the
CHIPS hierarchy applies inside that group, not its share of the overall index.

## What changes

- {score_changed} of {n} countries change CHIPS score; {rank_changed} change
  overall rank.
- Mean absolute CHIPS score difference: {mean_abs:.2f} points.
- Largest absolute score difference: {abs(largest.score_difference_base_minus_test):.2f}
  points ({largest.country}).
- Largest overall rank move: {max_move} place(s).

### Largest overall rank moves

| Country | Rank A | Rank B | Places moved | Score difference (A − B) |
| --- | ---: | ---: | ---: | ---: |
{_fmt_country_moves(countries)}

### Pillars

{chr(10).join(pillar_lines)}

## Indicators and weights

All {len(weights[weights['carried_forward']])} fully carried-forward indicators
matched the framework. Of these, {len(changed_carried)} change weight because
they share their group with at least one indicator that was not carried
forward. The other {len(unchanged_carried)} sit in groups where every member is carried forward:
halving every member and renormalising leaves the group's shares unchanged.

| Indicator | Group | Weight A | Weight B | Weight changed? |
| --- | --- | ---: | ---: | --- |
{chr(10).join(weight_lines)}

## Method checks

The script checks that resolved pillar, sub-pillar and indicator-group weights
total 1 in both arms, the indicator sets and order match, no non-carried
indicator changes weight, no carried
indicator gains weight, pillar weights are unchanged, and every selected
indicator resolves to a 2027 column. `tests.test_chips` is not affected because
no published framework or dashboard default is modified.

Re-run:

```bash
./.venv/bin/python scripts/analysis/carried_forward_weight_ab.py
```
"""
    README.write_text(text, encoding="utf-8")


def main() -> None:
    data = loader.load_app_data(DATA)
    base_spec = H.spec_for_columns(
        data.numeric_df.columns, apply_carried_forward_weight_cut=False
    )
    base_pillars, base_unresolved = H.resolve_hierarchy(
        data.numeric_df.columns, base_spec
    )
    if base_unresolved:
        raise ValueError(f"unresolved base indicators: {base_unresolved}")

    carried, _rows = _read_carried_forward()
    name_to_column = _name_to_column(base_pillars)
    test_spec, _groups = _test_spec(base_spec, carried, name_to_column)
    test_pillars, test_unresolved = H.resolve_hierarchy(
        data.numeric_df.columns, test_spec
    )
    if test_unresolved:
        raise ValueError(f"unresolved test indicators: {test_unresolved}")

    weights = _weight_rows(base_pillars, test_pillars, carried)
    _check_arms(
        base_spec, test_spec, base_pillars, test_pillars, carried, weights
    )

    base = chips.chips_table(data, pillars=base_pillars)
    test = chips.chips_table(data, pillars=test_pillars)
    countries = _country_results(base, test)
    pillars = _pillar_results(base, test)

    OUT.mkdir(parents=True, exist_ok=True)
    standalone = _standalone_results(countries)
    standalone.to_csv(STANDALONE_CSV, index=False)
    countries.to_csv(COUNTRY_CSV, index=False, float_format="%.4f")
    pillars.to_csv(PILLAR_CSV, index=False, float_format="%.4f")
    weights.to_csv(WEIGHT_CSV, index=False, float_format="%.8f")
    _write_readme(countries, pillars, weights)
    print(f"Wrote {STANDALONE_CSV}")
    print(f"Wrote {COUNTRY_CSV}")
    print(f"Wrote {PILLAR_CSV}")
    print(f"Wrote {WEIGHT_CSV}")
    print(f"Wrote {README}")


if __name__ == "__main__":
    main()
