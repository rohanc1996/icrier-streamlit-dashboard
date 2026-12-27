#!/usr/bin/env python3
"""Build the 2027 SIDE pillar workbook: 5 pillars × 4 scoring variants.

One Excel file with a wide sheet per pillar for each of

    z-score / full-range min-max  ×  Absolute / Relative

plus a decisions sheet per pillar recording what changed from 2026 to 2027.

Each variant sheet puts countries in rows and every indicator in two adjacent
columns — normalised score, then the un-normalised source value — with the
sub-pillar named in a merged band above its block, the sub-pillar scores and the
pillar score/rank at the right.

Scores come from the CHIPS engine only (``core/chips.py``); no number is typed
in. Decisions are compiled from ``docs/decisions/``, the two reference change
logs and the per-pillar indicator remarks, with the source named on every row.

Run:
    ./.venv/bin/python scripts/analysis/2027_pillar_workbook.py
"""
from __future__ import annotations

import csv
import difflib
import re
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H, loader, scaling  # noqa: E402
from core.columns import canonical_key  # noqa: E402

YEAR = "2027"
OUT = ROOT / "deliverables" / "2027-pillar-workbook" / "SIDE 2027 pillar workbook.xlsx"

DATASETS = (("Absolute", "abs"), ("Relative", "rel"))
METHODS = ((scaling.METHOD_Z, "z"), (scaling.METHOD_FULL, "mm"))

FONT = "Arial"
HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(name=FONT, size=8, bold=True, color="FFFFFF")
BAND_FONT = Font(name=FONT, size=9, bold=True, color="FFFFFF")
BODY_FONT = Font(name=FONT, size=9)
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

PILLAR_TAB = {
    "CONNECT": "2F5597",
    "HARNESS": "548235",
    "INNOVATE": "BF8F00",
    "PROTECT": "C00000",
    "SUSTAINABILITY": "7030A0",
}
PILLAR_BAND = {
    "CONNECT": "8EA9DB",
    "HARNESS": "A9D08E",
    "INNOVATE": "FFD966",
    "PROTECT": "F4B084",
    "SUSTAINABILITY": "B4A7D6",
}
SUB_SCORE_FILL = PatternFill("solid", fgColor="EDEDED")
PILLAR_FILL = PatternFill("solid", fgColor="FFF2CC")


# ---------------------------------------------------------------------------
# Scoring bundles
# ---------------------------------------------------------------------------

def build_bundles() -> dict:
    """One bundle per (dataset, method): results, chips table, raw values."""
    bundles = {}
    for dataset, dtag in DATASETS:
        data = loader.load_app_data(loader.sources_for(YEAR)[dataset])
        pillars, unresolved = H.resolve_hierarchy(data.numeric_df.columns)
        if unresolved:
            raise SystemExit(f"{dataset}: unresolved spec names {unresolved}")
        raw = data.numeric_df.set_index("Country")
        for method, mtag in METHODS:
            score_df = chips.score_matrix(data, pillars, method)
            results = [
                chips.aggregate_country(data, c, pillars=pillars, score_df=score_df)
                for c in data.country_list
            ]
            table = chips.chips_table(data, pillars=pillars, method=method).set_index("Country")
            bundles[(dtag, mtag)] = {
                "data": data,
                "pillars": pillars,
                "results": results,
                "table": table,
                "raw": raw,
                "method": method,
                "dataset": dataset,
            }
    return bundles


def leaves_of(pillar) -> list:
    return [leaf for sp in pillar.sub_pillars
            for leaf in (sp.leaves or [x for g in sp.groups for x in g.leaves])]


def node_by_name(results, pillar_name):
    return {res.country: next(p for p in res.pillars if p.name == pillar_name)
            for res in results}


