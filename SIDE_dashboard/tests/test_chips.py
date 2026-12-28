"""Unit and integration tests for the CHIPS engine.

Run from the SIDE_dashboard directory (no pytest needed):

    ../.venv/bin/python -m tests.test_chips

The rule-level tests are self-contained.  The integration tests load the real
dataset through ``core.loader`` and are skipped automatically if the data file
is unavailable.
"""

from __future__ import annotations

import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

from core import blend, chips, chips_hierarchy as H, rankings, scaling

FAILURES: list[str] = []
PASSED = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILURES.append(name)
        print(f"FAIL  {name} {detail}")


# ---------------------------------------------------------------------------
# Rule-level tests
# ---------------------------------------------------------------------------

def test_group_rules() -> None:
    print("\nGroup-level missingness rules")
    # 1-of-2 present -> the survivor reweights to 1.0 (published-source exception:
    # no longer drops the pair like the spec sheet's 2-of-2 rule).
    score, reason, eff = chips._group_aggregate([True, False], [0.9, None], [0.5, 0.5])
    check("1-of-2: survivor reweights", score is not None and abs(score - 0.9) < 1e-9)
    check("1-of-2: survivor gets full weight", np.allclose(eff, [1.0, 0.0]))
    # 2-of-2: both present -> equal 0.5/0.5
    score, reason, eff = chips._group_aggregate([True, True], [0.8, 0.6], [0.5, 0.5])
    check("2-of-2: both present keeps score", score is not None and abs(score - 0.7) < 1e-9)
    check("2-of-2: weights stay 0.5/0.5", np.allclose(eff, [0.5, 0.5]))
    # >50% missing: 4 components, 1 present -> drop
    score, reason, eff = chips._group_aggregate(
        [True, False, False, False], [0.9, None, None, None], [0.25] * 4)
    check(">50%: 1 of 4 drops", score is None and ">50%" in (reason or ""))
    # exactly half missing: 4 components, 2 present -> keep, reweight to 0.5 each
    score, reason, eff = chips._group_aggregate(
        [True, False, True, False], [0.8, None, 0.4, None], [0.25] * 4)
    check("exactly half keeps with reweight", score is not None and abs(score - 0.6) < 1e-9)
    check("exactly half effective 0.5", np.allclose(eff, [0.5, 0.0, 0.5, 0.0]))
    # reweight by nominal weights: [0.2, 0.3, 0.5] with the last missing
    score, reason, eff = chips._group_aggregate([True, True, False], [0.0, 1.0, None], [0.2, 0.3, 0.5])
    check("reweight uses nominal weights", abs(score - 0.6) < 1e-9)
    check("reweight effective = 0.4/0.6", np.allclose(eff[:2], [0.4, 0.6]))
    # all missing
    score, reason, eff = chips._group_aggregate([False, False], [None, None], [0.5, 0.5])
    check("all missing drops", score is None and "no components" in (reason or ""))
    # a present component with score exactly 0 is not "missing"
    score, reason, eff = chips._group_aggregate([True, True], [0.0, 1.0], [0.5, 0.5])
    check("zero score is present, not missing", score is not None and abs(score - 0.5) < 1e-9)


# ---------------------------------------------------------------------------
# Synthetic end-to-end tests
# ---------------------------------------------------------------------------

class _FakeData:
    def __init__(self, frame: pd.DataFrame, higher_is_better: dict | None = None):
        self.numeric_df = frame
        self.country_list = frame["Country"].tolist()
        self.higher_is_better = higher_is_better or {}


def _fake(columns: list[str], countries: list[str] | None = None) -> _FakeData:
    """A small synthetic dataset where higher values are always better."""
    countries = countries or ["A", "B", "C", "D"]
    rng = pd.DataFrame({"Country": countries})
    for i, col in enumerate(columns, start=1):
        rng[col] = [float(i * (j + 1)) for j in range(len(countries))]
    return _FakeData(rng)


def _ai_pillar() -> H.Pillar:
    return H.Pillar("INNOVATE", 1.0, [
        H.SubPillar("AI", 1.0, groups=[
            H.Group("Research", 1 / 2, [
                H.Leaf("P1A1", "P1A1", 0.5),
                H.Leaf("P1A2", "P1A2", 0.5),
            ]),
            H.Group("Investment & commercial", 1 / 2, [
                H.Leaf("P1B", "P1B", 1 / 3),
                H.Leaf("P1C1", "P1C1", 1 / 3),
                H.Leaf("P1C2", "P1C2", 1 / 3),
            ]),
        ], is_ai=True),
    ])


def _set_nan(data: _FakeData, country: str, column: str) -> None:
    data.numeric_df.loc[data.numeric_df["Country"] == country, column] = np.nan


def test_ai_subpillar() -> None:
    print("\nINNOVATE AI sub-pillar (internal groups)")
    data = _fake(["P1A1", "P1A2", "P1B", "P1C1", "P1C2"])
    pillars = [_ai_pillar()]

    res = chips.aggregate_country(data, "D", pillars=pillars, method=scaling.METHOD_FULL)
    sp = res.pillars[0].children[0]
    check("all data present", sp.status == "present")
    check("all data score near top", sp.score is not None and sp.score > 0.9)
    check("2 internal groups present", sum(1 for g in sp.children if g.status == "present") == 2)

    # One member of the research pair missing -> the pair reweights the survivor
    # to 1.0 (published-source exception to the spec's 2-of-2 rule) and the
    # sub-pillar survives with the research pair at its nominal 1/2.
    data2 = _fake(["P1A1", "P1A2", "P1B", "P1C1", "P1C2"])
    _set_nan(data2, "D", "P1A2")
    res = chips.aggregate_country(data2, "D", pillars=pillars, method=scaling.METHOD_FULL)
    sp = res.pillars[0].children[0]
    check("research pair loses one member -> sub-pillar survives", sp.status == "present")
    check("research pair score = survivor", sp.score is not None and abs(sp.score - (res.pillars[0].children[0].children[0].score)) < 1e-9)

    # One member of the 3-indicator group missing -> reweight inside the group
    # to 0.5/0.5; the sub-pillar survives with both groups at their nominal 1/2.
    data3 = _fake(["P1A1", "P1A2", "P1B", "P1C1", "P1C2"])
    _set_nan(data3, "D", "P1B")
    res = chips.aggregate_country(data3, "D", pillars=pillars, method=scaling.METHOD_FULL)
    sp = res.pillars[0].children[0]
    check("1 of 3 group missing -> sub-pillar survives", sp.status == "present")
    check("group reweighted to 0.5/0.5 inside",
          np.allclose([g.effective_weight for g in sp.children[1].children], [0.0, 0.5, 0.5]))
    check("both groups keep their nominal 1/2",
          np.allclose([g.effective_weight for g in sp.children], [0.5, 0.5]))

    # Two members of the 3-indicator group missing -> the subgroup is *kept*
    # (INNOVATE · AI subgroups drop only when they have no data at all), and the
    # lone survivor is weighed in full within the group. The sub-pillar survives
    # with both groups at their nominal 1/2.
    data4 = _fake(["P1A1", "P1A2", "P1B", "P1C1", "P1C2"])
    _set_nan(data4, "D", "P1B")
    _set_nan(data4, "D", "P1C1")
    res = chips.aggregate_country(data4, "D", pillars=pillars, method=scaling.METHOD_FULL)
    sp = res.pillars[0].children[0]
    check("2 of 3 group missing -> subgroup survives on lone member", sp.status == "present")
    check("investment group itself kept with lone member",
          sp.children[1].status == "present")
    check("lone survivor weighed in full inside the group",
          np.allclose([g.effective_weight for g in sp.children[1].children], [0.0, 0.0, 1.0]))
    check("both groups keep their nominal 1/2",
          np.allclose([g.effective_weight for g in sp.children], [0.5, 0.5]))

    # All three members of the 3-indicator group missing -> the subgroup drops
    # (no data at all), and the sub-pillar survives on the research pair alone.
    data5 = _fake(["P1A1", "P1A2", "P1B", "P1C1", "P1C2"])
    for col in ["P1B", "P1C1", "P1C2"]:
        _set_nan(data5, "D", col)
    res = chips.aggregate_country(data5, "D", pillars=pillars, method=scaling.METHOD_FULL)
    sp = res.pillars[0].children[0]
    check("all 3 of group missing -> subgroup drops (no data)",
          sp.children[1].status == "dropped" and "no components" in (sp.children[1].reason or ""))
    check("3 of group missing -> sub-pillar survives on research", sp.status == "present")


