#!/usr/bin/env python3
"""Run the deterministic gate for the use-grill skill changes.

    python3 evals/fast/run.py             # 0 failures => exit 0
    python3 evals/fast/run.py --expect-red # exactly the 9 known failures => exit 0
    python3 evals/fast/run.py --list
"""

import argparse
import re
import sys
import time
from pathlib import Path

from bugs import BUGS
from checks import CHECK_NAMES, Check, run_checks


HERE = Path(__file__).resolve().parent


def parse_expected() -> set[str]:
    text = (HERE / "expected-failures.md").read_text(encoding="utf-8")
    return set(re.findall(r"^- `([a-z_]+)`", text, re.MULTILINE))


def validate_ledger() -> Check:
    problems: list[str] = []
    ids = [bug["id"] for bug in BUGS]
    deterministic = [bug for bug in BUGS if bug["layer"] == "deterministic"]
    llm_only = [bug for bug in BUGS if bug["layer"] == "llm-only"]
    if len(BUGS) != 20:
        problems.append(f"expected 20 entries, got {len(BUGS)}")
    if len(set(ids)) != len(ids):
        problems.append("duplicate bug id")
    if len(deterministic) != 12:
        problems.append(f"expected 12 deterministic, got {len(deterministic)}")
    if len(llm_only) != 8:
        problems.append(f"expected 8 llm-only, got {len(llm_only)}")
    for bug in deterministic:
        if bug["check"] not in CHECK_NAMES:
            problems.append(f"{bug['id']} points at unknown check {bug['check']!r}")
    for bug in llm_only:
        if bug["check"] is not None:
            problems.append(f"{bug['id']} is llm-only but has a check")
    return Check("ledger", not problems, "; ".join(problems) or "20 entries (12 + 8)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect-red", action="store_true")
    parser.add_argument("--list", action="store_true")
    args = parser.parse_args(argv)

    if args.list:
        print("\n".join(CHECK_NAMES))
        return 0

    started = time.perf_counter()
    checks = run_checks()
    checks.append(validate_ledger())
    elapsed_ms = (time.perf_counter() - started) * 1000

    for check in checks:
        mark = "PASS" if check.ok else "FAIL"
        print(f"{mark} {check.name}: {check.detail}")

    failures = {check.name for check in checks if not check.ok}
    print(f"checks: {len(checks)}; failures: {len(failures)}; elapsed: {elapsed_ms:.1f} ms")

    if args.expect_red:
        expected = parse_expected()
        missing = expected - failures
        unexpected = failures - expected
        if missing:
            print(f"missing expected failures: {sorted(missing)}")
        if unexpected:
            print(f"unexpected failures: {sorted(unexpected)}")
        ok = not missing and not unexpected and len(failures) == 9
        print("expected red matched" if ok else "expected red mismatch")
        return 0 if ok else 1

    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