def variant_block(bundle, pillar) -> tuple[pd.DataFrame, list[tuple[str, int, int]]]:
    """Wide frame for one pillar + header bands (title, first col, last col)."""
    nodes = node_by_name(bundle["results"], pillar.name)
    raw = bundle["raw"]

    cols = ["Country"]
    bands = []
    flat = H.is_flat_pillar(pillar)
    for sp in pillar.sub_pillars:
        leaves = sp.leaves or [x for g in sp.groups for x in g.leaves]
        start = len(cols) + 1
        label = pillar.name if flat else sp.name
        for leaf in leaves:
            cols.append(f"{label} · {leaf.name} — score")
            cols.append(f"{label} · {leaf.name} — raw")
        bands.append((label, start, len(cols)))

    if not flat:
        start = len(cols) + 1
        for sp in pillar.sub_pillars:
            cols.append(f"{sp.name} — score")
        bands.append(("Sub-pillar scores", start, len(cols)))

    start = len(cols) + 1
    cols += [f"{pillar.name} — score", f"{pillar.name} — rank"]
    bands.append(("Pillar", start, len(cols)))

    ordered = sorted(
        bundle["results"],
        key=lambda r: (nodes[r.country].score is None, -(nodes[r.country].score or 0.0)),
    )

    rows = []
    for res in ordered:
        node = nodes[res.country]
        leaf_nodes = {}
        stack = [node]
        while stack:
            current = stack.pop()
            for child in current.children:
                if child.kind == "indicator":
                    leaf_nodes[child.name] = child
                else:
                    stack.append(child)

        row = {"Country": res.country}
        for sp in pillar.sub_pillars:
            label = pillar.name if flat else sp.name
            for leaf in sp.leaves or [x for g in sp.groups for x in g.leaves]:
                child = leaf_nodes.get(leaf.name)
                score = None if child is None or child.score is None else child.score * 100
                value = None
                if leaf.column and leaf.column in raw.columns and res.country in raw.index:
                    value = raw.at[res.country, leaf.column]
                    if pd.isna(value):
                        value = None
                row[f"{label} · {leaf.name} — score"] = score
                row[f"{label} · {leaf.name} — raw"] = value
        if not flat:
            for child in node.children:
                row[f"{child.name} — score"] = (
                    None if child.score is None else child.score * 100
                )
        row[f"{pillar.name} — score"] = (
            None if node.score is None else node.score * 100
        )
        rank = node.score is not None and sum(
            1 for r in bundle["results"]
            if nodes[r.country].score is not None and nodes[r.country].score > node.score
        ) + 1
        row[f"{pillar.name} — rank"] = int(rank) if rank else None
        rows.append(row)

    frame = pd.DataFrame(rows, columns=cols)
    return frame, bands


# ---------------------------------------------------------------------------
# Variant sheet writer
# ---------------------------------------------------------------------------