def test_blend_policy() -> None:
    print("\nCombined (50/50 Relative × Absolute) blend")
    check("blend_value both present = mean", abs(blend.blend_value(0.2, 0.6) - 0.4) < 1e-9)
    check("blend_value rel only = rel", abs(blend.blend_value(0.2, None) - 0.2) < 1e-9)
    check("blend_value abs only = abs", abs(blend.blend_value(None, 0.6) - 0.6) < 1e-9)
    check("blend_value neither = None", blend.blend_value(None, None) is None)

    # End-to-end on a synthetic hierarchy: chips_table on each "dataset", then
    # blend.  Higher raw = better; full-range min-max over 4 countries.
    spec = [
        {"name": "P1", "weight": 0.5, "sub_pillars": [
            {"name": "S1", "weight": 1.0, "indicators": [("X", None), ("Y", None)]},
        ]},
        {"name": "P2", "weight": 0.5, "sub_pillars": [
            {"name": "S2", "weight": 1.0, "indicators": [("Z", None)]},
        ]},
    ]

    def _data(vals):
        return _FakeData(pd.DataFrame({
            "Country": ["A", "B", "C", "D"],
            "X": vals["X"], "Y": vals["Y"], "Z": vals["Z"],
        }))

    rel = _data({"X": [1, 2, 3, 4], "Y": [4, 3, 2, 1], "Z": [1, 2, 3, 4]})
    abs_ = _data({"X": [1, 3, 3, 5], "Y": [5, 3, 3, 1], "Z": [2, 1, 4, 3]})
    pillars, _ = H.resolve_hierarchy(rel.numeric_df.columns, spec=spec)
    rt = chips.chips_table(rel, pillars=pillars, method=scaling.METHOD_FULL)
    at = chips.chips_table(abs_, pillars=pillars, method=scaling.METHOD_FULL)
    blended = blend.blended_chips_table(rt, at)

    check("blend keeps all countries", len(blended) == 4)
    # Country A: Z present in both -> same scaled value 0 (min 1 in rel, min 2
    # in abs) so pillar blend is driven by P1; each side computed then averaged.
    expected_p1 = (rt.set_index("Country").loc["A", "P1"] + at.set_index("Country").loc["A", "P1"]) / 2
    got_p1 = blended.set_index("Country").loc["A", "P1"]
    check("pillar blend = mean of the two runs", abs(got_p1 - expected_p1) < 1e-9)
    # CHIPS is the mean of the two runs' CHIPS (rounded to 2dp on 0-100).
    exp_chips = (rt.set_index("Country").loc["A", "chips"] + at.set_index("Country").loc["A", "chips"]) / 2
    exp_chips = round(exp_chips * 100, 2) / 100
    check("CHIPS blend = rounded mean", abs(blended.set_index("Country").loc["A", "chips"] - exp_chips) < 1e-9)
    # Blended ranks: valid (>=1, and higher CHIPS never gets a worse rank).
    br = blended.set_index("Country")
    check("blend ranks are >= 1", bool(blended["rank"].dropna().ge(1).all()))
    check("blend ranks order by blended CHIPS",
          bool((blended.sort_values("chips", ascending=False)["rank"]
                .is_monotonic_increasing) or len(blended) <= 1))

    # One dataset missing a whole indicator -> that side still runs (its S2 drop
    # handling) and the blend uses whichever side is present for P2's sub-pillar.
    rel2 = _data({"X": [1, 2, 3, 4], "Y": [4, 3, 2, 1], "Z": [np.nan] * 4})
    abs2 = _data({"X": [1, 3, 3, 5], "Y": [5, 3, 3, 1], "Z": [2, 2, 2, 2]})
    rt2 = chips.chips_table(rel2, pillars=pillars, method=scaling.METHOD_FULL)
    at2 = chips.chips_table(abs2, pillars=pillars, method=scaling.METHOD_FULL)
    b2 = blend.blended_chips_table(rt2, at2)
    p2 = b2.set_index("Country").loc["A", "P2"]
    check("blend survives when one side drops an indicator", pd.notna(p2))


def test_drop_propagation() -> None:
    print("\nDrop propagation up the hierarchy")
    # A 2-sub-pillar pillar: losing one sub-pillar now survives with the survivor
    # reweighted to 1.0 (the 2-of-2 "drop the pillar" rule is disabled).
    pillar = H.Pillar("PROTECT", 1.0, [
        H.SubPillar("Prep", 0.5, leaves=[H.Leaf("S1", "S1", 1.0)]),
        H.SubPillar("Risk", 0.5, leaves=[H.Leaf("S2", "S2", 1.0)]),
    ])
    data = _fake(["S1", "S2"])
    _set_nan(data, "D", "S2")
    res = chips.aggregate_country(data, "D", pillars=[pillar])
    check("2-of-2 pillar: 1 sub-pillar lost -> pillar survives", res.pillars[0].status == "present")
    check("surviving sub-pillar reweighted to 1.0",
          np.allclose([c.effective_weight for c in res.pillars[0].children], [1.0, 0.0]))

    # CHIPS: needs at least 3 of 5 pillars.
    def _five_pillar() -> list[H.Pillar]:
        return [
            H.Pillar(f"P{i}", 0.2, [H.SubPillar(f"SP{i}", 1.0, leaves=[H.Leaf(f"C{i}", f"C{i}", 1.0)])])
            for i in range(1, 6)
        ]

    data = _fake(["C1", "C2", "C3", "C4", "C5"])
    res = chips.aggregate_country(data, "D", pillars=_five_pillar())
    check("5 pillars present -> CHIPS present", res.chips.status == "present")

    data2 = _fake(["C1", "C2", "C3", "C4", "C5"])
    for col in ["C1", "C2"]:
        _set_nan(data2, "D", col)
    res = chips.aggregate_country(data2, "D", pillars=_five_pillar())
    check("3 of 5 pillars -> CHIPS present (reweighted)", res.chips.status == "present")
    eff = [pr.effective_weight for pr in res.pillars]
    check("3 pillars reweighted to 1/3", np.allclose(eff[:2], [0, 0]) and np.allclose(eff[2:], [1 / 3] * 3))

    data3 = _fake(["C1", "C2", "C3", "C4", "C5"])
    for col in ["C1", "C2", "C3"]:
        _set_nan(data3, "D", col)
    res = chips.aggregate_country(data3, "D", pillars=_five_pillar())
    check("2 of 5 pillars -> no CHIPS score",
          res.chips.status == "dropped" and res.chips.score is None)


def test_rounding_precision() -> None:
    print("\nRounding to match the published source")
    pillar = H.Pillar("P1", 1.0, [
        H.SubPillar("SP1", 1.0, leaves=[H.Leaf("X1", "X1", 0.5), H.Leaf("X2", "X2", 0.5)]),
    ])
    data = _fake(["X1", "X2"])
    res = chips.aggregate_country(data, "B", pillars=[pillar], method=scaling.METHOD_FULL)
    # X1 raw 2 -> full min-max (2-1)/(4-1) = 1/3 = 33.33… on the 0-100 scale; the
    # leaf is rounded to 1 dp (33.3), like the published spreadsheet's display.
    leaf = res.pillars[0].children[0].children[0]
    check("leaf rounded to 1 dp on the 0-100 scale", np.isclose(leaf.score * 100, 33.3, atol=1e-9))
    check("leaf carries no finer precision", np.isclose(leaf.score * 100, round(leaf.score * 100, 1)))
    # SP1 = avg(0.333, 0.333) = 0.333; the CHIPS score is rounded to 2 dp on 0-100.
    check("CHIPS rounded to 2 dp on 0-100",
          np.isclose(res.chips.score * 100, round(res.chips.score * 100, 2)))
    check("CHIPS = avg of the rounded leaves", np.isclose(res.chips.score * 100, 33.3, atol=1e-9))


