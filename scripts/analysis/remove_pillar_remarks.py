#!/usr/bin/env python3
"""Strip the ``Remarks`` column from the 2027 pillar-wise working sheets.

The five sheets in ``data/2027 pillar-wise/`` carry a free-text ``Remarks``
column holding source and vintage notes ("2026 not released by ITU yet",
"Statista estimate, update Aug'26", ...).  Those notes are provenance, not
data: nothing in ``SIDE_dashboard/`` or ``scripts/`` reads the column, and the
consolidated ``SIDE 2027 - Absolute.csv`` never had it.

This script saves every non-empty note into a single sidecar
(``data/2027 pillar-wise/indicator-remarks.csv``) and then removes the column
from all five sheets.

The rewrite is minimal by design, so the diff is exactly one column:

* columns are located through ``header.index(...)``, never by position — the
  column sits at 3 in Connect and 5-6 in the others;
* the sheets' CRLF line endings are kept, as is the absence of a trailing
  newline (``sync_pillar_from_absolute.py`` relies on both);
* files that no longer have a ``Remarks`` column are left untouched, so the
  script can be re-run safely.

Run:
    ./.venv/bin/python scripts/analysis/remove_pillar_remarks.py --dry-run
    ./.venv/bin/python scripts/analysis/remove_pillar_remarks.py
"""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILLAR_DIR = ROOT / "data" / "2027 pillar-wise"
SIDECAR = PILLAR_DIR / "indicator-remarks.csv"

PILLARS = ("Connect", "Harness", "Innovate", "Protect", "Sustain")

# Connect has no Pillar column of its own.
PILLAR_LABELS = {
    "Connect": "CONNECT",
    "Harness": "HARNESS",
    "Innovate": "INNOVATE",
    "Protect": "PROTECT",
    "Sustain": "SUSTAINABILITY",
}

SIDECAR_HEADER = ["Pillar", "Dataset", "Sub -Pillar", "#", "Indicator", "Remarks"]


def read_sheet(path: Path) -> tuple[list[str], list[list[str]], bool]:
    """Raw rows plus whether the file ends with a newline."""
    raw = path.read_bytes()
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    return rows[0], rows[1:], raw.endswith(b"\n")


def cell(row: list[str], header: list[str], name: str) -> str:
    """Value of ``name`` in ``row``, '' when the sheet has no such column."""
    if name not in header:
        return ""
    at = header.index(name)
    return row[at].strip() if at < len(row) else ""


def write_sheet(path: Path, header: list[str], rows: list[list[str]], trailing: bool) -> None:
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\r\n").writerows([header, *rows])
    text = buffer.getvalue()
    if not trailing and text.endswith("\r\n"):
        text = text[: -len("\r\n")]
    path.write_bytes(text.encode("utf-8"))


def existing_sidecar() -> tuple[list[list[str]], list[list[str]]]:
    """(absolute, relative) rows already in the sidecar.

    Relative rows have no pillar sheet behind them, and once the sheets are
    stripped the absolute rows cannot be rebuilt either, so both are merged
    with anything freshly scraped rather than overwritten.
    """
    if not SIDECAR.exists():
        return [], []
    with SIDECAR.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        if "Dataset" not in header:
            return [], []
        at = header.index("Dataset")
        rows = list(reader)
    absolute = [row for row in rows if at < len(row) and row[at] == "Absolute"]
    relative = [row for row in rows if at < len(row) and row[at] == "Relative"]
    return absolute, relative


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="report, do not write")
    args = parser.parse_args()

    sidecar_rows: list[list[str]] = []
    stripped = unchanged = 0

    for pillar in PILLARS:
        filename = f"SIDE 2027 Absolute - {pillar}.csv"
        path = PILLAR_DIR / filename
        if not path.exists():
            raise SystemExit(f"missing sheet: {path}")
        header, rows, trailing = read_sheet(path)

        notes = []
        for row in rows:
            remark = cell(row, header, "Remarks")
            if not remark:
                continue
            notes.append(
                [
                    cell(row, header, "Pillar") or PILLAR_LABELS[pillar],
                    "Absolute",
                    cell(row, header, "Sub -Pillar"),
                    cell(row, header, "#"),
                    cell(row, header, "Indicator"),
                    remark,
                ]
            )
        sidecar_rows.extend(notes)

        print(f"{filename}: {len(rows)} rows, {len(notes)} remarks saved", end="")
        if "Remarks" not in header:
            print(" -> already stripped")
            unchanged += 1
            continue

        at = header.index("Remarks")
        header = header[:at] + header[at + 1 :]
        rows = [row[:at] + row[at + 1 :] for row in rows]
        widths = {len(row) for row in rows} | {len(header)}
        if len(widths) != 1:
            raise SystemExit(f"{filename}: ragged rows after strip: {sorted(widths)}")
        print(f" -> {len(header)} columns")
        if not args.dry_run:
            write_sheet(path, header, rows, trailing)
        stripped += 1

    print(
        f"\n{stripped} sheet(s) stripped, {unchanged} already clean, "
        f"{len(sidecar_rows)} remarks for {SIDECAR.relative_to(ROOT)}"
    )
    if args.dry_run:
        print("Dry run: no files written")
        return 0

    absolute_old, relative_rows = existing_sidecar()
    seen = {(row[0], row[4]) for row in sidecar_rows}
    merged = sidecar_rows + [
        row for row in absolute_old if (row[0], row[4]) not in seen
    ]
    with SIDECAR.open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\r\n").writerows(
            [SIDECAR_HEADER, *merged, *relative_rows]
        )
    print(
        f"Wrote {SIDECAR.relative_to(ROOT)} "
        f"({len(merged)} absolute, {len(relative_rows)} relative)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