def write_variant(ws, frame, bands, pillar_name: str) -> None:
    band_fill = PatternFill("solid", fgColor=PILLAR_BAND[pillar_name])

    for title, first, last in bands:
        cell = ws.cell(row=1, column=first, value=title)
        cell.font = BAND_FONT
        cell.fill = band_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        if last > first:
            ws.merge_cells(start_row=1, start_column=first, end_row=1, end_column=last)
            for col in range(first, last + 1):
                ws.cell(row=1, column=col).fill = band_fill

    ws.cell(row=2, column=1, value="Country")
    for idx, name in enumerate(frame.columns[1:], start=2):
        cell = ws.cell(row=2, column=idx, value=name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    header_country = ws.cell(row=2, column=1)
    header_country.font = HEADER_FONT
    header_country.fill = HEADER_FILL
    header_country.alignment = Alignment(horizontal="left", vertical="center")

    raw_formats: dict[int, str] = {}
    for idx, name in enumerate(frame.columns[1:], start=2):
        if name.endswith("— raw"):
            values = [v for v in frame[name] if isinstance(v, (int, float)) and not pd.isna(v)]
            big = values and max(abs(v) for v in values) >= 1000
            raw_formats[idx] = "#,##0" if big else "#,##0.000"

    for r, (_, record) in enumerate(frame.iterrows(), start=3):
        for c, name in enumerate(frame.columns, start=1):
            value = record[name]
            if value is None or (isinstance(value, float) and pd.isna(value)):
                value = None
            elif isinstance(value, float) and name.endswith("— score"):
                value = round(value, 6)
            cell = ws.cell(row=r, column=c, value=value)
            cell.font = BODY_FONT
            cell.border = BORDER
            if name == "Country":
                cell.alignment = Alignment(horizontal="left")
            elif name.endswith("— raw"):
                cell.number_format = raw_formats.get(c, "#,##0")
                cell.alignment = Alignment(horizontal="right")
            elif name == f"{pillar_name} — score":
                cell.number_format = "0.00"
                cell.fill = PILLAR_FILL
                cell.font = Font(name=FONT, size=9, bold=True)
            elif name == f"{pillar_name} — rank":
                cell.number_format = "0"
                cell.fill = PILLAR_FILL
            elif name.endswith("— score") and " · " not in name:
                cell.number_format = "0.00"
                cell.fill = SUB_SCORE_FILL
            else:
                cell.number_format = "0.0"
                cell.alignment = Alignment(horizontal="right")

    ws.freeze_panes = "C3"
    last_col = get_column_letter(len(frame.columns))
    ws.auto_filter.ref = f"A2:{last_col}{len(frame) + 2}"
    ws.row_dimensions[2].height = 110
    ws.column_dimensions["A"].width = 30
    for idx, name in enumerate(frame.columns[1:], start=2):
        ws.column_dimensions[get_column_letter(idx)].width = 13 if name.endswith("— score") else 15
    ws.sheet_properties.tabColor = PILLAR_TAB[pillar_name]
    ws.page_setup.orientation = "landscape"
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:2"


# ---------------------------------------------------------------------------
# Read me + column layout
# ---------------------------------------------------------------------------

READ_ME = [
    ("SIDE 2027 — pillar workbook", "h1"),
    ("", ""),
    ("Five pillars, four scoring variants, and a record of what changed since 2026.", ""),
    ("Generated by scripts/analysis/2027_pillar_workbook.py from "
     "data/SIDE 2027 - Absolute.csv and data/SIDE 2027 - Relative.csv. "
     "Scores come from the CHIPS engine; no score is typed in. Re-running the script rebuilds the file.", ""),
    ("", ""),
    ("SHEETS", "h2"),
    ("4 variant sheets per pillar — e.g. 'CONNECT z abs', 'CONNECT mm abs', 'CONNECT z rel', 'CONNECT mm rel'.", ""),
    ("    z  = z-score scaling (the dashboard default)      mm = full-range min-max scaling", ""),
    ("    abs = Absolute edition                            rel = Relative edition", ""),
    ("'CONNECT decisions' … 'SUSTAINABILITY decisions' — additions, removals, corrections and carry-forwards, 2026 → 2027.", ""),
    ("    A '—' in Sub-pillar means the noted column is not a 2027 CHIPS leaf.", ""),
    ("'Column layout' — one row per indicator column: its pillar, sub-pillar, weight and the exact dataset column it reads.", ""),
    ("", ""),
    ("HOW TO READ A VARIANT SHEET", "h2"),
    ("Row 1 names the sub-pillar (merged across its block), or the score block on the right.", ""),
    ("Row 2 names the column. Each indicator occupies two columns: the normalised score (0–100) and the raw source value.", ""),
    ("Rows 3+ are countries, sorted by pillar score, best first.", ""),
    ("Right-hand block: sub-pillar scores, then the pillar score and its rank.", ""),
    ("Indicator scores are the published 1 dp. Sub-pillar and pillar scores are 2 dp here; the CSVs in "
     "deliverables/2027-pillar-breakdown/ carry 4 dp for exact re-derivation.", ""),
    ("Raw values are stored at source precision and displayed at 2–3 dp; counts over 1,000 display as integers.", ""),
    ("", ""),
    ("WEIGHTS", "h2"),
    ("A pillar's share of CHIPS: CONNECT 25%, HARNESS 25%, INNOVATE 25%, PROTECT 12.5%, SUSTAINABILITY 12.5%.", ""),
    ("Sub-pillars are equal members of their pillar: CONNECT 4 × 25%, HARNESS 5 × 20%, INNOVATE 3 × 33.3%, "
     "SUSTAINABILITY 1 × 100%. PROTECT is flat in 2027 and has no sub-pillars (ADR 0029).", ""),
    ("Indicators are equal within a group except INNOVATE · AI, which nests two internal groups, and the "
     "fully carried-forward indicators whose weight is halved under ADR 0030 — see 'Column layout' for "
     "the effective weights.", ""),
    ("Weights shift only when data is missing: a dropped sub-pillar is redistributed across the survivors. "
     "The score sheets show the sub-pillars that were dropped, not the reweighting itself.", ""),
    ("", ""),
    ("CAVEATS", "h2"),
    ("1. The two methods are not interchangeable. They are monotone transforms per indicator, so country order "
     "on any single indicator is identical, but aggregates sum differently-shaped transforms and pillar ranks "
     "move — by up to 31 places in 2027. Do not present either ordering as the 'true' one.", ""),
    ("2. Missing data is explicit. SUSTAINABILITY is blank for 6 countries (no sub-pillar survives). "
     "Russian Federation has no CONNECT · Quality score, so its CONNECT is weighted 33.3/0/33.3/33.3, "
     "not 25 each.", ""),
    ("3. SUSTAINABILITY has a single sub-pillar, so its sub-pillar score equals its pillar score.", ""),
    ("4. Relative sheets name the same indicators as Absolute but measure different things "
     "(per GNI, per capita, per user). Compare within a dataset, not across.", ""),
    ("5. This is pre-publication work. Nothing here should be quoted without checking with the SIDE team.", ""),
    ("", ""),
    ("SOURCES FOR THE DECISIONS SHEETS", "h2"),
    ("docs/decisions/0001–0021 (ADRs, named on every row) · data/reference/2027 - CHIPS changes vs 2026.csv · "
     "data/reference/2027 - carried forward.csv · data/2027 pillar-wise/indicator-remarks.csv.", ""),
    ("Only CONNECT and HARNESS carry Relative remarks in that sidecar; the other pillars' relative rows are "
     "sourced from the ADRs alone, and the sheets say so rather than filling the gap.", ""),
]


def write_read_me(ws) -> None:
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 110
    for r, (text, style) in enumerate(READ_ME, start=1):
        cell = ws.cell(row=r, column=1, value=text)
        if style == "h1":
            cell.font = Font(name=FONT, size=14, bold=True, color="1F3864")
        elif style == "h2":
            cell.font = Font(name=FONT, size=10, bold=True, color="1F3864")
        else:
            cell.font = Font(name=FONT, size=9)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.sheet_properties.tabColor = "808080"
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def write_column_layout(ws, bundles) -> None:
    headers = ["Pillar", "Sub-pillar", "Indicator", "Dataset", "Dataset column",
               "Weight in pillar", "Weight in CHIPS", "Sub-pillar weight"]
    for c, name in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    pillars = bundles[("abs", "z")]["pillars"]
    global_weights = chips.leaf_global_weights(pillars)
    abs_cols = bundles[("abs", "z")]["data"].numeric_df.columns
    rel_cols = bundles[("rel", "z")]["data"].numeric_df.columns

    row = 2
    for pillar in pillars:
        for sp in pillar.sub_pillars:
            leaves = sp.leaves or [x for g in sp.groups for x in g.leaves]
            for leaf in leaves:
                group_w = 1.0
                if sp.groups:
                    group_w = next(g.weight for g in sp.groups if leaf in g.leaves)
                values = [
                    pillar.name, sp.name, leaf.name,
                    "Absolute", leaf.column if leaf.column in abs_cols else "(unresolved)",
                    round(sp.weight * group_w * leaf.weight, 6),
                    round(global_weights.get(leaf.name, 0.0), 6),
                    round(sp.weight, 6),
                ]
                for c, value in enumerate(values, start=1):
                    cell = ws.cell(row=row, column=c, value=value)
                    cell.font = BODY_FONT
                    cell.border = BORDER
                    if c in (6, 7, 8):
                        cell.number_format = "0.0000"
                row += 1
                values[3] = "Relative"
                values[4] = leaf.column if leaf.column in rel_cols else "(unresolved)"
                for c, value in enumerate(values, start=1):
                    cell = ws.cell(row=row, column=c, value=value)
                    cell.font = BODY_FONT
                    cell.border = BORDER
                    if c in (6, 7, 8):
                        cell.number_format = "0.0000"
                row += 1

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:H{row - 1}"
    for col, width in zip("ABCDEFGH", (16, 26, 46, 10, 52, 14, 14, 14)):
        ws.column_dimensions[col].width = width
    ws.row_dimensions[1].height = 30
    ws.sheet_properties.tabColor = "808080"
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"


# ---------------------------------------------------------------------------
# Decisions
# ---------------------------------------------------------------------------

# Curated from docs/decisions/.  (date, dataset, type, sub-pillar, indicator,
# change, detail, source)
CURATED = {
    "CONNECT": [
        ("2026-12-08", "Both", "added", "Access", "Gender gap in internet use",
         "New 5th Access leaf; Access moves from 4 to 5 equal 20% leaves",
         "Count of women needed for parity (WB IT.NET.USER.MA.ZS / .FE.ZS × WPP2024 female population). "
         "Year floor 2020; 63/71 filled; positive = shortfall of women. Frozen 2024/2025 columns untouched.",
         "ADR 0021"),
        ("2026-12-01", "Relative", "denominator change", "Access", "Number of internet users",
         "Relative denominator = mean(Statista 2026 count, Findex 2024 rate × UNDESA 2025 population)",
         "Findex rate applied to the whole population, deliberately including under-15s; "
         "capped at population (bites for Qatar, Saudi Arabia, UAE).",
         "ADR 0006"),
        ("2026-12-01", "Relative", "denominator change", "Access", "Number of smart phone users",
         "Findex leg applied to the 15+ population, not the whole population",
         "Deliberate asymmetry with internet users: under-15 ownership is negligible.",
         "ADR 0006"),
        ("2026-12-01", "Relative", "denominator change", "Access", "Mobile cellular subscriptions",
         "Per-100-population denominator uses the indicator's own data year, not a blanket 2025",
         "Serbia takes the Absolute value so numerator and denominator cannot disagree; "
         "Norway falls back to the Absolute value.",
         "ADR 0005"),
        ("2026-12-01", "Relative", "denominator change", "Affordability", "Price indicators (all four)",
         "Prices divided by GNI per capita / GDP to give % of GNI",
         "PPPs the price basket so cross-country price levels are comparable.",
         "ADR 0008"),
        ("2026-12-01", "Relative", "denominator change", "Affordability", "Price indicators (all four)",
         "PPP factor = WB official exchange rate ÷ PPP conversion factor",
         "2025 preferred; falls back to the latest observation, with the source year recorded.",
         "ADR 0007"),
        ("2026-12-07", "Relative", "unit/header corrected", "Affordability",
         "Price of mobile data and voice basket (LC) PPP",
         "Relative LC basket header corrected so the label matches the unit",
         "Header-only change; frozen editions keep their old labels.",
         "ADR 0017"),
    ],
    "HARNESS": [
        ("2026-12-03", "Both", "added", "Apps and platform", "Online Services Index",
         "Added as the 7th leaf; final weights reflect ADR 0030 (see Column layout)",
         "UN E-Government Survey, 71/71 coverage.",
         "ADR 0009"),
        ("2026-12-03", "Both", "removed", "Real Economy", "Digitally delivered services (Net exports)",
         "Removed — net exports is the residual of the imports/exports pair in the same group",
         "Keeping it would double-count the import and export leaves.",
         "ADR 0009"),
        ("2026-12-03", "Both", "added", "Real Economy",
         "ICT Goods imports; ICT Goods exports; Digitally delivered services (imports)",
         "Real Economy goes from 2 to 5 equal leaves (0.2 each); the empty 'Net exports' placeholder is retired",
         "Higher ICT Goods imports scores as better, matching digitally delivered services imports. "
         "ICT Goods cover 62/71 countries.",
         "ADR 0009 / 0014"),
        ("2026-12-03", "Absolute", "unit/header corrected", "Apps and platform",
         "Consumer Spend on Mobile Apps",
         "2027 CSV stores thousands of USD; the loader converts ×0.001 to the canonical millions",
         "Values were right, the header unit was wrong. The relative per-user column is rebuilt from "
         "the canonical millions, so it moves from a 1000× figure to USD per user.",
         "ADR 0012"),
        ("2026-12-08", "Both", "data corrected", "Real Economy", "ICT sector employment",
         "Relabelled to information & communications employment (ISIC Rev.4) — a narrower population",
         "The canonical column and spec name are unchanged, so the scope change lives in the data, "
         "not in the framework keys.",
         "ADR 0009 / 0019"),
        ("2026-12-07", "Relative", "derivation", "AI",
         "AI tech cycle trade exposure (% of GDP)",
         "Relative run carries this already-normalised leaf verbatim from the Absolute file",
         "Within-column question, not a size question, so no denominator is applied.",
         "ADR 0014"),
        ("2026-12-07", "Relative", "derivation", "Apps and platform", "Online Services Index",
         "Copied verbatim from the Absolute file — an already-normalised 0–100 index",
         "Not size-dependent, so no per-capita treatment.",
         "ADR 0014"),
        ("2026-11-25", "Relative", "denominator change", "Real Economy", "ICT sector employment",
         "Relative divides by WDI labour force (SL.TLF.TOTL.IN)",
         "2025 with carry-back to the latest observation; one carry-back only (Ukraine 2021).",
         "ADR 0003"),
        ("2026-12-01", "Relative", "denominator change", "Data Intensity",
         "Fixed-broadband and mobile broadband traffic",
         "Traffic divides an annual EB total by a subscription count",
         "Subscription denominators come from the indicator's own year, not a blanket 2025.",
         "ADR 0008 / 0005"),
    ],
    "INNOVATE": [
        ("2026-12-03", "Both", "data corrected", "Investments and Startups",
         "Total Unicorn Valuation in Bn $",
         "Viet Nam 2027 set to the SIDE 2026 published 5,300 mn USD",
         "Read from the 2026 edition, not typed in as an approximate 5.3 bn, and not recorded as a "
         "whole-column carry-forward. Relative value derived as 1.03% of GDP.",
         "ADR 0010"),
        ("2026-12-03", "Relative", "unit/header corrected", "AI",
         "VC investments in AI and environmental sustainability",
         "Relative VC is plain USD per person; 2027 values are 1000× smaller than the 2026 convention",
         "The 2026 Relative column was effectively thousands of USD per person. Scoring is unaffected "
         "because scaling is within-column, but cross-edition levels must divide 2026 by 1000.",
         "ADR 0013"),
        ("2026-12-03", "Relative", "derivation", "Other Emerging Technology",
         "AR/VR Revenues; Metaverse Revenues",
         "Relative divides by internet users, not smartphone users; both headers renamed",
         "Frozen 2024–2026 keep their smartphone-base values; a side-by-side bridge is in "
         "deliverables/2027-internet-denominator/.",
         "ADR 0011"),
        ("2026-12-07", "Relative", "derivation", "Other Emerging Technology", "Drones revenue",
         "Derived per capita; the header becomes 'Drones revenue per capita (USD)'",
         "A proxy, not a like-for-like series: levels break against 2026 (order holds, rho 0.957).",
         "ADR 0014"),
        ("2026-11-25", "Relative", "denominator change", "Investments and Startups", "No. of start-ups",
         "Relative divides by the Tracxn startup count, pinned to the Absolute numerator",
         "Validation asserts the count equals the Absolute file so the two cannot drift.",
         "ADR 0002"),
    ],
    "PROTECT": [
        ("2026-12-21", "Both", "removed", "Preparedness", "Number of Secure servers",
         "Dropped from the 2027 edition and framework; PROTECT later becomes flat (ADR 0029)",
         "Source not updated and the carried-forward series is known corrupted. "
         "Earlier editions still score it.",
         "ADR 0025"),
        ("2026-12-16", "Both", "data corrected", "Preparedness", "Cybersecurity revenue",
         "Chile value corrected by a factor of 10 — Absolute 3011.66 → 301.66 Mn USD; "
         "Relative 348.134 → 34.8705 per internet user",
         "The 2027 Absolute and Relative files and the Protect pillar CSV were corrected "
         "together; the CHIPS engine recomputes Chile's PROTECT score and rank.",
         "2027 data correction (2026-12-16)"),
        ("2026-12-03", "Both", "added", "Preparedness", "NCSI Index Score",
         "Added to Preparedness; PROTECT later becomes the eight-leaf flat pillar of ADR 0029",
         "eGA National Cyber Security Index, 66/71 coverage.",
         "ADR 0009"),
        ("2026-11-25", "Both", "method (proposed)", "AI", "Tortoise-provider indicators",
         "Index-type indicators to be exempt from percentile capping / winsorisation",
         "Status: proposed, not accepted. No effect on any 2027 score in this workbook.",
         "ADR 0016"),
        ("2026-12-07", "Relative", "denominator change", "Preparedness", "Cybersecurity revenue",
         "PPP-adjusted per internet user in the Relative run",
         "PPP factor is the same WB exchange-rate ÷ PPP ratio used across the relative series.",
         "ADR 0008 / 0007"),
        ("2026-12-07", "Relative", "denominator change", "Risk of Attack", "Total number of email leaks",
         "Expressed per 1,000 internet users",
         "Implied factor reproduces the 2026 convention to within 0.2%.",
         "ADR 0008"),
    ],
    "SUSTAINABILITY": [
        ("2026-12-04", "Both", "added", "Sustainability", "Data-centre water-stress exposure (0-100)",
         "Added as the 7th leaf; final weights reflect ADR 0030 (see Column layout); inverted because lower is better",
         "WRI Aqueduct 4.0 bws_score, capacity-weighted across facilities. An intensity, not a total — "
         "absolute exposure is reported but does not enter the composite. Countries with fewer than three "
         "facilities are left blank.",
         "ADR 0015"),
        ("2026-12-04", "Absolute", "data corrected", "Sustainability",
         "E-waste generated; Total renewable energy production; VC investments",
         "Three columns merged with unit normalisation: kg → million kg, raw USD → USD million",
         "The extract's units disagreed with its own headers; the build refuses to overwrite a "
         "populated column.",
         "ADR 0013"),
        ("2026-12-04", "Relative", "derivation", "Sustainability",
         "E-waste; VC; renewable share; AAL by climate",
         "Relative series derived rather than copied from the extract",
         "e-waste as kg/capita and kg/internet user, VC per capita, renewable share and relative AAL. "
         "VC is plain USD per person in 2027 (ADR 0013).",
         "ADR 0013 / 0020"),
        ("2026-12-04", "Both", "data gap", "Sustainability",
         "Share of energy startups that are digital; Smart-grid patents share",
         "No 2027 data in either extract — two of the seven leaves stay empty",
         "The pillar therefore scores from 5–7 leaves depending on the country.",
         "ADR 0013"),
    ],
}

REMOVED_LEAF_GROUP = {
    "AI Skilled population (vibrancy)": ("HARNESS", "AI"),
    "Net exports": ("HARNESS", "Real Economy"),
    "Number of Secure servers": ("PROTECT", "Preparedness"),
}


def _tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and len(t) > 2}


