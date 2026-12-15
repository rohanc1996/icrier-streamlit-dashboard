#!/usr/bin/env python3
"""Audit indicator coverage for the 2027 edition, absolute and relative.

For every indicator in each edition this records how many of the 71 countries
have a numeric value, which are missing, where the indicator sits in the CHIPS
framework, its source (where the pillar sheet records one) and its latest
vintage.  Vintage comes from the pillar-wise working sheets' ``Year`` column,
falling back to the carried-forward sidecar; indicators with neither are marked
"not recorded" rather than guessed.

Outputs (``deliverables/coverage-audit/``):
    coverage-2027-absolute.csv
    coverage-2027-relative.csv
    findings.md

This is an audit: it never fills, imputes or edits a dataset.

Run:
    ./.venv/bin/python scripts/analysis/audit_coverage_2027.py
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H, loader  # noqa: E402

OUT_DIR = ROOT / "deliverables" / "coverage-audit"
EDITIONS = {
    "absolute": ROOT / "data" / "SIDE 2027 - Absolute.csv",
    "relative": ROOT / "data" / "SIDE 2027 - Relative.csv",
}
PILLAR_DIR = ROOT / "data" / "2027 pillar-wise"
YEAR = "2027"


def load_builder():
    spec = importlib.util.spec_from_file_location(
        "build_2027_absolute", ROOT / "scripts" / "build_2027_absolute.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def pillar_metadata() -> dict[str, dict[str, str]]:
    """Canonical column -> {'year': ..., 'source': ...} from the pillar sheets."""
    builder = load_builder()
    # The sheet's target names go through the published-header fixes and then
    # the loader's edition aliases before they become canonical column names.
    adjust = loader.EDITION_ADJUSTMENTS.get(YEAR, {})
    meta: dict[str, dict[str, str]] = {}
    for filename, mapping in builder.MAPPING.items():
        path = PILLAR_DIR / filename
        if not path.exists():
            continue
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.reader(handle))
        header = [name.strip() for name in rows[0]]
        indicator_at = header.index("Indicator")
        year_at = header.index("Year") if "Year" in header else None
        source_at = header.index("Source") if "Source" in header else None
        for row in rows[1:]:
            label = row[indicator_at].strip() if indicator_at < len(row) else ""
            if not label or label not in mapping:
                continue
            if not mapping[label]:
                continue
            published = builder.HEADER_FIXES.get(mapping[label], mapping[label])
            target = adjust.get(published, (published, 1.0))[0]
            meta.setdefault(
                target,
                {
                    "year": row[year_at].strip() if year_at is not None and year_at < len(row) else "",
                    "source": row[source_at].strip() if source_at is not None and source_at < len(row) else "",
                },
            )
    return meta


def year_token(text: str) -> str:
    """Return the four-digit year inside a sheet's ``Year`` cell, or ''."""
    match = re.search(r"\b(19|20)\d{2}\b", text)
    return match.group(0) if match else ""


def leaf_index(pillars) -> dict[str, tuple[str, str]]:
    index: dict[str, tuple[str, str]] = {}
    for pillar in pillars:
        for sub in pillar.sub_pillars:
            leaves = sub.leaves or [leaf for group in sub.groups for leaf in group.leaves]
            for leaf in leaves:
                if leaf.column:
                    index.setdefault(leaf.column, (pillar.name, sub.name))
    return index