def test_overrides_and_coverage() -> None:
    print("\nWhat-if overrides and coverage")
    pillars = [
        H.Pillar("P1", 0.2, [H.SubPillar("SP1", 1.0, leaves=[H.Leaf("C1", "C1", 1.0)])]),
        H.Pillar("P2", 0.2, [H.SubPillar("SP2", 1.0, leaves=[H.Leaf("C2", "C2", 1.0)])]),
        H.Pillar("P3", 0.2, [H.SubPillar("SP3", 1.0, leaves=[H.Leaf("C3", "C3", 1.0)])]),
        H.Pillar("P4", 0.2, [H.SubPillar("SP4", 1.0, leaves=[H.Leaf("C4", "C4", 1.0)])]),
        H.Pillar("P5", 0.2, [H.SubPillar("SP5", 1.0, leaves=[H.Leaf("C5", "C5", 1.0)])]),
    ]

    data2 = _fake(["C1", "C2", "C3", "C4", "C5"])
    _set_nan(data2, "D", "C1")
    res = chips.aggregate_country(data2, "D", pillars=pillars)
    check("missing C1 -> 4 of 5 pillars", res.coverage["pillars_present"] == 4)
    check("coverage = 80%", abs(res.coverage["coverage"] - 0.8) < 1e-9)
    check("4 indicators of 5 present", res.coverage["indicators_present"] == 4)

    res2 = chips.aggregate_country(data2, "D", pillars=pillars, override={"P1 · SP1": ("present", 0.5)})
    check("what-if present -> all 5 pillars", res2.coverage["pillars_present"] == 5)
    check("what-if present produces a score", res2.chips.status == "present")
    res3 = chips.aggregate_country(data2, "D", pillars=pillars, override={"P2 · SP2": ("absent", None)})
    check("what-if absent drops a pillar", res3.coverage["pillars_present"] == 3)

    res4 = chips.aggregate_country(data2, "D", pillars=pillars, fill_missing=0.5)
    check("fill_missing rescues everything",
          res4.chips.status == "present" and res4.coverage["pillars_present"] == 5)


# ---------------------------------------------------------------------------
# Hierarchy resolution
# ---------------------------------------------------------------------------

def test_hierarchy_resolution() -> None:
    print("\nHierarchy spec sanity")
    all_cols = set()
    for spec in H.HIERARCHY:
        for sp in spec["sub_pillars"]:
            groups = sp.get("internal_groups") or [{"indicators": sp["indicators"]}]
            for g in groups:
                for name, _w in g["indicators"]:
                    all_cols.add(H.COLUMN_ALIASES.get(name, name))
    pillars, unresolved = H.resolve_hierarchy(all_cols)
    check("all indicators resolve against their own aliases", not unresolved)
    check("5 pillars", len(pillars) == 5)
    check("pillar weights sum to 1", abs(sum(p.weight for p in pillars) - 1.0) < 1e-9)
    pillar_w = {p.name: p.weight for p in pillars}
    check("CHI pillars carry 25% each",
          np.allclose([pillar_w[n] for n in ["CONNECT", "HARNESS", "INNOVATE"]], 0.25))
    check("PS pillars carry 12.5% each",
          np.allclose([pillar_w[n] for n in ["PROTECT", "SUSTAINABILITY"]], 0.125))
    for p in pillars:
        check(f"{p.name} sub-pillar weights sum to 1",
              abs(sum(sp.weight for sp in p.sub_pillars) - 1.0) < 1e-9)
    leaves = H.all_leaves(pillars)
    check("58 leaf indicators", len(leaves) == 58)
    check("global leaf weights sum to 1",
          abs(sum(chips.leaf_global_weights(pillars).values()) - 1.0) < 1e-9)

    _bad, bad = H.resolve_hierarchy(["Nope", "Nope 2"])
    check("unresolvable names reported", len(bad) > 0)

    import copy
    dup = copy.deepcopy(H.HIERARCHY)
    dup[0]["sub_pillars"][0]["indicators"] = dup[0]["sub_pillars"][0]["indicators"] + [
        dup[0]["sub_pillars"][0]["indicators"][0]
    ]
    dup_cols = set()
    for spec in dup:
        for sp in spec["sub_pillars"]:
            groups = sp.get("internal_groups") or [{"indicators": sp["indicators"]}]
            for g in groups:
                for n, _w in g["indicators"]:
                    dup_cols.add(H.COLUMN_ALIASES.get(n, n))
    raised = False
    try:
        H.resolve_hierarchy(dup_cols, spec=dup)
    except ValueError:
        raised = True
    check("duplicate indicator names rejected", raised)


def test_zscore_scaling() -> None:
    print("\nZ-score scaling method")
    s = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0], index=["a", "b", "c", "d", "e"])
    z = scaling.z_score(s)
    mean, std = s.mean(), s.std(ddof=0)
    expected = 1.0 / (1.0 + np.exp(-(s - mean) / std))
    check("z-score matches manual logistic z", np.allclose(z, expected))
    check("z-scores in (0, 1)", bool(((z > 0) & (z < 1)).all()))
    check("median country maps to 0.5", abs(float(z.loc["c"]) - 0.5) < 1e-9)
    check("z-score ranks equal literal z ranks",
          bool(z.rank().equals(((s - mean) / std).rank())))

    flat = pd.Series([7.0, 7.0, 7.0, 7.0])
    check("constant column maps to neutral 0.5", np.allclose(scaling.z_score(flat), 0.5))

    s_missing = pd.Series([1.0, np.nan, 3.0, 4.0, 5.0], index=["a", "b", "c", "d", "e"])
    zm = scaling.z_score(s_missing)
    check("missing values dropped then re-aligned",
          "b" not in zm.index and "a" in zm.index and int(zm.notna().sum()) == 4)

    check("transform_series dispatches z-score",
          np.allclose(scaling.transform_series(s, scaling.METHOD_Z), z))

    for method in scaling.ALL_METHODS:
        out = scaling.transform_series(s, method).dropna()
        check(f"{method} scores finite and in [0, 1]",
              bool(np.isfinite(out).all()) and bool(((out >= 0) & (out <= 1)).all()))

    raised = False
    try:
        scaling.transform_series(s, "bogus")
    except ValueError:
        raised = True
    check("unknown method raises ValueError", raised)