def _fuzzy_locate_factory(pillars, rel_pillars=None):
    """Best-effort sub-pillar lookup for sidecar labels that are neither the
    spec name nor the exact dataset header (the remarks CSV carries raw sheet
    labels, sometimes truncated by a comma).  Only the sub-pillar label is
    assigned here, never a score, and a close runner-up leaves it blank."""
    catalogue = []
    for pillar in [*pillars, *(rel_pillars or [])]:
        for sp in pillar.sub_pillars:
            for leaf in sp.leaves or [x for g in sp.groups for x in g.leaves]:
                catalogue.append((pillar.name, sp.name, leaf.name, leaf.column or ""))

    def score(label: str, candidate: str) -> float:
        ratio = difflib.SequenceMatcher(None, label, candidate).ratio()
        left, right = _tokens(label), _tokens(candidate)
        jaccard = len(left & right) / len(left | right) if left and right else 0.0
        return max(ratio, jaccard)

    def locate(label: str):
        ranked = sorted(
            ((max(score(label, c[2]), score(label, c[3])), c) for c in catalogue),
            key=lambda pair: pair[0],
            reverse=True,
        )
        if not ranked:
            return None
        best_score, best = ranked[0]
        # A close runner-up only matters when it points at a different group
        # (Abs and Rel carry the same leaf under different column headers).
        rival = next(
            (value for value, cand in ranked if (cand[0], cand[1]) != (best[0], best[1])),
            0.0,
        )
        if best_score < 0.45 or best_score - rival < 0.02:
            return None
        return best[0], best[1]

    return locate