def audit(edition: str, path: Path, meta: dict[str, dict[str, str]]):
    data = loader.load_app_data(path)
    pillars, unresolved = H.resolve_hierarchy(set(data.numeric_df.columns))
    leaves = leaf_index(pillars)
    carried = loader.load_carried_forward(YEAR)
    by_key = {loader.canonical_key(name): name for name in data.numeric_df.columns}

    rows = []
    for column in data.numeric_df.columns:
        if column == "Country":
            continue
        series = data.numeric_df[column]
        present = int(series.notna().sum())
        missing = [c for c, value in zip(data.numeric_df["Country"], series) if value != value]
        place = leaves.get(column)
        pillar_sub = f"{place[0]} · {place[1]}" if place else "not in framework"
        info = meta.get(column, {})
        sheet_year = info.get("year", "")
        vintage = year_token(sheet_year)
        notes: list[str] = []
        if sheet_year and not vintage:
            notes.append(f"sheet year field reads {sheet_year!r}")
        carried_source = carried.get(column) or carried.get(by_key.get(loader.canonical_key(column), ""))
        if carried_source:
            vintage = vintage or carried_source
            notes.append(f"carried forward from {carried_source}")
        if not vintage:
            notes.append("vintage not recorded")
        if present == 0:
            notes.append("no values")
        elif present < 71:
            notes.append(f"{71 - present} missing")
        if not place:
            notes.append("outside the CHIPS framework")
        rows.append(
            {
                "indicator": column,
                "place": pillar_sub,
                "present": present,
                "missing": len(missing),
                "missing_countries": "; ".join(missing) if len(missing) <= 10 else "",
                "source": info.get("source", ""),
                "vintage": vintage or "not recorded",
                "sheet_year": sheet_year,
                "carried_from": carried_source or "",
                "notes": "; ".join(notes),
                "framework": bool(place),
                "pillar": pillar_sub.split(" · ")[0] if place else "",
            }
        )

    def sort_key(row):
        order = {"CONNECT": 0, "HARNESS": 1, "INNOVATE": 2, "PROTECT": 3, "SUSTAINABILITY": 4}
        pillar = row["place"].split(" · ")[0]
        return (order.get(pillar, 9), row["indicator"].lower())

    rows.sort(key=sort_key)
    return data, pillars, unresolved, rows


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            [
                "Indicator",
                "Pillar · Sub-pillar",
                "Countries present",
                "Missing",
                "Missing countries",
                "Source",
                "Latest vintage",
                "Notes",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    row["indicator"],
                    row["place"],
                    row["present"],
                    row["missing"],
                    row["missing_countries"],
                    row["source"],
                    row["vintage"],
                    row["notes"],
                ]
            )


def findings(results: dict[str, dict]) -> str:
    lines = [
        "# 2027 coverage audit",
        "",
        "Generated by `scripts/analysis/audit_coverage_2027.py`. Absolute and "
        "relative editions of the 2027 dataset, 71 SIDE countries, after the "
        "canonical loader.",
        "",
        "## Headline",
        "",
    ]
    for edition, result in results.items():
        table = result["table"]
        scored = int(table["chips"].notna().sum())
        outside = sum(1 for row in result["rows"] if not row["framework"])
        lines.append(
            f"- **{edition.capitalize()}**: {len(result['rows'])} indicators, of which "
            f"{result['leaves']} are CHIPS leaves and {outside} are outside the framework; "
            f"{scored} of 71 countries score, mean coverage "
            f"{table['coverage'].mean():.3f}, median "
            f"{table['indicators_present'].median():.0f} leaves present per country."
        )
    for edition, result in results.items():
        if result["unresolved"]:
            lines.append(
                f"- **{edition.capitalize()}**: unresolved framework leaves — "
                f"{', '.join(result['unresolved'])}."
            )

    lines += ["", "## Coverage by pillar", ""]
    for edition, result in results.items():
        lines += [f"### {edition.capitalize()}", "", "| Pillar | Leaves | Mean present | Empty leaves |", "|---|---|---|---|"]
        by_pillar: dict[str, list[dict]] = {}
        for row in result["rows"]:
            if not row["framework"]:
                continue
            by_pillar.setdefault(row["place"].split(" · ")[0], []).append(row)
        for pillar, rows in by_pillar.items():
            present = sum(row["present"] for row in rows) / len(rows)
            empty = [row["indicator"] for row in rows if row["present"] == 0]
            lines.append(
                f"| {pillar} | {len(rows)} | {present:.0f}/71 | {', '.join(empty) if empty else '—'} |"
            )
        lines.append("")

    lines += ["## Stale series (carried forward)", ""]
    stale = [row for row in results["absolute"]["rows"] if row["carried_from"]]
    if stale:
        lines += [
            "| Indicator | Year | Carried from | Present |",
            "|---|---|---|---|",
        ]
        for row in stale:
            lines.append(
                f"| {row['indicator']} | {row['vintage']} | {row['carried_from']} | "
                f"{row['present']}/71 |"
            )
    else:
        lines.append("None recorded.")
    lines.append("")

    lines += ["## Indicators without a recorded vintage", ""]
    undated = [
        row
        for row in results["absolute"]["rows"]
        if row["framework"] and row["vintage"] == "not recorded"
    ]
    undated_by: dict[str, int] = {}
    total_by: dict[str, int] = {}
    for row in results["absolute"]["rows"]:
        if not row["framework"]:
            continue
        total_by[row["pillar"]] = total_by.get(row["pillar"], 0) + 1
    for row in undated:
        undated_by[row["pillar"]] = undated_by.get(row["pillar"], 0) + 1
    counts = ", ".join(
        f"{pillar} {count}/{total_by[pillar]}" for pillar, count in sorted(undated_by.items())
    )
    lines.append(
        f"{len(undated)} of the 65 framework indicators carry no usable year in the "
        f"pillar sheets ({counts}). INNOVATE's sheet has no `Year` column at all, and "
        "SUSTAINABILITY records only the VC year, so absence here is a property of the "
        "working sheets, not necessarily of the data. Full list in the CSV."
    )
    lines.append("")

    lines += ["## Countries with the lowest coverage (absolute)", ""]
    table = results["absolute"]["table"]
    worst = table.sort_values("coverage").head(6)
    lines += ["| Country | Coverage | Leaves present |", "|---|---|---|"]
    for _, row in worst.iterrows():
        lines.append(
            f"| {row['Country']} | {row['coverage']:.3f} | {int(row['indicators_present'])} |"
        )
    lines.append("")

    lines += ["## Three threats to cross-country comparability", ""]
    for number, text in enumerate(threat_lines(results), start=1):
        lines.append(f"{number}. {text}")
        lines.append("")
    return "\n".join(lines)


