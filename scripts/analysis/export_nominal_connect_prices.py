#!/usr/bin/env python3
"""Export 2027 CONNECT price indicators in nominal USD alongside CHIPS scores.

The mobile basket and fixed-broadband columns are published in PPP$; this
divides them by ``PPP_factor_2025`` (FCRF / PA.NUS.PPP, from
data/denominators.csv) to get nominal USD. The smartphone price is already
published in nominal USD. Scores come from the dashboard's own CHIPS engine on
the 2027 Absolute dataset (default z-score method, 0-1 scale); they are not
recomputed on the nominal values.

Output: deliverables/nominal-connect-prices/connect_nominal_with_chips.csv
Run:    ./.venv/bin/python scripts/analysis/export_nominal_connect_prices.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips, chips_hierarchy as H  # noqa: E402
from core.loader import DATA_FILE, load_app_data  # noqa: E402

ABSOLUTE = ROOT / "data" / "SIDE 2027 - Absolute.csv"
DENOMINATORS = ROOT / "data" / "denominators.csv"
OUT = ROOT / "deliverables" / "nominal-connect-prices" / "connect_nominal_with_chips.csv"

# Absolute columns -> (nominal output header, needs PPP-factor division).
COLUMNS = [
    ("Price of mobile data and voice basket (HC)  (PPP)", "Mobile HC (USD)", True),
    ("Price of mobile data and voice basket (LC) (PPP)", "Mobile LC (USD)", True),
    ("Price of cheapest smartphone (USD)", "Smartphone (USD)", False),
    ("Price of fixed broadband internet (PPP)", "Fixed broadband (USD)", True),
]


def num(cell: str) -> float | None:
    try:
        return float((cell or "").replace(",", "").strip())
    except ValueError:
        return None


def main() -> int:
    data = load_app_data(DATA_FILE)
    pillars, _ = H.resolve_hierarchy(data.numeric_df.columns)
    scores = chips.chips_table(
        data, pillars=pillars, include_subpillars=True
    ).set_index("Country")

    with DENOMINATORS.open(newline="", encoding="utf-8") as fh:
        den = list(csv.DictReader(fh))
    factor = {
        row["Country"].strip(): num(row["PPP_factor_2025"]) for row in den
    }

    with ABSOLUTE.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    hdr = rows[0]
    col_specs = [(hdr.index(name), needs_ppp) for name, _, needs_ppp in COLUMNS]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "Country",
                *[label for _, label, _ in COLUMNS],
                "CONNECT · Affordability",
                "CONNECT",
                "CHIPS",
            ]
        )
        for row in rows[1:]:
            country = row[0].strip()
            if not country or country == "Coefficient of variation":
                continue
            f = factor[country]
            nominal = []
            for i, needs_ppp in col_specs:
                value = num(row[i])
                if value is None:
                    nominal.append("")
                elif needs_ppp:
                    nominal.append("" if not f else f"{value / f:.2f}")
                else:
                    nominal.append(f"{value:.2f}")
            score = scores.loc[country]
            writer.writerow(
                [
                    country,
                    *nominal,
                    f"{float(score['CONNECT · Affordability']):.3f}",
                    f"{float(score['CONNECT']):.3f}",
                    f"{float(score['chips']):.3f}",
                ]
            )
    print(f"Wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