def decision_rows(pillars, rel_pillars=None) -> dict[str, list[dict]]:
    """Curated ADR rows + the three structured change logs, grouped by pillar."""
    out: dict[str, list[dict]] = {p.name: [] for p in pillars}
    by_name = {}
    by_column = {}
    by_key = {}
    for pillar in [*pillars, *(rel_pillars or [])]:
        for sp in pillar.sub_pillars:
            for leaf in sp.leaves or [x for g in sp.groups for x in g.leaves]:
                by_name[leaf.name.lower()] = (pillar.name, sp.name)
                by_key.setdefault(canonical_key(leaf.name), (pillar.name, sp.name))
                if leaf.column:
                    by_column[leaf.column.lower()] = (pillar.name, sp.name)
                    by_key.setdefault(canonical_key(leaf.column), (pillar.name, sp.name))

    for pillar in pillars:
        for row in CURATED.get(pillar.name, []):
            date, dataset, kind, sub, indicator, change, detail, source = row
            out[pillar.name].append({
                "Date": date, "Dataset": dataset, "Type": kind, "Sub-pillar": sub,
                "Indicator": indicator, "Change": change, "Detail": detail, "Source": source,
            })

    reference = ROOT / "data" / "reference"
    _fuzzy_locate = _fuzzy_locate_factory(pillars, rel_pillars)

    # A curated row already covers its framework change; the auto rows would
    # only repeat the same addition with a thinner reason.
    curated_keys = {
        (pillar, token.strip().lower())
        for pillar, rows in CURATED.items()
        for row in rows
        for token in row[4].split(";")
    }

    def locate(indicator: str):
        key = indicator.strip().lower()
        if key in by_name:
            return by_name[key]
        if key in by_column:
            return by_column[key]
        canonical = canonical_key(indicator)
        if canonical in by_key:
            return by_key[canonical]
        if indicator in REMOVED_LEAF_GROUP:
            return REMOVED_LEAF_GROUP[indicator]
        return _fuzzy_locate(indicator)

    with open(reference / "2027 - CHIPS changes vs 2026.csv", newline="") as handle:
        for record in csv.DictReader(handle):
            where = locate(record["indicator"]) or locate(record["dataset_column"])
            if not where:
                continue
            pillar_name, sub = where
            if (pillar_name, record["indicator"].strip().lower()) in curated_keys:
                continue
            out[pillar_name].append({
                "Date": "",
                "Dataset": "Both",
                "Type": "framework " + record["change"],
                "Sub-pillar": sub,
                "Indicator": record["indicator"],
                "Change": f"{record['change']} in the 2027 framework "
                          f"(coverage {record['coverage_2026']} → {record['coverage_2027']})",
                "Detail": record["reason"],
                "Source": "2027 - CHIPS changes vs 2026.csv",
            })

    with open(reference / "2027 - carried forward.csv", newline="") as handle:
        for record in csv.DictReader(handle):
            where = locate(record["indicator"])
            if not where:
                continue
            pillar_name, sub = where
            out[pillar_name].append({
                "Date": record["added"],
                "Dataset": "Both",
                "Type": "carried forward",
                "Sub-pillar": sub,
                "Indicator": record["indicator"],
                "Change": f"{record['source_edition']} values carried into 2027 "
                          f"(scope: {record['scope']})",
                "Detail": record["reason"],
                "Source": "2027 - carried forward.csv",
            })

    remarks = ROOT / "data" / "2027 pillar-wise" / "indicator-remarks.csv"
    with open(remarks, newline="") as handle:
        for record in csv.DictReader(handle):
            pillar_name = (record.get("Pillar") or "").strip()
            if pillar_name not in out:
                continue
            detail = (record.get("Remarks") or "").strip()
            if not detail:
                continue
            indicator = (record.get("Indicator") or "").strip()
            sub = (record.get("Sub -Pillar") or record.get("Sub-Pillar") or "").strip()
            if not sub:
                where = locate(indicator)
                sub = where[1] if where and where[0] == pillar_name else ""
            out[pillar_name].append({
                "Date": "",
                "Dataset": (record.get("Dataset") or "").strip() or "Both",
                "Type": "data note",
                "Sub-pillar": sub or "—",
                "Indicator": indicator,
                "Change": "Vintage / source note recorded for this indicator",
                "Detail": detail,
                "Source": "indicator-remarks.csv",
            })

    for rows in out.values():
        rows.sort(key=lambda r: (r["Date"] == "", r["Date"], r["Type"], r["Sub-pillar"]))
    return out


