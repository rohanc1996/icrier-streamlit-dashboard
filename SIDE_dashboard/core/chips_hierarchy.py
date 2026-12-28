"""CHIPS composite index — hierarchy, weights and column mappings.

This module is the single source of truth for the CHIPS indicator framework:

    Pillar → Sub-pillar → Indicator (with weight within its group)

- Weights are given as decimals within a group (they are normalised to sum to
  1).  A ``None`` weight means "equal weight" (the default everywhere).
- The five pillars are **not equal**: CONNECT, HARNESS and INNOVATE each carry
  25% of the index and PROTECT and SUSTAINABILITY 12.5% each (per the CHIPS
  spec sheet).
- The INNOVATE → AI sub-pillar is **not flat**: it is made of two internal
  groups — the research pair (AI Innovation - Research + AI R&D score) and the
  remaining three AI indicators.  Each internal group keeps a lone present
  indicator (weighed in full) rather than dropping when more than half are
  missing (see ``core/chips.py``).
- Indicator *names* here are the friendly names from the CHIPS spec sheet.
  ``COLUMN_ALIASES`` maps them to the exact normalised dataset column headers;
  ``resolve_hierarchy`` turns the declarative spec into ready-to-use dataclasses
  and reports any name that could not be matched to a column.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field

from .columns import canonical_key

# ---------------------------------------------------------------------------
# Friendly CHIPS spec names → exact (normalised) dataset column headers.
# Only the names that differ from the headers need an entry; everything else is
# resolved by exact match.
# ---------------------------------------------------------------------------
COLUMN_ALIASES = {
    # CONNECT · Affordability
    "Price of mobile data and voice basket (HC) PPP": "Price of mobile data and voice basket (HC) (PPP)",
    "Price of mobile data and voice basket (LC) PPP": "Price of mobile data and voice basket (LC) (PPP)",
    "Price of cheapest smartphone": "Price of cheapest smartphone (PPP$)",
    "Fixed (broadband) internet price, USD PPP": "Price of fixed broadband internet (PPP)",
    # CONNECT · Quality
    "Median Fixed Broadband Download Speeds (Mbps)": "Median Fixed Broadband Download Speed (Mbps)",
    # CONNECT · Access
    "Number of internet users": "Number of Internet Users (absolute numbers)",
    "Mobile cellular subscriptions": "Mobile Cellular Subscriptions in millions (absolute numbers)",
    "Population covered by LTE": "Population covered by LTE (Absolute numbers)",
    "Number of smart phone users": "Number of smartphone users (million)",
    # CONNECT · Access, 2027 only (docs/decisions/0021).  Lower is better.
    "Gender gap in internet use": "Gender gap - Number of women that need to use the internet (or stop using the internet, if negative) to achieve parity in internet penetration rate",
    # CONNECT · AI
    "% of population that are using AI": "Number of AI users",
    "Compute capacity (Govt readiness)": "Compute capacity",
    "AI Infrastructure (Tortoise)": "AI Infrastructure.1",
    # HARNESS · Apps and platform
    "Number (16-64 years) using social media for work related activities": "Number of internet users (16-64 years) using social media for work related activities",
    "Number of users of digital food delivery platforms": "Number of users of digital food delivery platforms (millions)",
    "E-commerce users": "Number of e-commerce users",
    "Video On Demand Users": "Number of video on demand users",
    # HARNESS · Data Intensity
    "Total monthly fixed broadband internet traffic (TB)": "Fixed-broadband Internet traffic (EB)",
    "Total monthly mobile broadband internet traffic (TB)": "Mobile broadband internet traffic (EB)",
    # HARNESS · Fintech
    "Value of digital transactions in billion dollars": "Value of digital payment transactions (millions of dollars)",
    # HARNESS · Real Economy
    "Digitally delivered services (exports)": "Total digitally delivered services (million USD)",
    "ICT sector employment": "Employment: ICT sector (thousands)",
    # HARNESS · AI
    "Open Data score": "Open Data Score",
    "Development: Open Source models score (tortoise)": "Development: Open Source models score",
    "AI Skilled population (vibrancy)": "Relative AI Skill Penetration",
    "AI Talent Pillar (tortoise)": "AI Talent Pillar Score",
    # INNOVATE · Investments and Startups
    "No. of start-ups": "Number of Start-ups",
    "Total Unicorn Valuation in Bn $": "Valuation of Unicorns (Millions of USD)",
    "Total funding till date of Startups": "Total funding till date of Startups having their Head Quarters or atleast one office location in India (Millions of USD)",
    # INNOVATE · Other Emerging Technology
    "Consumer IOT Revenues in MN USD": "Consumer and Industrial IoT revenues (millions of USD)",
    "AR/VR Revenues in mn $": "AR/ VR revenues (millions of USD)",
    "Metaverse Revenues in bn $": "Metaverse revenue (millions of USD)",
    "DeFi Revenue in mn $": "DeFi revenue (millions of USD)",
    # INNOVATE · AI
    "Total AI Private Investment as a share of GDP": "Total AI Private Investment in Millions",
    "Newly Funded AI Companies per LLC company": "Newly Funded AI Companies",
    # PROTECT · Preparedness
    "Cybersecurity Revenue in million USD": "Cybersecurity revenue (Mn USD)",
    # PROTECT · Risk of Attack
    "Total number of email leaks": "Total number of email leaks (Quarterly average) (2022 Q3 - 2025 Q3)",
    # SUSTAINABILITY
    "E-waste generated (kg per capita)": "E-waste generated (million kg)",
    "Share of energy startups that are digital": "Number of energy and digital startups",
    "Patents filed (2000-2023) in Smart Grids as a % of enabling tech patents": "Patents filed (2000-2024) in Smart Grids",
    "Renewable energy share of electricity production (%)": "Total renewable energy production (GWh)",
    "Average Annual Loss by Climate (USD million)": "AAL by Climate (Million USD) for the Telecom Sector- Existing Climate",
}


# ---------------------------------------------------------------------------
# The declarative hierarchy.  Each indicator is a ``(name, weight)`` pair;
# ``weight`` may be None to mean "equal within the group".
# ---------------------------------------------------------------------------
HIERARCHY = [
    {
        "name": "CONNECT",
        "weight": 0.25,  # CHI pillar — carries 25% of the index
        "sub_pillars": [
            {
                "name": "Affordability",
                "indicators": [
                    ("Price of mobile data and voice basket (HC) PPP", 0.25),
                    ("Price of mobile data and voice basket (LC) PPP", 0.25),
                    ("Price of cheapest smartphone", 0.25),
                    ("Fixed (broadband) internet price, USD PPP", 0.25),
                ],
            },
            {
                "name": "Quality",
                "indicators": [
                    ("Median Mobile Download Speeds (Mbps)", 0.5),
                    ("Median Fixed Broadband Download Speeds (Mbps)", 0.5),
                ],
            },
            {
                "name": "Access",
                "indicators": [
                    ("Number of internet users", 0.25),
                    ("Mobile cellular subscriptions", 0.25),
                    ("Population covered by LTE", 0.25),
                    ("Number of smart phone users", 0.25),
                ],
            },
            {
                "name": "AI",
                "indicators": [
                    ("% of population that are using AI", 0.33),
                    ("Compute capacity (Govt readiness)", 0.33),
                    ("AI Infrastructure (Tortoise)", 0.33),
                ],
            },
        ],
    },
    {
        "name": "HARNESS",
        "weight": 0.25,  # CHI pillar — carries 25% of the index
        "sub_pillars": [
            {
                "name": "Apps and platform",
                "indicators": [
                    ("Number (16-64 years) using social media for work related activities", 0.17),
                    ("Number of users of digital food delivery platforms", 0.17),
                    ("Number of users of digital health applications", 0.17),
                    ("E-commerce users", 0.17),
                    ("Consumer Spend on Mobile Apps (millions USD)", 0.17),
                    ("Video On Demand Users", 0.17),
                ],
            },
            {
                "name": "Data Intensity",
                "indicators": [
                    ("Total monthly fixed broadband internet traffic (TB)", 0.5),
                    ("Total monthly mobile broadband internet traffic (TB)", 0.5),
                ],
            },
            {
                "name": "Fintech",
                "indicators": [
                    ("Value of digital transactions in billion dollars", 0.5),
                    ("Users of Digital Payments (in millions)", 0.5),
                ],
            },
            {
                "name": "Real Economy",
                "indicators": [
                    ("Digitally delivered services (exports)", 0.5),
                    ("ICT sector employment", 0.5),
                ],
            },
            {
                "name": "AI",
                "indicators": [
                    ("Open Data score", 0.25),
                    ("Development: Open Source models score (tortoise)", 0.25),
                    ("AI Skilled population (vibrancy)", 0.25),
                    ("AI Talent Pillar (tortoise)", 0.25),
                ],
            },
        ],
    },
    {
        "name": "INNOVATE",
        "weight": 0.25,  # CHI pillar — carries 25% of the index
        "sub_pillars": [
            {
                "name": "Investments and Startups",
                "indicators": [
                    ("No. of start-ups", 0.33),
                    ("Total Unicorn Valuation in Bn $", 0.33),
                    ("Total funding till date of Startups", 0.33),
                ],
            },
            {
                "name": "Other Emerging Technology",
                "indicators": [
                    ("Consumer IOT Revenues in MN USD", 0.14),
                    ("AR/VR Revenues in mn $", 0.14),
                    ("Metaverse Revenues in bn $", 0.14),
                    ("DeFi Revenue in mn $", 0.14),
                    ("Robotics revenue (millions of USD)", 0.14),
                    ("Drones revenue (millions of USD)", 0.14),
                    ("Crypto Index Score", 0.14),
                ],
            },
            {
                # AI 1 + AI 2 of the spec sheet combined into one sub-pillar
                # with two internal groups (see rule 7 in the methodology):
                #   1. research pair — AI innovation/research + AI R&D score (1/2 each)
                #   2. the remaining three AI indicators — commercial, private
                #      investment, newly funded AI companies (1/3 each)
                "name": "AI",
                "is_ai": True,
                "internal_groups": [
                    {
                        "name": "Research",
                        "weight": 1 / 2,
                        "indicators": [
                            ("AI Innovation - Research", 0.5),
                            ("AI Research and Development- score", 0.5),
                        ],
                    },
                    {
                        "name": "Investment & commercial",
                        "weight": 1 / 2,
                        "indicators": [
                            ("Total AI Private Investment as a share of GDP", 1 / 3),
                            ("Newly Funded AI Companies per LLC company", 1 / 3),
                            ("AI commercial", 1 / 3),
                        ],
                    },
                ],
            },
        ],
    },
    {
        "name": "PROTECT",
        "weight": 0.125,  # PS pillar — carries 12.5% of the index
        "sub_pillars": [
            {
                "name": "Preparedness",
                "indicators": [
                    ("Cybersecurity Revenue in million USD", 0.5),
                    ("Number of Secure servers", 0.5),
                ],
            },
            {
                "name": "Risk of Attack",
                "indicators": [
                    ("Ransomware attacks 30 day average", 0.33),
                    ("Ransomware victims", 0.33),
                    ("Total number of email leaks", 0.33),
                ],
            },
            {
                "name": "AI",
                "indicators": [
                    ("Safety and security", 0.33),
                    ("Responsible AI - Conference Submissions on RAI Topics (Total)", 0.33),
                    ("Public trust score", 0.33),
                ],
            },
        ],
    },
    {
        # Sustainability has no sub-pillars; the pillar is a single flat group.
        "name": "SUSTAINABILITY",
        "weight": 0.125,  # PS pillar — carries 12.5% of the index
        "sub_pillars": [
            {
                "name": "Sustainability",
                "indicators": [
                    ("E-waste generated (kg per capita)", 0.17),
                    ("Share of energy startups that are digital", 0.17),
                    ("VC investments in AI and environmental sustainability by country (USD million)", 0.17),
                    ("Patents filed (2000-2023) in Smart Grids as a % of enabling tech patents", 0.17),
                    ("Renewable energy share of electricity production (%)", 0.17),
                    ("Average Annual Loss by Climate (USD million)", 0.17),
                ],
            },
        ],
    },
]


# ---------------------------------------------------------------------------
# Edition-specific extensions
# ---------------------------------------------------------------------------
# The published framework above is the edition-neutral baseline.  A later
# edition may add indicators that did not exist (or were not collected) in
# earlier editions.  These are declared here and only applied when the dataset
# actually carries the corresponding columns, so earlier editions keep exactly
# the baseline framework and scores.
#
# 2027 adds (equal-weighted inside their group unless ADR 0030 halves a
# fully carried-forward indicator):
#   - CONNECT · Access        -> Gender gap in internet use
#   - PROTECT                  -> drops its three sub-pillars, retires
#                                "Number of Secure servers" (ADR 0025) and
#                                gives all eight remaining indicators equal weight
#   - HARNESS · Apps and platform -> Online Services Index (group becomes equal)
#   - HARNESS · Real Economy  -> digitally delivered services (imports),
#                                ICT Goods imports, ICT Goods exports
#   - HARNESS · AI            -> Availability zones hosting high AI capability
#                                (Tier 1) GPUs + AI tech-cycle trade exposure
#   - HARNESS · AI            -> retires "AI Skilled population (vibrancy)",
#                                which has no 2027 data (2026 still scores it);
#                                AI Human Capital was added then dropped as
#                                repetition of AI Talent (ADR 0023)
#   - SUSTAINABILITY          -> Data-centre water-stress exposure (0-100)
# 2027 indicators carried forward from the 2026 report for every country.  Their
# weights are halved inside their existing groups and the group renormalised
# (ADR 0030).  The partially carried VC indicator is excluded: giving a
# country-specific weight to individual cells would change the weight of its
# updated values too.  Values are the canonical dataset columns, so tests can
# reconcile this mapping with data/reference/2027 - carried forward.csv.
CARRIED_FORWARD_WEIGHT_CUT_2027 = {
    "Compute capacity (Govt readiness)": "Compute capacity",
    "Consumer Spend on Mobile Apps (millions USD)": (
        "Consumer Spend on Mobile Apps (millions USD)"
    ),
    "Open Data score": "Open Data Score",
    "AI Research and Development- score": "AI Research and Development- score",
    "Newly Funded AI Companies per LLC company": "Newly Funded AI Companies",
    "Safety and security": "Safety and security",
    "Responsible AI - Conference Submissions on RAI Topics (Total)": (
        "Responsible AI - Conference Submissions on RAI Topics (Total)"
    ),
    "Public trust score": "Public trust score",
    "E-waste generated (kg per capita)": "E-waste generated (million kg)",
    "Renewable energy share of electricity production (%)": (
        "Total renewable energy production (GWh)"
    ),
    "Average Annual Loss by Climate (USD million)": (
        "AAL by Climate (Million USD) for the Telecom Sector- Existing Climate"
    ),
    "Share of energy startups that are digital": (
        "Number of energy and digital startups"
    ),
}

EDITION_2027_SENTINELS = {
    "NCSI Index Score",
    "Online Services Index",
    "Digitally delivered services (imports)",
    "ICT Goods imports",
    "ICT Goods exports",
    "Availability zones hosting high AI capability (Tier 1) GPUs",
    "AI tech cycle trade exposure (% of GDP)",
    "Data-centre water-stress exposure (0-100)",
}


def _find_sub_pillar(spec: list[dict], pillar_name: str, sub_name: str) -> dict:
    for pillar in spec:
        if pillar["name"] != pillar_name:
            continue
        for sub in pillar["sub_pillars"]:
            if sub["name"] == sub_name:
                return sub
    raise KeyError(f"sub-pillar not found: {pillar_name} · {sub_name}")


def _halve_carried_forward_weights(
    spec: list[dict], names: set[str]
) -> None:
    """Halve named leaves and renormalise their existing leaf groups in place."""
    remaining = set(names)
    for pillar in spec:
        for sub_pillar in pillar["sub_pillars"]:
            if sub_pillar.get("internal_groups"):
                groups = sub_pillar["internal_groups"]
            else:
                groups = [sub_pillar]
            for group in groups:
                indicators = group["indicators"]
                matched = [name for name, _weight in indicators if name in names]
                if not matched:
                    continue
                base_weights = _normalise([weight for _name, weight in indicators])
                adjusted = [
                    weight * (0.5 if name in names else 1.0)
                    for (name, _weight), weight in zip(indicators, base_weights)
                ]
                total = sum(adjusted)
                group["indicators"] = [
                    (name, weight / total)
                    for (name, _weight), weight in zip(indicators, adjusted)
                ]
                remaining.difference_update(matched)
    if remaining:
        raise KeyError(
            f"carried-forward indicators not found in 2027 spec: {sorted(remaining)}"
        )


def _extend_2027(
    spec: list[dict], *, apply_carried_forward_weight_cut: bool = True
) -> list[dict]:
    """Return a copy of ``spec`` with the 2027-only indicators appended.

    Existing indicators in the affected groups are set to ``None`` so the
    group defaults to equal weights once the new members are added.  Unless
    disabled for an A/B analysis, fully carried-forward indicators then have
    their weights halved (ADR 0030).
    """
    out = copy.deepcopy(spec)

    # CONNECT · Access gains one indicator: the gender gap in internet use.
    # It is a shortfall (higher = worse), so the loader inverts it.
    connect_access = _find_sub_pillar(out, "CONNECT", "Access")
    connect_access["indicators"] = [
        (name, None) for name, _ in connect_access["indicators"]
    ]
    connect_access["indicators"].append(("Gender gap in internet use", None))

    # 2027 drops "Number of Secure servers" (its source was not updated and
    # the carried-forward series is corrupted, ADR 0025), retires PROTECT's
    # three sub-pillars and gives each of its eight indicators equal weight.
    # A single same-named container is the engine's representation of a flat
    # pillar; it is hidden as a sub-pillar in the dashboard and web UI.  The
    # baseline keeps the old groups so 2024-2026 scores are unchanged.
    protect = next(pillar for pillar in out if pillar["name"] == "PROTECT")
    leaves: list[tuple[str, float | None]] = []
    for sub_pillar in protect["sub_pillars"]:
        for name, _ in sub_pillar["indicators"]:
            if name != "Number of Secure servers":
                leaves.append((name, None))
        if sub_pillar["name"] == "Preparedness":
            leaves.append(("NCSI Index Score", None))
    protect["sub_pillars"] = [{"name": "PROTECT", "indicators": leaves}]

    apps = _find_sub_pillar(out, "HARNESS", "Apps and platform")
    apps["indicators"] = [(name, None) for name, _ in apps["indicators"]]
    apps["indicators"].append(("Online Services Index", None))

    real_economy = _find_sub_pillar(out, "HARNESS", "Real Economy")
    real_economy["indicators"] = [(name, None) for name, _ in real_economy["indicators"]]
    real_economy["indicators"].extend(
        [
            ("Digitally delivered services (imports)", None),
            ("ICT Goods imports", None),
            ("ICT Goods exports", None),
        ]
    )

    harness_ai = _find_sub_pillar(out, "HARNESS", "AI")
    # 2027 drops the vibrancy skill-penetration leaf: it has no 2027 data and
    # would only be dropped again at aggregation time.  The baseline keeps it
    # so 2026 (30/71 filled) is scored exactly as before.
    harness_ai["indicators"] = [
        (name, None)
        for name, _ in harness_ai["indicators"]
        if name != "AI Skilled population (vibrancy)"
    ]
    # AI Human Capital is not in the 2027 spec: it repeats AI Talent (ADR 0023).
    # Availability zones are already in both 2027 edition files (count in
    # Absolute, OECD share in Relative) and become a scored leaf for 2027 only.
    harness_ai["indicators"].extend(
        [
            ("Availability zones hosting high AI capability (Tier 1) GPUs", None),
            ("AI tech cycle trade exposure (% of GDP)", None),
        ]
    )

    # SUSTAINABILITY gains one indicator.  It is a risk measure (higher = worse),
    # so the loader inverts it; see document 0015 in docs/decisions/.
    sustainability = _find_sub_pillar(out, "SUSTAINABILITY", "Sustainability")
    sustainability["indicators"] = [(name, None) for name, _ in sustainability["indicators"]]
    sustainability["indicators"].append(("Data-centre water-stress exposure (0-100)", None))

    # Fully carried-forward indicators have their weight halved inside their
    # existing groups, then the group is renormalised (ADR 0030).  Apply this
    # after all 2027 membership changes so the current group composition sets
    # the denominator.  Equal-weight groups become explicitly weighted when
    # they mix carried-forward and fresh indicators.
    if apply_carried_forward_weight_cut:
        _halve_carried_forward_weights(out, set(CARRIED_FORWARD_WEIGHT_CUT_2027))
    return out


def spec_for_columns(
    columns, *, apply_carried_forward_weight_cut: bool = True
) -> list[dict]:
    """Baseline spec, extended when the dataset is the 2027 edition.

    Detection is column-based so the same file-level wiring works regardless of
    whether the caller passes a year.  Earlier editions lack every sentinel
    column and therefore resolve against the untouched baseline.
    """
    present = {str(column) for column in columns}
    if present & EDITION_2027_SENTINELS:
        return _extend_2027(
            HIERARCHY,
            apply_carried_forward_weight_cut=apply_carried_forward_weight_cut,
        )
    return HIERARCHY


# ---------------------------------------------------------------------------
# Resolved structures
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Leaf:
    """One indicator.  ``column`` is None when the spec name could not be
    matched to a dataset column (such an indicator counts as missing for every
    country and is reported by ``resolve_hierarchy``)."""

    name: str
    column: str | None
    weight: float


@dataclass(frozen=True)
class Group:
    """One internal group inside the non-flat INNOVATE → AI sub-pillar."""

    name: str
    weight: float
    leaves: list[Leaf]


@dataclass(frozen=True)
class SubPillar:
    """A sub-pillar.  Flat sub-pillars use ``leaves``; the AI sub-pillar uses
    ``groups`` (and has ``is_ai=True``)."""

    name: str
    weight: float
    leaves: list[Leaf] = field(default_factory=list)
    groups: list[Group] = field(default_factory=list)
    is_ai: bool = False


@dataclass(frozen=True)
class Pillar:
    name: str
    weight: float
    sub_pillars: list[SubPillar]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _equal_weights(n: int) -> list[float]:
    return [1.0 / n] * n if n else []


def _normalise(given: list[float | None]) -> list[float]:
    """Equal weights when none are given; otherwise normalise to sum to 1."""
    if not given:
        return []
    if all(w is None for w in given):
        return _equal_weights(len(given))
    weights = [1.0 if w is None else float(w) for w in given]
    total = sum(weights)
    return [w / total for w in weights]


def _resolve_column(name: str, columns: set[str], by_key: dict[str, str] | None = None) -> str | None:
    """Resolve a spec name to a dataset column.

    Exact match first, then the alias table, then a canonical-key match (so a
    later edition whose headers carry shifted year ranges still resolves), then
    a case-insensitive scan.
    """
    if name in columns:
        return name
    alias = COLUMN_ALIASES.get(name)
    if alias is not None and alias in columns:
        return alias
    if by_key is None:
        by_key = {canonical_key(c): c for c in columns}
    key = canonical_key(name)
    if key in by_key:
        return by_key[key]
    if alias is not None:
        alias_key = canonical_key(alias)
        if alias_key in by_key:
            return by_key[alias_key]
    lowered = {c.lower(): c for c in columns}
    if name.lower() in lowered:
        return lowered[name.lower()]
    alias_lower = (alias or "").lower()
    if alias_lower in lowered:
        return lowered[alias_lower]
    return None



def resolve_hierarchy(columns, spec: list | None = None) -> tuple[list[Pillar], list[str]]:
    """Build the resolved hierarchy against a set of dataset column headers.

    Returns ``(pillars, unresolved)`` where ``unresolved`` lists any spec
    indicator names that could not be matched to a column.  Weights are
    normalised so every group sums to 1 and equal-weight is applied wherever no
    weight was specified.  When ``spec`` is omitted it is derived from the
    dataset ``columns`` via :func:`spec_for_columns` (baseline, or the 2027
    extension when the 2027-only columns are present); ``spec`` only exists so
    tests can exercise the resolver with custom/malformed specs.
    """
    spec = spec_for_columns(columns) if spec is None else spec
    columns = {str(c) for c in columns}
    by_key: dict[str, str] = {}
    for col in columns:
        by_key.setdefault(canonical_key(col), col)
    pillars: list[Pillar] = []
    unresolved: list[str] = []
    seen_names: set[str] = set()

    for pillar_spec in spec:
        sp_specs = pillar_spec["sub_pillars"]
        sps: list[SubPillar] = []
        for sp in sp_specs:
            if sp.get("internal_groups"):
                groups = []
                for g in sp["internal_groups"]:
                    leaves = []
                    for name, w in g["indicators"]:
                        _register_leaf(name, seen_names)
                        column = _resolve_column(name, columns, by_key)
                        if column is None:
                            unresolved.append(name)
                        leaves.append(Leaf(name, column, 1.0 if w is None else float(w)))
                    groups.append(Group(g["name"], float(g["weight"]), leaves))
                sps.append(SubPillar(sp["name"], sp.get("weight"), groups=groups,
                                     is_ai=sp.get("is_ai", False)))
            else:
                leaves = []
                for name, w in sp["indicators"]:
                    _register_leaf(name, seen_names)
                    column = _resolve_column(name, columns, by_key)
                    if column is None:
                        unresolved.append(name)
                    leaves.append(Leaf(name, column, 1.0 if w is None else float(w)))
                sps.append(SubPillar(sp["name"], sp.get("weight"), leaves=leaves))
        pillars.append(Pillar(pillar_spec["name"], pillar_spec.get("weight"), sps))

    _normalise_pillars(pillars)
    return pillars, unresolved


def _register_leaf(name: str, seen: set[str]) -> None:
    """Leaf names are used as DataFrame/treemap keys, so they must be unique."""
    if name in seen:
        raise ValueError(f"Duplicate indicator name in CHIPS hierarchy: {name!r}")
    seen.add(name)


def _normalise_pillars(pillars: list[Pillar]) -> None:
    """Fill in equal weights wherever None and renormalise every group."""
    pillar_weights = _normalise([p.weight for p in pillars])
    for p, w in zip(pillars, pillar_weights):
        object.__setattr__(p, "weight", w)  # frozen dataclass
        sp_weights = _normalise([sp.weight for sp in p.sub_pillars])
        for sp, sw in zip(p.sub_pillars, sp_weights):
            object.__setattr__(sp, "weight", sw)
            if sp.groups:
                for g in sp.groups:
                    leaves_weights = _normalise([leaf.weight for leaf in g.leaves])
                    for leaf, lw in zip(g.leaves, leaves_weights):
                        object.__setattr__(leaf, "weight", lw)
            else:
                leaves_weights = _normalise([leaf.weight for leaf in sp.leaves])
                for leaf, lw in zip(sp.leaves, leaves_weights):
                    object.__setattr__(leaf, "weight", lw)


def spec_digest(spec: list[dict]) -> str:
    """Stable fingerprint of a declarative spec, used as a cache key.

    The spec is JSON-serialisable (strings, floats, None), so a sorted dump
    gives a robust key that changes whenever any weight, name or membership
    changes and stays identical when the spec is semantically unchanged.
    """
    return hashlib.md5(json.dumps(spec, sort_keys=True).encode("utf-8")).hexdigest()


def _group_total(weights: list[float | None]) -> float | None:
    """Sum of the entered weights of one group, in index/pillar fractions.

    ``None`` weights are treated as 1.0 (matching ``_normalise``).  Empty
    groups and all-equal (every weight None) groups return None to signal
    "not manually weighted" — those are valid by construction.
    """
    if not weights:
        return None
    if all(w is None for w in weights):
        return None
    return sum(1.0 if w is None else float(w) for w in weights)


def validate_spec_totals(spec: list[dict], tol: float = 0.005) -> list[dict]:
    """Levels whose entered weights do not sum to 100% (within ``tol``).

    Weights are hierarchical: the five pillars, each pillar's sub-pillars, the
    INNOVATE · AI internal groups, and each indicator group must each total to
    1.0 for the framework to "make sense".  Returns a list of
    ``{"level", "path", "total"}`` (``total`` in fractions) for every level
    that is off; empty and all-equal groups are skipped.  The page uses this
    to gate results until the user's weights are consistent.
    """
    issues: list[dict] = []

    pw = _group_total([p.get("weight") for p in spec])
    if pw is not None and abs(pw - 1.0) > tol:
        issues.append({"level": "pillars", "path": "CHIPS index", "total": pw})

    for p in spec:
        sps = p["sub_pillars"]
        spw = _group_total([sp.get("weight") for sp in sps])
        if spw is not None and abs(spw - 1.0) > tol:
            issues.append({"level": "sub-pillars", "path": p["name"], "total": spw})
        for sp in sps:
            if sp.get("internal_groups"):
                for g in sp["internal_groups"]:
                    gw = _group_total([w for _n, w in g["indicators"]])
                    if gw is not None and abs(gw - 1.0) > tol:
                        issues.append({
                            "level": "indicators",
                            "path": f"{p['name']} · {sp['name']} · {g['name']}",
                            "total": gw,
                        })
            else:
                iw = _group_total([w for _n, w in sp.get("indicators", [])])
                if iw is not None and abs(iw - 1.0) > tol:
                    issues.append({
                        "level": "indicators",
                        "path": f"{p['name']} · {sp['name']}",
                        "total": iw,
                    })
    return issues


def all_leaves(pillars: list[Pillar]) -> list[Leaf]:
    """Every leaf indicator in the hierarchy, in spec order."""
    out: list[Leaf] = []
    for p in pillars:
        for sp in p.sub_pillars:
            if sp.groups:
                for g in sp.groups:
                    out.extend(g.leaves)
            else:
                out.extend(sp.leaves)
    return out


def is_flat_pillar(pillar: Pillar) -> bool:
    """True when the pillar has no real sub-pillar layer.

    A flat pillar is stored as one container so the aggregation engine can
    treat it like every other pillar.  The UI and exporters must not present
    that container as a sub-pillar.
    """
    return len(pillar.sub_pillars) == 1


def sub_pillar_keys(pillars: list[Pillar]) -> list[str]:
    """'PILLAR · SUB-PILLAR' keys for real sub-pillars (flat pillars excluded)."""
    return [
        f"{p.name} · {sp.name}"
        for p in pillars
        if not is_flat_pillar(p)
        for sp in p.sub_pillars
    ]


def hierarchy_table(pillars: list[Pillar], carried_forward: set[str] | None = None):
    """One row per indicator: pillar, sub-pillar, group, weights, column.

    ``carried_forward`` is the set of dataset columns whose values were copied
    from an earlier edition; those rows are marked so the reader can judge the
    weight with that in mind.
    """
    import pandas as pd

    carried = carried_forward or set()
    rows = []
    for p in pillars:
        for sp in p.sub_pillars:
            if sp.groups:
                for g in sp.groups:
                    for leaf in g.leaves:
                        rows.append({
                            "Pillar": p.name,
                            "Sub-pillar": "—" if is_flat_pillar(p) else sp.name,
                            "Internal group": g.name,
                            "Indicator": leaf.name,
                            "Dataset column": leaf.column or "—",
                            "Weight in group": round(leaf.weight, 4),
                            "Group weight": round(g.weight, 4),
                            "Carried forward": "yes" if leaf.column in carried else "",
                        })
            else:
                for leaf in sp.leaves:
                    rows.append({
                        "Pillar": p.name,
                        "Sub-pillar": "—" if is_flat_pillar(p) else sp.name,
                        "Internal group": "",
                        "Indicator": leaf.name,
                        "Dataset column": leaf.column or "—",
                        "Weight in group": round(leaf.weight, 4),
                        "Group weight": None,
                        "Carried forward": "yes" if leaf.column in carried else "",
                    })
    return pd.DataFrame(rows)
