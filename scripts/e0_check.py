"""Independently recompute the E0 coverage and drift counts."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


def trace_metrics(trace: dict[str, Any]) -> tuple[int, int, int]:
    """Return covered calls, total calls, and off-plan calls for one trace."""
    plans = {
        plan["iteration"]: Counter(plan["tools"])
        for plan in trace["plans"]
    }
    calls_by_iteration: dict[int, Counter[str]] = {}
    covered = 0
    total = 0
    off_plan = 0

    for step in trace["steps"]:
        if step["kind"] != "tool":
            continue
        total += 1
        iteration = step["iteration"]
        tool = step["tool"]
        plan = plans.get(iteration, Counter())
        calls = calls_by_iteration.setdefault(iteration, Counter())
        calls[tool] += 1
        if tool in plan:
            covered += 1
        if calls[tool] > plan.get(tool, 0):
            off_plan += 1

    return covered, total, off_plan


def iter_traces(paths: Iterable[Path]) -> Iterable[dict[str, Any]]:
    for path in paths:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    yield json.loads(line)


def check(paths: Iterable[Path]) -> tuple[int, int, int]:
    covered = total = off_plan = 0
    for trace in iter_traces(paths):
        trace_covered, trace_total, trace_off_plan = trace_metrics(trace)
        covered += trace_covered
        total += trace_total
        off_plan += trace_off_plan
    return covered, total, off_plan


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "trace_dir",
        nargs="?",
        type=Path,
        default=Path("data/traces/main"),
    )
    args = parser.parse_args()
    covered, total, off_plan = check(sorted(args.trace_dir.glob("*.jsonl")))
    coverage = covered / total if total else 0.0
    print(f"covered calls: {covered}")
    print(f"total calls: {total}")
    print(f"coverage: {coverage:.3f}")
    print(f"off-plan calls: {off_plan}")


if __name__ == "__main__":
    main()