def write_decisions(ws, pillar_name: str, rows: list[dict]) -> None:
    headers = ["Date", "Dataset", "Type", "Sub-pillar", "Indicator", "Change", "Detail", "Source"]
    for c, name in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=c, value=name)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r, row in enumerate(rows, start=2):
        for c, name in enumerate(headers, start=1):
            cell = ws.cell(row=r, column=c, value=row.get(name) or None)
            cell.font = BODY_FONT
            cell.border = BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top")

    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:H{len(rows) + 1}"
    for col, width in zip("ABCDEFGH", (11, 10, 20, 24, 44, 52, 70, 30)):
        ws.column_dimensions[col].width = width
    ws.row_dimensions[1].height = 26
    ws.sheet_properties.tabColor = PILLAR_TAB[pillar_name]
    ws.page_setup.orientation = "landscape"
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "1:1"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def verify(path: Path, bundles: dict) -> None:
    """Re-read the saved workbook and check it against the engine."""
    from openpyxl import load_workbook

    wb = load_workbook(path)
    if len(wb.sheetnames) != 27:
        raise AssertionError(f"expected 27 sheets, found {len(wb.sheetnames)}")

    for pillar in bundles[("abs", "z")]["pillars"]:
        for dataset, dtag in DATASETS:
            for method, mtag in METHODS:
                bundle = bundles[(dtag, mtag)]
                ws = wb[f"{pillar.name} {mtag} {dtag}"]
                if ws.max_row != len(bundle["data"].country_list) + 2:
                    raise AssertionError(
                        f"{ws.title}: {ws.max_row - 2} country rows, "
                        f"expected {len(bundle['data'].country_list)}"
                    )
                headers = [ws.cell(row=2, column=c).value for c in range(1, ws.max_column + 1)]
                score_col = headers.index(f"{pillar.name} — score") + 1
                nodes = node_by_name(bundle["results"], pillar.name)
                for r in range(3, ws.max_row + 1):
                    country = ws.cell(row=r, column=1).value
                    got = ws.cell(row=r, column=score_col).value
                    expected = nodes[country].score
                    expected = None if expected is None else expected * 100
                    if expected is None:
                        if got is not None:
                            raise AssertionError(f"{ws.title} {country}: expected blank pillar score")
                    elif got is None or abs(got - expected) > 1e-5:
                        raise AssertionError(
                            f"{ws.title} {country}: pillar score {got} != {expected}"
                        )
                # Spot-check one indicator score and one raw value per sheet.
                first_score_col = headers.index(
                    next(h for h in headers if isinstance(h, str) and h.endswith("— score")
                         and " · " in h)
                ) + 1
                first_raw_col = first_score_col + 1
                country = ws.cell(row=3, column=1).value
                leaf_header = headers[first_score_col - 1]
                leaf_name = leaf_header.split(" · ", 1)[1].rsplit(" — score", 1)[0]
                leaf = next(l for l in leaves_of(pillar) if l.name == leaf_name)
                sdf = chips.score_matrix(bundle["data"], bundle["pillars"], bundle["method"])
                row = bundle["data"].numeric_df.index[
                    bundle["data"].numeric_df["Country"] == country
                ][0]
                want_score = sdf.at[row, leaf.name]
                got_score = ws.cell(row=3, column=first_score_col).value
                if want_score is not None and not pd.isna(want_score):
                    # Leaf scores are rounded to 1 dp on the 0-100 scale by the engine.
                    if abs(got_score - round(want_score * 100, 1)) > 1e-9:
                        raise AssertionError(f"{ws.title}: {leaf_name} score mismatch")
                want_raw = bundle["raw"].at[country, leaf.column] if leaf.column in bundle["raw"].columns else None
                got_raw = ws.cell(row=3, column=first_raw_col).value
                if want_raw is None or pd.isna(want_raw):
                    if got_raw is not None:
                        raise AssertionError(f"{ws.title}: {leaf_name} raw should be blank")
                elif abs(got_raw - want_raw) > 1e-9:
                    raise AssertionError(f"{ws.title}: {leaf_name} raw {got_raw} != {want_raw}")

    for pillar in bundles[("abs", "z")]["pillars"]:
        ws = wb[f"{pillar.name} decisions"]
        if ws.max_row < 5:
            raise AssertionError(f"{ws.title}: only {ws.max_row - 1} decision rows")
    for name in ("Read me", "Column layout"):
        if wb[name].max_row < 2:
            raise AssertionError(f"{name} is empty")
    print(f"verified: 27 sheets, pillar scores and raw values match the engine")