def test_composite_scaling_comparison() -> None:
    print("\nComposite scaling comparison (full min-max vs z-score)")
    try:
        from core import loader
        # Regression guards below describe the published SIDE 2026 edition, so
        # pin the dataset rather than following the dashboard default year.
        data = loader.load_app_data(loader.sources_for("2026")["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (data file not found)")
        return

    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    check("every spec indicator maps to a real column", not unresolved)

    comp = rankings.composite_scaling_comparison(
        data, pillars, scaling.METHOD_FULL, scaling.METHOD_Z
    )
    check("one row per country", len(comp) == len(data.country_list))
    check("country names present", "Country" in comp.columns)
    for level in ["chips"] + rankings.PILLAR_COLUMNS:
        for suffix in ("_a", "_b", "_dscore", "_rank_a", "_rank_b", "_drank"):
            check(f"column {level}{suffix} exists", f"{level}{suffix}" in comp.columns)

    scored = comp.dropna(subset=["chips_a", "chips_b"])
    check("all countries scored under both methods",
          len(scored) == len(data.country_list))
    check("chips scores in [0, 1] under both",
          bool(((scored["chips_a"] >= 0) & (scored["chips_a"] <= 1)).all()) and
          bool(((scored["chips_b"] >= 0) & (scored["chips_b"] <= 1)).all()))
    check("dscore is absolute difference",
          np.allclose(scored["chips_dscore"],
                      (scored["chips_b"] - scored["chips_a"]).abs()))
    check("drank is absolute rank difference",
          bool((scored["chips_drank"] == (scored["chips_rank_b"] - scored["chips_rank_a"]).abs()).all()))
    check("ranks are 1..N for both methods",
          scored["chips_rank_a"].min() == 1 and scored["chips_rank_a"].max() == len(scored) and
          scored["chips_rank_b"].min() == 1 and scored["chips_rank_b"].max() == len(scored))

    # Regression guards: the composite CAN reorder countries even though each
    # indicator transform is monotone, and the biggest movers are stable.
    top = scored.sort_values("chips_dscore", ascending=False).head(1)
    check("top CHIPS diverger is Japan",
          top["Country"].iloc[0] == "Japan" and abs(top["chips_dscore"].iloc[0] - 0.305) < 0.02)

    harness = comp.dropna(subset=["HARNESS_a", "HARNESS_b"])
    check("top HARNESS diverger is Germany",
          harness.loc[harness["HARNESS_dscore"].idxmax(), "Country"] == "Germany")

    # Composite ranks are NOT guaranteed equal between methods (unlike a single
    # indicator) — the whole point of the scatter comparison.
    check("composite ranks can differ between methods",
          int(scored["chips_drank"].max()) > 0)

    # Pillar ranks must be *within that pillar* (published convention: rounded
    # to 2 dp on the 0-100 scale before ranking), not the overall CHIPS rank.
    for level in rankings.PILLAR_COLUMNS:
        sub = comp.dropna(subset=[f"{level}_a"])
        expected_a = (sub[f"{level}_a"] * 100).round(2) / 100
        expected_a = expected_a.rank(ascending=False, method="min").astype(int)
        check(f"{level} rank_a orders by {level} score",
              bool((sub[f"{level}_rank_a"].astype(int) == expected_a.values).all()))


# ---------------------------------------------------------------------------
# Custom framework (Create Your Own CHIPS)
# ---------------------------------------------------------------------------

def _two_pillar_spec(p1_weight: float) -> list[dict]:
    return [
        {"name": "P1", "weight": p1_weight, "sub_pillars": [
            {"name": "SP1", "weight": 1.0, "indicators": [("X1", None), ("X2", None)]},
        ]},
        {"name": "P2", "weight": 1.0 - p1_weight, "sub_pillars": [
            {"name": "SP2", "weight": 1.0, "indicators": [("Y1", None), ("Y2", None)]},
        ]},
    ]


def _polarised_data() -> _FakeData:
    """A strong on pillar 1, C strong on pillar 2, B average everywhere."""
    return _FakeData(pd.DataFrame({
        "Country": ["A", "B", "C"],
        "X1": [10.0, 5.0, 1.0],
        "X2": [10.0, 7.0, 1.0],
        "Y1": [1.0, 5.0, 10.0],
        "Y2": [1.0, 5.0, 10.0],
    }))


def test_spec_digest() -> None:
    print("\nSpec digest (custom framework cache keys)")
    s1 = _two_pillar_spec(0.5)
    s2 = _two_pillar_spec(0.5)
    s3 = _two_pillar_spec(0.8)
    check("identical specs share a digest", H.spec_digest(s1) == H.spec_digest(s2))
    check("different weights give different digests", H.spec_digest(s1) != H.spec_digest(s3))
    check("digest is short and stable", len(H.spec_digest(s1)) == 32)


def test_custom_framework_weights() -> None:
    print("\nCustom framework weights shift scores")
    data = _polarised_data()
    spec_default = _two_pillar_spec(0.5)
    spec_custom = _two_pillar_spec(0.8)

    p_def, _ = H.resolve_hierarchy(data.numeric_df.columns, spec=spec_default)
    p_cus, _ = H.resolve_hierarchy(data.numeric_df.columns, spec=spec_custom)
    base = chips.chips_table(data, pillars=p_def, method=scaling.METHOD_FULL)
    cust = chips.chips_table(data, pillars=p_cus, method=scaling.METHOD_FULL)

    check("pillar weights normalised to 1",
          abs(sum(p.weight for p in p_cus) - 1.0) < 1e-9)
    a_base = float(base.loc[base["Country"] == "A", "chips"].iloc[0])
    a_cust = float(cust.loc[base["Country"] == "A", "chips"].iloc[0])
    c_base = float(base.loc[base["Country"] == "C", "chips"].iloc[0])
    c_cust = float(cust.loc[base["Country"] == "C", "chips"].iloc[0])
    check("baseline: A and C tie at 0.5",
          abs(a_base - 0.5) < 1e-9 and abs(c_base - 0.5) < 1e-9)
    check("raising P1 lifts A (strong on P1)",
          abs(a_cust - 0.8) < 1e-9)
    check("raising P1 sinks C (weak on P1)",
          abs(c_cust - 0.2) < 1e-9)


def test_custom_framework_removal() -> None:
    print("\nCustom framework membership (removing an indicator)")
    data = _polarised_data()
    spec = _two_pillar_spec(0.5)
    p_full, _ = H.resolve_hierarchy(data.numeric_df.columns, spec=_two_pillar_spec(0.5))
    full = chips.chips_table(data, pillars=p_full, method=scaling.METHOD_FULL)
    # Drop X2 from P1 entirely; its weight must redistribute to X1.
    spec[0]["sub_pillars"][0]["indicators"] = [("X1", None)]
    pillars, _ = H.resolve_hierarchy(data.numeric_df.columns, spec=spec)
    table = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_FULL)
    check("3 leaves after removal", len(H.all_leaves(pillars)) == 3)
    b_before = float(full.loc[full["Country"] == "B", "chips"].iloc[0])
    b_after = float(table.loc[table["Country"] == "B", "chips"].iloc[0])
    check("removal changes B's score", abs(b_before - b_after) > 1e-9)
    # B's X1 is at 4/9 (min 1, max 10) and P2 at 4/9; weighted 50/50. The leaf
    # is rounded to 1 dp on the 0-100 scale (4/9 -> 44.4 -> 0.444).
    check("B reweighted to X1 alone",
          abs(b_after - round(4 / 9 * 100, 1) / 100) < 1e-9)


def test_rank_delta_table() -> None:
    print("\nRank delta table")
    base = pd.DataFrame({"Country": ["A", "B", "C"], "chips": [0.9, 0.6, 0.3], "rank": [1, 2, 3]})
    cust = pd.DataFrame({"Country": ["A", "B", "C"], "chips": [0.3, 0.6, 0.9], "rank": [3, 2, 1],
                         "P1": [0.1, 0.6, 0.9]})
    d = rankings.rank_delta_table(base, cust, pillar_names=["P1"])
    d = d.reset_index().rename(columns={"index": "Country"})
    a = d[d["Country"] == "A"].iloc[0]
    check("Δrank positive when slipping", int(a["Δrank"]) == 2)
    check("Δchips reflects score drop", abs(a["Δchips"] + 0.6) < 1e-9)
    check("custom pillar column carried", float(a["custom_P1"]) == 0.1)
    check("sorted most improved first", d["Δrank"].iloc[0] < d["Δrank"].iloc[-1])


def test_validate_spec_totals() -> None:
    print("\nWeight totals must equal 100% at every level")
    ok_spec = _two_pillar_spec(0.5)
    check("valid spec has no issues", H.validate_spec_totals(ok_spec) == [])

    # Pillars that do not sum to 1.
    bad_pillars = _two_pillar_spec(0.5)
    bad_pillars[0]["weight"] = 0.6
    bad_pillars[1]["weight"] = 0.3
    issues = H.validate_spec_totals(bad_pillars)
    check("pillar total flagged", any(i["level"] == "pillars" for i in issues))

    # An indicator group that does not sum to 1 (None counts as 1.0).
    bad_group = _two_pillar_spec(0.5)
    bad_group[0]["sub_pillars"][0]["indicators"] = [("X1", 0.5), ("X2", None)]
    issues = H.validate_spec_totals(bad_group)
    check("indicator group flagged", any(
        i["level"] == "indicators" and "SP1" in i["path"] for i in issues))

    # All-equal (every weight None) and empty groups are valid.
    equal = _two_pillar_spec(0.5)
    check("all-equal groups skipped", H.validate_spec_totals(equal) == [])
    empty = _two_pillar_spec(0.5)
    empty[0]["sub_pillars"][0]["indicators"] = []
    check("empty groups skipped", H.validate_spec_totals(empty) == [])

    # Rounding within tolerance is accepted.
    roundy = _two_pillar_spec(0.5)
    roundy[0]["sub_pillars"][0]["indicators"] = [("X1", 1 / 3), ("X2", 1 / 3), ("Y1", 1 / 3)]
    check("1/3 x 3 accepted within tolerance", H.validate_spec_totals(roundy) == [])