def threat_lines(results: dict[str, dict]) -> list[str]:
    abs_rows = {row["indicator"]: row for row in results["absolute"]["rows"]}
    rel_rows = {row["indicator"]: row for row in results["relative"]["rows"]}
    threats = []

    vc = abs_rows.get("VC investments in AI and environmental sustainability by country (USD million)")
    if vc:
        threats.append(
            f"**VC investment** scores {vc['present']}/71 (vintage {vc['vintage']}); "
            f"the remaining {71 - vc['present']} countries have no value, so their "
            "SUSTAINABILITY score is built on a reweighted subset. ADR 0013 records "
            "that the 2026 edition carries 2024/2025 data, so cross-edition ratios mix "
            "a real year-on-year move with a change in vintage and coverage. The source "
            "definition still needs confirming before publication."
        )

    sparse = sorted(
        (row for row in abs_rows.values() if row["framework"] and 0 < row["present"] <= 40),
        key=lambda row: row["present"],
    )[:3]
    if sparse:
        detail = ", ".join(f"{row['indicator']} ({row['present']}/71)" for row in sparse)
        threats.append(
            "**Vibrancy and Responsible AI series** are the thinnest inputs to the composite: "
            f"{detail}. Their coverage is under 60% of countries and several are 2026 values, "
            "so AI and PROTECT scores for the missing countries are built on reweighted "
            "sub-sets rather than a full indicator set."
        )

    blank = [
        row["indicator"]
        for row in rel_rows.values()
        if row["framework"] and row["present"] == 0
    ]
    threats.append(
        f"**The relative edition measures a different set of leaves**: {len(blank)} "
        f"framework leaves have no values there ({', '.join(blank)}), and ADR 0014 "
        "records denominator changes for drones (per capita) and social media (share of "
        "social-media users). Relative ranks are therefore not comparable leaf-for-leaf "
        "with the absolute run."
    )
    return threats


def main() -> int:
    meta = pillar_metadata()
    results: dict[str, dict] = {}
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for edition, path in EDITIONS.items():
        data, pillars, unresolved, rows = audit(edition, path, meta)
        results[edition] = {
            "rows": rows,
            "leaves": len(H.all_leaves(pillars)),
            "unresolved": unresolved,
            "table": chips.chips_table(data),
        }
        write_csv(OUT_DIR / f"coverage-2027-{edition}.csv", rows)
        print(f"{edition}: {len(rows)} indicators, {len(H.all_leaves(pillars))} leaves")
    (OUT_DIR / "findings.md").write_text(findings(results), encoding="utf-8")
    print(f"wrote {OUT_DIR.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
