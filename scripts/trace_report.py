"""Summarize the recorded traces used by the project.

Run from the repository root:

    python scripts/trace_report.py
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


def load_traces(folder: Path) -> list[dict[str, Any]]:
    """Load non-empty JSON lines from every JSONL file in a folder."""
    traces = []
    for path in sorted(folder.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                traces.append(json.loads(line))
    return traces


def tool_call_count(trace: dict[str, Any]) -> int:
    return sum(step["kind"] == "tool" for step in trace["steps"])


def failure_reason(trace: dict[str, Any]) -> str:
    """Return the recorded failure reason, if the trace schema provides one."""
    return "not recorded in trace schema (completed=false)"


def summarize(traces: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the report data from trace objects."""
    failed = sorted((t for t in traces if not t["completed"]), key=lambda t: t["task_id"])
    multi_plan = sorted((t for t in traces if len(t["plans"]) > 1),
                        key=lambda t: t["task_id"])
    longest = sorted(((tool_call_count(t), t["task_id"]) for t in traces),
                     key=lambda row: (-row[0], row[1]))[:5]
    return {
        "traces_per_model": Counter(t["model_id"] for t in traces),
        "traces_per_app": Counter(t["app"] for t in traces),
        "traces_per_task": Counter(t["task_id"].rsplit(".r", 1)[0] for t in traces),
        "failed": [(t["task_id"], failure_reason(t)) for t in failed[:10]],
        "multi_plan": [(t["task_id"], len(t["plans"])) for t in multi_plan],
        "longest": longest,
    }


def _section(title: str) -> list[str]:
    return [f"## {title}", ""]


def render_report(traces: list[dict[str, Any]]) -> str:
    summary = summarize(traces)
    out = ["# Trace sanity report", "", f"Total trace records: {len(traces)}", ""]

    out += _section("Traces per model")
    out += ["| Model | Traces |", "| --- | ---: |"]
    out += [f"| {key} | {value} |"
            for key, value in sorted(summary["traces_per_model"].items())]
    out.append("")

    out += _section("Traces per app")
    out += ["| App | Traces |", "| --- | ---: |"]
    out += [f"| {key} | {value} |"
            for key, value in sorted(summary["traces_per_app"].items())]
    out.append("")

    out += _section("Traces per task id")
    out += ["| Task id | Traces |", "| --- | ---: |"]
    out += [f"| {key} | {value} |"
            for key, value in sorted(summary["traces_per_task"].items())]
    out.append("")

    out += _section("Failed traces")
    if summary["failed"]:
        out += ["| Trace id | Failure reason |", "| --- | --- |"]
        out += [f"| {task_id} | {reason} |" for task_id, reason in summary["failed"]]
    else:
        out.append("None.")
    out.append("")

    out += _section("Traces with more than one Planner iteration")
    if summary["multi_plan"]:
        out += ["| Trace id | Planner iterations |", "| --- | ---: |"]
        out += [f"| {task_id} | {iterations} |"
                for task_id, iterations in summary["multi_plan"]]
    else:
        out.append("None.")
    out.append("")

    out += _section("Five longest traces by tool-call count")
    out += ["| Trace id | Tool calls |", "| --- | ---: |"]
    out += [f"| {task_id} | {count} |" for count, task_id in summary["longest"]]
    return "\n".join(out) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path, nargs="?", default=Path("data/traces/main"))
    args = parser.parse_args()
    print(render_report(load_traces(args.folder)), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