def test_rescale_on_drop() -> None:
    print("\nIndicator table auto-scales a group to 100% when it loses a member")
    from views.framework_editor import _rescale_groups_after_edit

    # Dropping one of two equal members scales the survivor to 100%.
    spec = _two_pillar_spec(0.5)
    prev = copy.deepcopy(spec)
    spec[0]["sub_pillars"][0]["indicators"] = [("X1", 0.5)]
    out = _rescale_groups_after_edit(prev, spec)
    inds = out[0]["sub_pillars"][0]["indicators"]
    check("survivor scaled to 100%",
          len(inds) == 1 and abs(inds[0][1] - 1.0) < 1e-9)

    # Dropping one of three unequal members rescales the pair to 50/50.
    spec2 = _two_pillar_spec(0.5)
    spec2[0]["sub_pillars"][0]["indicators"] = [("X1", 0.33), ("X2", 0.33), ("X3", 0.34)]
    prev2 = copy.deepcopy(spec2)
    spec2[0]["sub_pillars"][0]["indicators"] = [("X1", 0.33), ("X2", 0.33)]
    out2 = _rescale_groups_after_edit(prev2, spec2)
    inds2 = out2[0]["sub_pillars"][0]["indicators"]
    check("pair rescaled proportionally",
          len(inds2) == 2 and all(abs(w - 0.5) < 1e-9 for _n, w in inds2))

    # A group that only grew keeps its raw (entered) weights untouched.
    spec3 = _two_pillar_spec(0.5)
    prev3 = copy.deepcopy(spec3)
    spec3[0]["sub_pillars"][0]["indicators"] = [("X1", 0.5), ("X2", 0.25)]
    out3 = _rescale_groups_after_edit(prev3, spec3)
    inds3 = out3[0]["sub_pillars"][0]["indicators"]
    check("growing a group does not rescale",
          len(inds3) == 2 and abs(inds3[0][1] - 0.5) < 1e-9 and abs(inds3[1][1] - 0.25) < 1e-9)

    # INNOVATE · AI internal groups rescale the same way; untouched groups stay.
    ai = [{"name": "P", "weight": 1.0, "sub_pillars": [
        {"name": "AI", "is_ai": True, "internal_groups": [
            {"name": "Research", "weight": 0.5, "indicators": [("A1", 0.5), ("A2", 0.5)]},
            {"name": "Investment & commercial", "weight": 0.5,
             "indicators": [("B1", 1 / 3), ("B2", 1 / 3), ("B3", 1 / 3)]},
        ]},
    ]}]
    prev_ai = copy.deepcopy(ai)
    ai[0]["sub_pillars"][0]["internal_groups"][1]["indicators"] = [("B1", 1 / 3), ("B2", 1 / 3)]
    out_ai = _rescale_groups_after_edit(prev_ai, ai)
    grp = out_ai[0]["sub_pillars"][0]["internal_groups"][1]["indicators"]
    check("AI internal group rescaled on drop",
          len(grp) == 2 and all(abs(w - 0.5) < 1e-9 for _n, w in grp))
    res = out_ai[0]["sub_pillars"][0]["internal_groups"][0]["indicators"]
    check("untouched AI group keeps weights",
          all(abs(w - 0.5) < 1e-9 for _n, w in res))


def test_indicator_overrides() -> None:
    print("\nPer-country indicator score overrides")
    data = _polarised_data()
    pillars, _ = H.resolve_hierarchy(data.numeric_df.columns, spec=_two_pillar_spec(0.5))
    base = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_FULL)
    c_base = float(base.loc[base["Country"] == "C", "chips"].iloc[0])
    check("baseline C at 0.5", abs(c_base - 0.5) < 1e-9)

    # Override C's weak P1 indicator -> CHIPS rises.
    ov = {"C": {"X1": 0.9}}
    custom = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_FULL,
                               indicator_overrides=ov)
    c_new = float(custom.loc[custom["Country"] == "C", "chips"].iloc[0])
    check("override lifts C's score", abs(c_new - 0.725) < 1e-9)
    for other in ["A", "B"]:
        check(f"override does not touch {other}",
              float(custom.loc[custom["Country"] == other, "chips"].iloc[0])
              == float(base.loc[base["Country"] == other, "chips"].iloc[0]))

    # Overriding a missing indicator fills the gap (coverage rises).
    d2 = _polarised_data()
    d2.numeric_df.loc[d2.numeric_df["Country"] == "A", "Y1"] = np.nan
    res = chips.aggregate_country(d2, "A", pillars=pillars, method=scaling.METHOD_FULL)
    check("coverage drops without the value", abs(res.coverage["coverage"] - 0.75) < 1e-9)
    res2 = chips.aggregate_country(d2, "A", pillars=pillars, method=scaling.METHOD_FULL,
                                   indicator_overrides={"A": {"Y1": 0.7}})
    check("override fills the gap", abs(res2.coverage["coverage"] - 1.0) < 1e-9)

    def _reason(node, name):
        for c in node.children:
            if c.kind == "indicator" and c.name == name:
                return c.reason
            r = _reason(c, name)
            if r:
                return r
        return None

    check("overridden indicator marked", _reason(res2.chips, "Y1") == "your override (0.70)")

    # A stale override key (indicator no longer a column) is ignored, not fatal.
    stale = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_FULL,
                              indicator_overrides={"A": {"not_a_column": 0.5}})
    check("stale override keys ignored", len(stale) == len(data.country_list))


# ---------------------------------------------------------------------------
# Real-data integration
# ---------------------------------------------------------------------------

def test_real_data() -> None:
    print("\nReal dataset integration")
    try:
        from core import loader
        # The treemap node count is a SIDE 2026 regression guard; pin it.
        data = loader.load_app_data(loader.sources_for("2026")["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (data file not found)")
        return

    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    check("every spec indicator maps to a real column", not unresolved)

    table = chips.chips_table(data, pillars=pillars)
    check("one row per country", len(table) == len(data.country_list))
    scored = table.dropna(subset=["chips"])
    check("chips scores in [0, 1]", bool(((scored["chips"] >= 0) & (scored["chips"] <= 1)).all()))
    check("ranks are 1..N", scored["rank"].min() == 1 and scored["rank"].max() == len(scored))
    check("coverage in [0, 1]", bool(((table["coverage"] >= 0) & (table["coverage"] <= 1)).all()))
    # Regression: the default (SCORE_METHOD=z-score) must equal an explicit
    # z-score call, so the dashboard's default selection drives the engine.
    explicit = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_Z)
    check("default chips_table equals explicit z-score method",
          bool(np.allclose(table["chips"], explicit["chips"], equal_nan=True)))
    table_z = chips.chips_table(data, pillars=pillars, method=scaling.METHOD_Z)
    scored_z = table_z.dropna(subset=["chips"])
    check("CHIPS under z-score stays in [0, 1]",
          bool(((scored_z["chips"] >= 0) & (scored_z["chips"] <= 1)).all()))
    check("all scored countries keep 3-5 pillars",
          bool(scored["pillars_present"].between(3, 5).all()))
    for pillar_name in ["CONNECT", "HARNESS", "INNOVATE", "PROTECT", "SUSTAINABILITY"]:
        vals = table[pillar_name].dropna()
        check(f"{pillar_name} scores in [0, 1]", bool(((vals >= 0) & (vals <= 1)).all()))

    res = chips.aggregate_country(data, "India", pillars=pillars)
    check("India aggregates", res.chips.status == "present" and res.chips.score is not None)

    frames = chips.tree_to_frame(res.chips, chips.leaf_global_weights(pillars))
    check("treemap root weight is 1.0",
          abs(frames.loc[frames.kind == "chips", "weight"].iloc[0] - 1.0) < 1e-9)


# ---------------------------------------------------------------------------
# Year registry + cross-year column drift
# ---------------------------------------------------------------------------

