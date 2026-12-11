#!/usr/bin/env python3
"""Check the 112-row traceability map for the use-grill rewrite."""

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
LIMIT = 5_130


def main() -> int:
    new = (ROOT / "use-grill/SKILL.md").read_text(encoding="utf-8")
    mapping = (ROOT / "evals/fast/use-grill-atoms.md").read_text(encoding="utf-8")
    headings = {line.strip() for line in new.splitlines() if line.startswith("#")}

    rows = [
        line
        for line in mapping.splitlines()
        if re.match(r"^\| A\d{3} \| L\d+ \| .+ \| .+ \|$", line)
    ]
    problems: list[str] = []
    if len(rows) != 112:
        problems.append(f"expected 112 rows, got {len(rows)}")
    if len(new) > LIMIT:
        problems.append(f"use-grill is {len(new)} chars, limit {LIMIT}")

    ids: list[str] = []
    old_lines: list[int] = []
    for row in rows:
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        if len(cells) != 4:
            problems.append(f"bad row: {row}")
            continue
        atom_id, old, _text, target = cells
        ids.append(atom_id)
        old_lines.append(int(old[1:]))
        if target == "front matter":
            if not new.startswith("---\nname: use-grill"):
                problems.append("front matter missing")
        elif target == "HARD-GATE":
            if "<HARD-GATE>" not in new:
                problems.append("HARD-GATE missing")
        elif target not in headings:
            problems.append(f"target not a heading: {target!r}")

    if len(set(ids)) != len(ids):
        problems.append("duplicate atom id")
    if len(set(old_lines)) != len(old_lines):
        problems.append("duplicate old line")
    if any(not 1 <= line <= 177 for line in old_lines):
        problems.append("old line outside 1..177")

    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        return 1
    print(
        f"ok: 112 atoms mapped; use-grill {len(new)} chars / {len(rows)} rows; "
        f"{len(headings)} target headings"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