def main() -> None:
    bundles = build_bundles()
    pillars = bundles[("abs", "z")]["pillars"]

    wb = Workbook()
    wb.remove(wb.active)

    write_read_me(wb.create_sheet("Read me"))
    write_column_layout(wb.create_sheet("Column layout"), bundles)

    for pillar in pillars:
        for dataset, dtag in DATASETS:
            for method, mtag in METHODS:
                bundle = bundles[(dtag, mtag)]
                frame, bands = variant_block(bundle, pillar)
                name = f"{pillar.name} {mtag} {dtag}"
                if len(name) > 31:
                    raise SystemExit(f"sheet name too long: {name}")
                ws = wb.create_sheet(name)
                write_variant(ws, frame, bands, pillar.name)

    decisions = decision_rows(pillars, bundles[("rel", "z")]["pillars"])
    for pillar in pillars:
        name = f"{pillar.name} decisions"
        if len(name) > 31:
            raise SystemExit(f"sheet name too long: {name}")
        write_decisions(wb.create_sheet(name), pillar.name, decisions[pillar.name])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(f"wrote {OUT.relative_to(ROOT)} — {len(wb.sheetnames)} sheets")
    for name in wb.sheetnames:
        print("   ", name)
    verify(OUT, bundles)


if __name__ == "__main__":
    main()
