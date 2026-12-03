"""Audit value carry-over and CHIPS membership changes between two editions.

Read-only: prints the evidence used to curate
``data/reference/<year> - carried forward.csv`` and
``data/reference/<year> - CHIPS changes vs 2026.csv``.  Nothing is written.

Run from the repo root:
    ./.venv/bin/python scripts/analysis/audit_carry_forward.py            # 2026 -> 2027
    ./.venv/bin/python scripts/analysis/audit_carry_forward.py 2025 2026
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "SIDE_dashboard"))

from core import chips_hierarchy as H  # noqa: E402
from core.columns import canonical_key  # noqa: E402
from core.loader import load_app_data  # noqa: E402

DATA = ROOT / "data"


def load(year: str):
    return load_app_data(DATA / f"SIDE {year} - Absolute.csv").numeric_df.set_index("Country")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base", nargs="?", default="2026")
    ap.add_argument("new", nargs="?", default="2027")
    args = ap.parse_args()

    old = load(args.base)
    new = load(args.new)

    keys_old = {canonical_key(c): c for c in old.columns}
    keys_new = {canonical_key(c): c for c in new.columns}

    whole, partial = [], []
    for key in sorted(set(keys_new) & set(keys_old)):
        c_new, c_old = keys_new[key], keys_old[key]
        pair = new[c_new].to_frame("new").join(old[c_old].to_frame("old")).dropna()
        if pair.empty:
            continue
        same = int((pair["new"] == pair["old"]).sum())
        if same == len(pair):
            whole.append((c_new, same, len(pair)))
        elif same:
            partial.append((c_new, same, len(pair), same / len(pair)))

    print(f"== Whole-column carries: {args.base} -> {args.new} ==")
    for name, same, n in whole:
        print(f"  {same:3d}/{n:<3d}  {name}")
    print(f"\n== Partial carries (at least one identical cell) ==")
    for name, same, n, frac in sorted(partial, key=lambda x: -x[3]):
        print(f"  {same:3d}/{n:<3d} {frac * 100:5.1f}%  {name}")

    print(f"\n== CHIPS membership: {args.base} -> {args.new} ==")
    p_old, _ = H.resolve_hierarchy(list(old.columns))
    p_new, _ = H.resolve_hierarchy(list(new.columns))
    l_old = {leaf.name for leaf in H.all_leaves(p_old)}
    l_new = {leaf.name for leaf in H.all_leaves(p_new)}
    for name in sorted(l_old - l_new):
        print(f"  - {name}")
    for name in sorted(l_new - l_old):
        print(f"  + {name}")

    print(f"\n== Coverage drops among common indicators ==")
    by_name_old = {leaf.name: leaf for leaf in H.all_leaves(p_old)}
    by_name_new = {leaf.name: leaf for leaf in H.all_leaves(p_new)}
    for name in sorted(set(by_name_old) & set(by_name_new)):
        col_old = by_name_old[name].column
        col_new = by_name_new[name].column
        n_old = int(old[col_old].notna().sum()) if col_old in old.columns else 0
        n_new = int(new[col_new].notna().sum()) if col_new in new.columns else 0
        if n_new < n_old:
            print(f"  {n_old:3d} -> {n_new:3d}  {name}")


if __name__ == "__main__":
    main()