def test_year_registry_and_drift() -> None:
    print("\nYear registry and cross-year column drift")
    from core import loader
    from core.columns import canonical_key

    # canonical_key strips embedded year / quarter ranges but keeps real numbers.
    check("canonical_key strips patent years",
          canonical_key("Patents filed (2000-2024) in Smart Grids")
          == "patents filed in smart grids")
    check("canonical_key strips quarter range",
          canonical_key("Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)")
          == "total number of email leaks quarterly average")
    check("canonical_key keeps 2-digit ranges",
          "16 64" in canonical_key(
              "Number of internet users (16-64 years) using social media for work related activities"))
    check("canonical_key keeps 4-digit amounts",
          "1000" in canonical_key(
              "Number of mobile money and internet banking transactions per 1000 adults"))

    # Registered years are pre-declared; only years with files are available.
    check("2024/2025/2026/2027 pre-registered",
          set(loader.DATASET_YEARS) == {"2024", "2025", "2026", "2027"})
    check("available years is a subset of registered years",
          set(loader.available_years()).issubset(set(loader.DATASET_YEARS)))
    check("2024 is available (data file present)",
          "2024" in loader.available_years())
    check("2026 is available (data file present)",
          "2026" in loader.available_years())
    check("2027 is available (data files present)",
          "2027" in loader.available_years())
    check("2027 has both score variants",
          set(loader.sources_for("2027")) == {"Relative", "Absolute"})
    check("unregistered year has no sources", loader.sources_for("2028") == {})
    check("default year is 2027", loader.default_year() == "2027")
    check("default year is available",
          loader.default_year() in loader.available_years())

    # A relative file with shifted year ranges still maps to canonical headers.
    shifted_rel = loader._relative_rename_map([
        "Patents filed (2000-2024) in Smart Grids as a % of enabling tech patents",
        "Patents filed (2000-2025) in Smart Grids as a % of enabling tech patents",
        "Total number of email leaks (Quarterly average) (2023 Q3 - 2026 Q3)",
        "Brand new indicator not in the map",
    ])
    check("shifted relative patent maps to canonical",
          shifted_rel.get("Patents filed (2000-2024) in Smart Grids as a % of enabling tech patents")
          == "Patents filed (2000-2024) in Smart Grids")
    check("2027 relative patent maps to canonical",
          shifted_rel.get("Patents filed (2000-2025) in Smart Grids as a % of enabling tech patents")
          == "Patents filed (2000-2024) in Smart Grids")
    check("shifted relative email leaks maps to canonical",
          shifted_rel.get("Total number of email leaks (Quarterly average) (2023 Q3 - 2026 Q3)")
          == "Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)")
    check("unknown relative column left untouched",
          "Brand new indicator not in the map" not in shifted_rel)

    # An absolute file with shifted year ranges still resolves in the hierarchy.
    drifted_cols = [
        "Patents filed (2000-2025) in Smart Grids",
        "Patents filed (2000-2025) in Information/Communication Technologies for Electromobility",
        "Total number of email leaks (Quarterly average) (2023 Q3 - 2026 Q3)",
    ]
    pillars, _ = H.resolve_hierarchy(drifted_cols)
    resolved = {leaf.column for leaf in H.all_leaves(pillars) if leaf.column}
    check("drifted patent Smart Grids resolves",
          "Patents filed (2000-2025) in Smart Grids" in resolved)
    check("drifted email leaks resolves",
          "Total number of email leaks (Quarterly average) (2023 Q3 - 2026 Q3)" in resolved)

    # Friendly names / direction survive the same drift.
    check("friendly name survives year drift",
          loader.resolve_friendly_name(
              "Patents filed (2000-2025) in Smart Grids") == "Smart-grid patents (2000-2024)")
    check("higher-is-better survives year drift",
          loader.resolve_higher_is_better(
              "Total number of email leaks (Quarterly average) (2023 Q3 - 2026 Q3)") is False)


def test_2025_country_names() -> None:
    print("\n2025 country-name normalisation (World Bank names -> canonical)")
    from components import country_names
    from core import loader
    try:
        path = loader.DATA_DIR / "SIDE 2025 - Absolute.csv"
        data = loader.load_app_data(path)
    except (FileNotFoundError, KeyError):
        print("  skip (2025 data file not found or malformed)")
        return

    countries = set(data.country_list)
    # World Bank raw spellings must be replaced by canonical names.
    for raw_name in ["Egypt, Arab Rep.", "Russia", "South Korea", "Turkey",
                     "United States", "Iran, Islamic Rep.", "Hong Kong SAR, China"]:
        check(f"2025 raw name '{raw_name}' normalised away", raw_name not in countries)
    for canon in ["Egypt", "Russian Federation", "Republic of Korea", "Türkiye",
                  "United States of America", "Iran", "Hong Kong SAR"]:
        check(f"2025 canonical name '{canon}' present", canon in countries)

    # Every country present in the data must resolve to an ISO-3 code, so none
    # silently vanish from the world map.
    unmapped = [c for c in data.country_list if c not in country_names.COUNTRY_TO_ISO3]
    check("every 2025 country maps to an ISO-3 code", not unmapped,
          f"unmapped: {unmapped}")


