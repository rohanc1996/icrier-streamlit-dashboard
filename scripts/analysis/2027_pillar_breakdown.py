#!/usr/bin/env python3
"""Pillar → sub-pillar → indicator breakdown of the 2027 SIDE edition.

Writes, for both scaling methods used by the dashboard (z-score and
full-range min-max), one sub-pillar table per pillar plus a long-format
indicator table per pillar:

    deliverables/2027-pillar-breakdown/
        README.md
        z_score/{connect,harness,innovate,protect}-subpillars.csv
        z_score/*-indicators.csv
        z_score/sustainability-indicators.csv
        full_minmax/  (same nine files)

Everything is computed through the CHIPS engine (``core/chips.py``); no score
is hand-typed and no dataset is edited.  The script asserts that the exported
sub-pillar scores reweight back to the pillar score and that the pillar scores
match ``chips.chips_table`` exactly, so a drift between this export and the
dashboard fails loudly instead of producing a plausible-looking table.

Run:
    ./.venv/bin/python scripts/analysis/2027_pillar_breakdown.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H, loader, scaling  # noqa: E402

YEAR = "2027"
OUT_ROOT = ROOT / "deliverables" / "2027-pillar-breakdown"

# Dashboard method id -> output folder.  ``z`` is the dashboard default.
METHODS = {
    scaling.METHOD_Z: "z_score",
    scaling.METHOD_FULL: "full_minmax",
}

# Scores are exported at 4 dp: two decimals more than any published figure
# (indicator scores publish at 1 dp, CHIPS at 2 dp) so a reader can re-derive
# a pillar score without visible rounding loss.
DECIMALS = 4


def leaves(node, out: list | None = None) -> list:
    """Flatten a result tree to its indicator nodes."""
    out = [] if out is None else out
    for child in node.children:
        if child.kind == "indicator":
            out.append(child)
        else:
            leaves(child, out)
    return out


def subpillar_columns(pillar) -> tuple[list[str], list[str], list[str]]:
    names = [sp.name for sp in pillar.sub_pillars]
    return (
        names,
        [f"{n}_weight" for n in names],
        [f"{n}_status" for n in names],
    )


def build_subpillar_frame(results, pillar, chips_by_country, chips_rank) -> pd.DataFrame:
    names, weight_cols, status_cols = subpillar_columns(pillar)
    rows = []
    for res in results:
        node = next(p for p in res.pillars if p.name == pillar.name)
        row = {
            "Country": res.country,
            f"{pillar.name}": node.score,
            "pillar_weight_in_chips": node.nominal_weight,
            "sub_pillars_present": sum(1 for c in node.children if c.status == "present"),
        }
        for i, child in enumerate(node.children):
            row[names[i]] = None if child.score is None else child.score * 100
            row[weight_cols[i]] = round(child.effective_weight, 6)
            row[status_cols[i]] = child.status
        row[f"{pillar.name}_rank"] = (
            None if node.score is None else _rank(results, pillar, res.country)
        )
        row["chips"] = chips_by_country.get(res.country)
        row["chips_rank"] = chips_rank.get(res.country)
        rows.append(row)
    frame = pd.DataFrame(rows)
    frame[f"{pillar.name}"] = frame[f"{pillar.name}"] * 100
    return frame


_RANK_CACHE: dict[tuple[str, str], dict[str, int]] = {}


def _rank(results, pillar, country) -> int | None:
    """Competition rank on the pillar score, 1 = best (None if unscored)."""
    key = (pillar.name, id(results))
    if key not in _RANK_CACHE:
        scored = []
        for res in results:
            node = next(p for p in res.pillars if p.name == pillar.name)
            if node.score is not None:
                scored.append((res.country, node.score))
        ordered = pd.Series({c: s for c, s in scored})
        ranks = ordered.rank(ascending=False, method="min")
        _RANK_CACHE[key] = {c: int(r) for c, r in ranks.items()}
    return _RANK_CACHE[key].get(country)


def build_indicator_frame(results, pillar, global_weights) -> pd.DataFrame:
    rows = []
    for res in results:
        node = next(p for p in res.pillars if p.name == pillar.name)
        # Map indicator name -> sub-pillar name for the long-format group column.
        group_of = {
            leaf.name: sp.name
            for sp in pillar.sub_pillars
            for g in (sp.groups or [sp])
            for leaf in g.leaves
        }
        for leaf_node in leaves(node):
            rows.append(
                {
                    "Country": res.country,
                    "pillar": pillar.name,
                    "sub_pillar": group_of.get(leaf_node.name, ""),
                    "Indicator": leaf_node.name,
                    "weight_in_pillar": round(
                        leaf_node.nominal_weight * _ancestor_weight(pillar, leaf_node.name), 8
                    ),
                    "weight_in_chips": round(global_weights.get(leaf_node.name, 0.0), 8),
                    "score": None if leaf_node.score is None else leaf_node.score * 100,
                    "status": leaf_node.status,
                }
            )
    return pd.DataFrame(rows)


def _ancestor_weight(pillar, indicator_name: str) -> float:
    """Share of the pillar carried by the sub-pillar (× internal group) holding
    this indicator.  Flat sub-pillars have no internal group; only the
    INNOVATE → AI sub-pillar nests one, and then the group weight applies."""
    for sp in pillar.sub_pillars:
        if sp.groups:
            for g in sp.groups:
                for leaf in g.leaves:
                    if leaf.name == indicator_name:
                        return sp.weight * g.weight
        else:
            for leaf in sp.leaves:
                if leaf.name == indicator_name:
                    return sp.weight
    return 0.0


def check_weight_sums(ind: pd.DataFrame, pillar) -> None:
    """The nominal indicator weights inside a pillar must sum to 1."""
    sums = ind.groupby("Country")["weight_in_pillar"].sum()
    worst = float((sums - 1.0).abs().max())
    if worst > 1e-6:
        raise AssertionError(f"{pillar.name}: indicator weights sum to 1 ± {worst}")


def check_reconciliation(results, pillar) -> None:
    """Σ(sub-pillar score × effective weight) must equal the pillar score."""
    worst = 0.0
    for res in results:
        node = next(p for p in res.pillars if p.name == pillar.name)
        if node.score is None:
            continue
        total = sum(
            c.score * c.effective_weight for c in node.children if c.score is not None
        )
        worst = max(worst, abs(total - node.score))
    if worst > 1e-9:
        raise AssertionError(f"{pillar.name}: sub-pillars do not reweight to the pillar ({worst})")


def main() -> None:
    data = loader.load_app_data(loader.sources_for(YEAR)["Absolute"])
    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    if unresolved:
        raise SystemExit(f"unresolved spec names: {unresolved}")

    written: list[Path] = []
    for method, folder in METHODS.items():
        out_dir = OUT_ROOT / folder
        out_dir.mkdir(parents=True, exist_ok=True)

        score_df = chips.score_matrix(data, pillars, method)
        results = [
            chips.aggregate_country(data, c, pillars=pillars, score_df=score_df)
            for c in data.country_list
        ]

        # Cross-check against the dashboard's own table (which recomputes the
        # score matrix internally) so this export cannot silently drift.
        reference = chips.chips_table(data, pillars=pillars, method=method).set_index("Country")
        chips_by_country = reference["chips"].to_dict()
        chips_rank = reference["rank"].to_dict()
        for res in results:
            ref = reference.loc[res.country]
            for pillar in pillars:
                got = next(p for p in res.pillars if p.name == pillar.name).score
                want = ref[pillar.name]
                if (got is None) != (pd.isna(want) or want is None):
                    raise AssertionError(f"{res.country} · {pillar.name}: presence mismatch")
                if got is not None and abs(got - float(want)) > 1e-12:
                    raise AssertionError(
                        f"{res.country} · {pillar.name}: {got} != chips_table {want}"
                    )

        global_weights = chips.leaf_global_weights(pillars)

        for pillar in pillars:
            check_reconciliation(results, pillar)
            slug = pillar.name.lower().replace(" ", "-")

            frame = build_subpillar_frame(results, pillar, chips_by_country, chips_rank)
            if len(frame) != len(data.country_list):
                raise AssertionError(
                    f"{pillar.name}: {len(frame)} rows, expected {len(data.country_list)}"
                )
            for rank_col in (f"{pillar.name}_rank", "chips_rank"):
                frame[rank_col] = frame[rank_col].astype("Int64")
            frame = _sort_by_pillar(frame, pillar.name)
            path = out_dir / f"{slug}-subpillars.csv"
            _write(frame, path, decimals=DECIMALS)
            written.append(path)

            ind = build_indicator_frame(results, pillar, global_weights)
            check_weight_sums(ind, pillar)
            ind = ind.sort_values(["Country", "sub_pillar", "Indicator"], kind="stable")
            path = out_dir / f"{slug}-indicators.csv"
            _write(ind, path, decimals=DECIMALS)
            written.append(path)

    for path in written:
        print(f"wrote {path.relative_to(ROOT)} ({sum(1 for _ in open(path)) - 1} rows)")


def _sort_by_pillar(frame: pd.DataFrame, pillar_name: str) -> pd.DataFrame:
    return frame.sort_values(
        [pillar_name, "Country"], ascending=[False, True], na_position="last", kind="stable"
    ).reset_index(drop=True)


def _write(frame: pd.DataFrame, path: Path, decimals: int) -> None:
    out = frame.copy()
    for col in out.columns:
        if pd.api.types.is_float_dtype(out[col]):
            out[col] = out[col].round(decimals)
    out.to_csv(path, index=False)


if __name__ == "__main__":
    main()