def test_2027_extension() -> None:
    print("\n2027 edition extension (NCSI + new Harness indicators)")
    from core import loader
    try:
        data = loader.load_app_data(loader.sources_for("2027")["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (2027 data file not found or malformed)")
        return

    pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
    check("2027 spec has no unresolved names", not unresolved)
    check("2027 spec has 65 leaves (adds 9, retires 2)",
          len(H.all_leaves(pillars)) == 65)

    def sub(pillar_name, sub_name):
        for pillar in pillars:
            if pillar.name == pillar_name:
                for sp in pillar.sub_pillars:
                    if sp.name == sub_name:
                        return sp
        return None

    protect = next(p for p in pillars if p.name == "PROTECT")
    names = [leaf.name for leaf in protect.sub_pillars[0].leaves]
    check("2027 PROTECT is flat", H.is_flat_pillar(protect))
    check("PROTECT has no sub-pillar keys", not any(
        key.startswith("PROTECT · ") for key in H.sub_pillar_keys(pillars)))
    check("NCSI is in PROTECT", "NCSI Index Score" in names)
    check("Secure servers is not in 2027 PROTECT",
          "Number of Secure servers" not in names, str(names))
    protect_carried = {
        "Safety and security",
        "Responsible AI - Conference Submissions on RAI Topics (Total)",
        "Public trust score",
    }
    check("PROTECT has eight weights totalling one",
          len(names) == 8
          and abs(sum(leaf.weight for leaf in protect.sub_pillars[0].leaves) - 1) < 1e-12)
    check("PROTECT carried-forward weights are halved",
          all(abs(leaf.weight - (1 / 13 if leaf.name in protect_carried else 2 / 13)) < 1e-12
              for leaf in protect.sub_pillars[0].leaves))
    table = chips.chips_table(data, pillars=pillars, include_subpillars=True)
    check("chips_table omits the flat PROTECT container",
          not any(col.startswith("PROTECT · ") for col in table.columns))
    res = chips.aggregate_country(data, "India", pillars=pillars)
    frame = chips.tree_to_frame(res.chips, chips.leaf_global_weights(pillars))
    check("treemap has no PROTECT sub-pillar level",
          not ((frame["kind"] == "subpillar") & (frame["label"] == "PROTECT")).any())

    access = sub("CONNECT", "Access")
    access_names = [leaf.name for leaf in access.leaves]
    check("gender gap is in CONNECT · Access",
          "Gender gap in internet use" in access_names, str(access_names))
    check("Access has five equal weights",
          np.allclose([leaf.weight for leaf in access.leaves], 1 / 5))
    check("gender gap is inverted (lower is better)",
          data.higher_is_better.get(
              "Gender gap - Number of women that need to use the internet "
              "(or stop using the internet, if negative) to achieve parity in "
              "internet penetration rate") is False)

    apps = sub("HARNESS", "Apps and platform")
    apps_names = [leaf.name for leaf in apps.leaves]
    check("Online Services Index is in HARNESS · Apps and platform",
          "Online Services Index" in apps_names)
    check("Apps and platform has seven weights totalling one",
          len(apps.leaves) == 7
          and abs(sum(leaf.weight for leaf in apps.leaves) - 1) < 1e-12)
    check("carried-forward Consumer Spend has half weight",
          all(abs(leaf.weight - (
              1 / 13 if leaf.name == "Consumer Spend on Mobile Apps (millions USD)"
              else 2 / 13)) < 1e-12 for leaf in apps.leaves))

    real = sub("HARNESS", "Real Economy")
    real_names = [leaf.name for leaf in real.leaves]
    check("digitally delivered imports is in Real Economy",
          "Digitally delivered services (imports)" in real_names)
    check("ICT Goods imports is in Real Economy",
          "ICT Goods imports" in real_names)
    check("ICT Goods exports is in Real Economy",
          "ICT Goods exports" in real_names)
    check("digitally delivered net exports is not in the framework",
          not any("Net exports" in name for name in real_names))
    check("Real Economy has equal weights",
          np.allclose([leaf.weight for leaf in real.leaves], 1 / 5))

    ai = sub("HARNESS", "AI")
    ai_names = [leaf.name for leaf in ai.leaves]
    check("AI Human Capital is not in HARNESS · AI",
          "AI Human Capital" not in ai_names)
    check("Availability zones is in HARNESS · AI",
          "Availability zones hosting high AI capability (Tier 1) GPUs" in ai_names)
    check("AI tech-cycle exposure is in HARNESS · AI",
          "AI tech cycle trade exposure (% of GDP)" in ai_names)
    check("vibrancy skill penetration retired for 2027",
          "AI Skilled population (vibrancy)" not in ai_names)
    check("HARNESS · AI has five weights totalling one",
          len(ai.leaves) == 5
          and abs(sum(leaf.weight for leaf in ai.leaves) - 1) < 1e-12)
    check("carried-forward Open Data has half weight",
          all(abs(leaf.weight - (
              1 / 9 if leaf.name == "Open Data score" else 2 / 9)) < 1e-12
              for leaf in ai.leaves))

    sustain = sub("SUSTAINABILITY", "Sustainability")
    sustain_names = [leaf.name for leaf in sustain.leaves]
    check("water-stress exposure is in SUSTAINABILITY",
          "Data-centre water-stress exposure (0-100)" in sustain_names)
    sustain_carried = {
        "E-waste generated (kg per capita)",
        "Share of energy startups that are digital",
        "Renewable energy share of electricity production (%)",
        "Average Annual Loss by Climate (USD million)",
    }
    check("SUSTAINABILITY has seven weights totalling one",
          len(sustain.leaves) == 7
          and abs(sum(leaf.weight for leaf in sustain.leaves) - 1) < 1e-12)
    check("SUSTAINABILITY carried-forward weights are halved",
          all(abs(leaf.weight - (
              1 / 10 if leaf.name in sustain_carried else 2 / 10)) < 1e-12
              for leaf in sustain.leaves))
    from core import loader
    check("water-stress exposure is lower-is-better",
          loader.resolve_higher_is_better(
              "Data-centre water-stress exposure (0-100)") is False)

    # Carried-forward provenance: declared, matching the source year, and
    # surfaced on the result tree.
    carried = getattr(data, "carried_forward", {})
    expected_cf = {
        "Compute capacity",
        "AI Research and Development- score",
        "Newly Funded AI Companies",
        "Public trust score",
        "Safety and security",
        "Open Data Score",
        "AAL by Climate (Million USD) for the Telecom Sector- Existing Climate",
        "Consumer Spend on Mobile Apps (millions USD)",
        "Responsible AI - Conference Submissions on RAI Topics (Total)",
        "E-waste generated (million kg)",
        "Total renewable energy production (GWh)",
        "Number of energy and digital startups",
    }
    check("2027 carried-forward columns are declared", expected_cf <= set(carried))
    check("carried-forward columns point at 2026",
          all(carried.get(col) == "2026" for col in expected_cf))

    manifest = pd.read_csv(
        loader.CARRY_FORWARD_DIR / "2027" / "carried-forward.csv",
        keep_default_na=False,
    )
    all_country = set(
        manifest.loc[manifest["scope"].str.strip().str.lower() == "all", "indicator"]
    )
    partial = set(
        manifest.loc[manifest["scope"].str.strip().str.lower() != "all", "indicator"]
    )
    cut_columns = set(H.CARRIED_FORWARD_WEIGHT_CUT_2027.values())
    check("weight-cut list matches all-country carry-forwards",
          cut_columns == all_country,
          f"cut-only={sorted(cut_columns - all_country)}, missing={sorted(all_country - cut_columns)}")
    check("VC carry-forward is excluded from the weight cut",
          bool(partial) and not (partial & cut_columns), str(partial))

    connect_ai = sub("CONNECT", "AI")
    check("CONNECT · AI carried-forward Compute capacity has half weight",
          all(abs(leaf.weight - (
              1 / 5 if leaf.name == "Compute capacity (Govt readiness)" else 2 / 5
          )) < 1e-12 for leaf in connect_ai.leaves))

    innovate_ai = sub("INNOVATE", "AI")
    research = next(g for g in innovate_ai.groups if g.name == "Research")
    investment = next(g for g in innovate_ai.groups if g.name == "Investment & commercial")
    check("INNOVATE AI Research carried-forward weight is halved",
          all(abs(leaf.weight - (
              1 / 3 if leaf.name == "AI Research and Development- score" else 2 / 3
          )) < 1e-12 for leaf in research.leaves))
    check("INNOVATE AI Investment carried-forward weight is halved",
          all(abs(leaf.weight - (
              1 / 5 if leaf.name == "Newly Funded AI Companies per LLC company" else 2 / 5
          )) < 1e-12 for leaf in investment.leaves))

    d27 = data.numeric_df.set_index("Country")
    d26 = loader.load_app_data(loader.sources_for("2026")["Absolute"]).numeric_df.set_index("Country")
    # 2027 corrects the Consumer Spend unit (thousands -> canonical millions,
    # ADR 0012); the frozen 2026 file keeps the old scale, so compare after
    # applying the 1000x unit correction.
    unit_corrections = {"Consumer Spend on Mobile Apps (millions USD)": 1000.0}
    mismatched = []
    for col in sorted(expected_cf - {"Number of energy and digital startups"}):
        joined = d27[[col]].join(d26[[col]], rsuffix="_26").dropna()
        factor = unit_corrections.get(col, 1.0)
        if not np.allclose(joined[col] * factor, joined[col + "_26"], rtol=1e-9, atol=1e-9):
            mismatched.append(col)
    check("carried-forward values equal the 2026 source", not mismatched,
          f"mismatched: {mismatched}")

    # Energy start-ups was carried forward at 2026 vintage but seven countries
    # have corrected shares/products (ADR 0031).  The other 63 populated
    # countries match the published 2026 values at their 2-dp rounding.
    energy_col = "Number of energy and digital startups"
    energy_corrected = {
        "New Zealand": 0.18,
        "Portugal": 1.00,
        "Republic of Korea": 0.11,
        "Romania": 4.23,
        "Saudi Arabia": 1.07,
        "Singapore": 3.68,
        "South Africa": 2.21,
    }
    energy_joined = d27[[energy_col]].join(d26[[energy_col]], rsuffix="_26")
    unchanged = energy_joined.drop(index=list(energy_corrected)).dropna()
    check("energy-startup carry-forward matches 2026 outside the 7 corrections",
          len(unchanged) == 63
          and all(
              round(float(value), 2) == float(published)
              for value, published in zip(
                  unchanged[energy_col], unchanged[energy_col + "_26"]
              )
          ))
    check("energy-startup corrections match the corrected workbook (2 dp)",
          all(
              round(float(energy_joined.at[country, energy_col]), 2) == value
              for country, value in energy_corrected.items()
          ))
    check("Costa Rica energy-startup values stay blank",
          bool(pd.isna(energy_joined.at["Costa Rica", energy_col]))
          and bool(pd.isna(energy_joined.at["Costa Rica", energy_col + "_26"])))

    def _walk(node):
        yield node
        for child in node.children:
            yield from _walk(child)

    result = chips.aggregate_country(data, "India", pillars=pillars)
    flagged = {n.name for n in _walk(result.chips)
               if n.kind == "indicator" and n.carried_forward}
    check("carried-forward flag reaches the result tree",
          "Public trust score" in flagged, f"flagged: {sorted(flagged)}")

    # Earlier editions must keep the baseline (58 leaves) and no NCSI.
    baseline, _ = H.resolve_hierarchy(["Price of mobile data and voice basket (HC) PPP"])
    check("non-2027 columns keep the 58-leaf baseline",
          len(H.all_leaves(baseline)) == 58)
    check("baseline has no NCSI",
          "NCSI Index Score" not in [leaf.name for leaf in H.all_leaves(baseline)])
    check("baseline keeps Secure servers for earlier editions",
          "Number of Secure servers" in [leaf.name for leaf in H.all_leaves(baseline)])


def test_empty_edition_chips() -> None:
    print("\nEmpty edition (no CHIPS indicators scored) still yields numeric columns")
    from core import loader
    try:
        paths = loader.sources_for("2027")
        if set(paths) != {"Relative", "Absolute"}:
            print("  skip (2027 data files not found)")
            return
        data = copy.deepcopy(loader.load_app_data(paths["Absolute"]))
    except (FileNotFoundError, KeyError):
        print("  skip (2027 data file not found or malformed)")
        return

    # Blank every indicator value so the edition behaves like an empty sheet,
    # while keeping the columns (and therefore the resolved hierarchy).
    for column in data.numeric_df.columns:
        if column != "Country":
            data.numeric_df[column] = np.nan

    pillars, _ = H.resolve_hierarchy(data.numeric_df.columns)
    table = chips.chips_table(data, pillars=pillars)

    # When no country scores, the column must still be float (NaN), not object
    # full of None -- otherwise ``Series.round`` raises TypeError.
    check("empty edition chips column is numeric", pd.api.types.is_float_dtype(table["chips"]))
    check("empty edition has no scored countries", int(table["chips"].notna().sum()) == 0)
    for pillar in pillars:
        check(f"empty edition '{pillar.name}' column is numeric",
              pd.api.types.is_float_dtype(table[pillar.name]))
    try:
        table["chips"].round(3)
        check("empty edition chips column can be rounded", True)
    except TypeError as exc:
        check("empty edition chips column can be rounded", False, str(exc))


def test_cross_dataset_pillars() -> None:
    """The combined view resolves the hierarchy per dataset (ADR 0018)."""
    print("\nCombined view: per-dataset hierarchy resolution")
    from core import loader

    for year in ("2026", "2027"):
        try:
            paths = loader.sources_for(year)
        except (FileNotFoundError, KeyError):
            print(f"  skip {year} (data files not found)")
            continue
        if set(paths) != {"Relative", "Absolute"}:
            print(f"  skip {year} (data files not found)")
            continue

        abs_data = loader.load_app_data(paths["Absolute"])
        rel_data = loader.load_app_data(paths["Relative"])
        abs_pillars, _ = H.resolve_hierarchy(abs_data.numeric_df.columns)
        rel_pillars, _ = H.resolve_hierarchy(rel_data.numeric_df.columns)

        # The blend zips pillar/child structures, so both sides must be identical.
        abs_leaves = [(leaf.name, round(leaf.weight, 12)) for leaf in H.all_leaves(abs_pillars)]
        rel_leaves = [(leaf.name, round(leaf.weight, 12)) for leaf in H.all_leaves(rel_pillars)]
        check(f"{year}: Relative and Absolute share the same leaves and weights",
              abs_leaves == rel_leaves)

        # The bug behind ADR 0018: reusing the Absolute-resolved leaves on the
        # Relative frame must fall back to missing values, never raise.
        try:
            chips.chips_table(rel_data, pillars=abs_pillars)
            check(f"{year}: Absolute-resolved pillars on the Relative frame do not raise", True)
        except KeyError as exc:  # pragma: no cover - regression detail
            check(f"{year}: Absolute-resolved pillars on the Relative frame do not raise",
                  False, f"KeyError({exc})")

        # Absent columns must land as all-missing scores, not borrowed values.
        score = chips.score_matrix(rel_data, abs_pillars)
        absent_names = [leaf.name for leaf in H.all_leaves(abs_pillars)
                        if leaf.column and leaf.column not in rel_data.numeric_df.columns]
        check(f"{year}: columns absent from the Relative frame score as missing",
              all(score[name].isna().all() for name in absent_names),
              f"absent: {absent_names}")

        bad = [leaf.column for leaf in H.all_leaves(rel_pillars)
               if leaf.column and leaf.column not in rel_data.numeric_df.columns]
        check(f"{year}: Relative pillars resolve to columns the Relative frame carries",
              not bad, f"missing: {bad}")

        rel_table = chips.chips_table(rel_data, pillars=rel_pillars)
        abs_table = chips.chips_table(abs_data, pillars=abs_pillars)
        check(f"{year}: both base runs score countries",
              bool(rel_table["chips"].notna().any()) and bool(abs_table["chips"].notna().any()))
        blended = blend.blended_chips_table(rel_table, abs_table)
        check(f"{year}: the blend produces scores", bool(blended["chips"].notna().any()))

        if year == "2027":
            exports = next(leaf for leaf in H.all_leaves(rel_pillars)
                           if leaf.name == "Digitally delivered services (exports)")
            check("2027: Relative exports resolves to a Relative column",
                  exports.column is not None
                  and exports.column in rel_data.numeric_df.columns,
                  f"column={exports.column!r}")
            check("2027: Relative exports carries values",
                  exports.column is not None
                  and bool(rel_data.numeric_df[exports.column].notna().any()))

        if year == "2026":
            lc = next(leaf for leaf in H.all_leaves(rel_pillars)
                      if leaf.name == "Price of mobile data and voice basket (LC) PPP")
            check("2026: frozen Relative LC stays unresolved (ADR 0017)",
                  lc.column is None, f"column={lc.column!r}")


def test_ai_investment_label_units() -> None:
    print("\nAI private investment label carries the right unit per base (ADR 0022)")
    from core import loader
    try:
        paths = loader.sources_for("2027")
        if set(paths) != {"Relative", "Absolute"}:
            print("  skip (2027 data files not found)")
            return
        rel = loader.load_app_data(paths["Relative"])
        absolute = loader.load_app_data(paths["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (2027 data file not found or malformed)")
        return

    key = "Total AI Private Investment in Millions"
    check("Relative label states % of GDP",
          rel.friendly_names.get(key) == "AI private investment (% of GDP)",
          f"label={rel.friendly_names.get(key)!r}")
    check("Absolute label states USD millions",
          absolute.friendly_names.get(key) == "AI private investment (USD millions)",
          f"label={absolute.friendly_names.get(key)!r}")


def test_relative_friendly_labels() -> None:
    print("\nRelative labels describe the Relative measure, not the Absolute total")
    from core import loader
    try:
        paths = loader.sources_for("2027")
        if set(paths) != {"Relative", "Absolute"}:
            print("  skip (2027 data files not found)")
            return
        rel = loader.load_app_data(paths["Relative"])
        absolute = loader.load_app_data(paths["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (2027 data file not found or malformed)")
        return

    expected_relative = {
        "Number of Internet Users (absolute numbers)":
            "Share of population using the internet",
        "Number of users of digital food delivery platforms (millions)":
            "Percent of internet users using digital food delivery platforms",
        "Valuation of Unicorns (Millions of USD)":
            "Valuation of Unicorns as a percent of GDP",
        "Total renewable energy production (GWh)":
            "Renewable energy share of electricity production (%)",
        "E-waste generated (million kg)":
            "E-waste generated (kg per capita) - directly from source",
        "Responsible AI - Conference Submissions on RAI Topics (Total)":
            "Responsible-AI conference submissions per 1,000 AI publications",
    }
    for key, label in expected_relative.items():
        check(f"Relative label: {label}",
              rel.friendly_names.get(key) == label,
              f"label={rel.friendly_names.get(key)!r}")

    check("Absolute internet users label unchanged",
          absolute.friendly_names.get("Number of Internet Users (absolute numbers)")
          == "Internet users")
    check("Relative and Absolute labels differ for internet users",
          rel.friendly_names.get("Number of Internet Users (absolute numbers)")
          != absolute.friendly_names.get("Number of Internet Users (absolute numbers)"))


def test_subpillar_table() -> None:
    print("\nSub-pillar columns in chips_table (map level selector)")
    from core import loader
    try:
        data = loader.load_app_data(loader.sources_for("2027")["Absolute"])
    except (FileNotFoundError, KeyError):
        print("  skip (2027 data file not found)")
        return

    pillars, _ = H.resolve_hierarchy(data.numeric_df.columns)
    keys = H.sub_pillar_keys(pillars)

    base = chips.chips_table(data, pillars=pillars)
    check("default chips_table adds no sub-pillar columns",
          not any(k in base.columns for k in keys))

    table = chips.chips_table(data, pillars=pillars, include_subpillars=True)
    check("include_subpillars adds every sub-pillar column",
          all(k in table.columns for k in keys),
          f"missing: {[k for k in keys if k not in table.columns]}")
    check("include_subpillars keeps one row per country",
          len(table) == len(data.country_list))
    for key in keys:
        check(f"{key} column is numeric", pd.api.types.is_float_dtype(table[key]))
        vals = table[key].dropna()
        check(f"{key} scores in [0, 1]",
              bool(((vals >= 0) & (vals <= 1)).all()))

    # Cross-check one country against the aggregation tree so the map shows the
    # exact same sub-pillar scores the drill-down does.
    country = data.country_list[0]
    res = chips.aggregate_country(data, country, pillars=pillars)
    row = table[table["Country"] == country].iloc[0]
    tree = {f"{pr.name} · {sp.name}": sp.score
            for pr in res.pillars for sp in pr.children}
    for key in keys:
        a, b = row[key], tree[key]
        same = (pd.isna(a) and b is None) or (
            pd.notna(a) and b is not None and abs(float(a) - float(b)) < 1e-12)
        check(f"{country}: {key} matches aggregation tree", same,
              f"table={a!r} tree={b!r}")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_all() -> int:
    test_group_rules()
    test_ai_subpillar()
    test_blend_policy()
    test_drop_propagation()
    test_rounding_precision()
    test_overrides_and_coverage()
    test_hierarchy_resolution()
    test_zscore_scaling()
    test_composite_scaling_comparison()
    test_spec_digest()
    test_custom_framework_weights()
    test_custom_framework_removal()
    test_rank_delta_table()
    test_validate_spec_totals()
    test_rescale_on_drop()
    test_indicator_overrides()
    test_real_data()
    test_subpillar_table()
    test_year_registry_and_drift()
    test_2025_country_names()
    test_2027_extension()
    test_empty_edition_chips()
    test_cross_dataset_pillars()
    test_ai_investment_label_units()
    test_relative_friendly_labels()
    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURE(S) of {PASSED + len(FAILURES)} checks: {FAILURES}")
        return 1
    print(f"ALL {PASSED} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(run_all())



