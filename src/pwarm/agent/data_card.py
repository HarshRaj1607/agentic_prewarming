"""Write a data card for a folder of trace files. Every number comes from the traces.

    python -m pwarm.agent.data_card data/traces/pilot --title Pilot --date 2026-11-05 \
        --note "Pilot run: checks the pipeline and prompts. Not for results."
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from pwarm.agent.budget import load_prices


def load_traces(folder: Path) -> list[dict]:
    return [json.loads(line) for f in sorted(folder.glob("*.jsonl"))
            for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]


def overlapping_tool_calls(trace: dict) -> int:
    """Number of tool steps that start while another tool step of the same task is running."""
    tools = [s for s in trace["steps"] if s["kind"] == "tool"]
    return sum(any(o is not s and o["t_start_ms"] <= s["t_start_ms"] < o["t_end_ms"]
                   for o in tools) for s in tools)


def build_card(folder: Path, title: str, date: str, note: str) -> str:
    traces = load_traces(folder)
    models = sorted({t["model_id"] for t in traces})
    by_app = defaultdict(list)
    for t in traces:
        by_app[t["app"]].append(t)
    tool_steps = [s for t in traces for s in t["steps"] if s["kind"] == "tool"]
    llm_steps = [s for t in traces for s in t["steps"] if s["kind"] == "llm"]
    failed = [t for t in traces if not t["completed"]]
    per_tool = Counter(s["tool"] for s in tool_steps)
    out = [f"# Data card: {title}", "", (f"Folder: `{folder.as_posix()}`. Generated {date} by "
            "`python -m pwarm.agent.data_card`; every number below is computed from the trace files."),
           "", f"**{note}**", "", "## What this is", "",
           ("Agent traces from a Planner, Actor, Evaluator loop with real LLM calls and real calls "
            "to five local MCP servers. Tool timings are local runs, not Lambda. The papers and "
            "the log the tools read are synthetic (see `docs/decisions.md`). The Actor treats the "
            "plan as guidance, not a rule. The LLM cannot be seeded, so `seed` is the repetition "
            "index."), "", "## Counts", "", "| Item | Value |", "| --- | --- |",
           f"| Model(s) | {', '.join(models)} |", f"| Traces | {len(traces)} |",
           f"| Completed | {len(traces) - len(failed)} |", f"| Failed (marked, kept) | {len(failed)} |",
           f"| Distinct tasks | {len({t['task_id'].rsplit('.r', 1)[0] for t in traces})} |",
           f"| Apps | {len(by_app)} ({', '.join(sorted(by_app))}) |",
           f"| LLM calls | {len(llm_steps)} |", f"| Tool calls | {len(tool_steps)} |",
           f"| Failed tool calls | {sum(not s['ok'] for s in tool_steps)} |",
           (f"| Traces with more than one Planner iteration | "
            f"{sum(len(t['plans']) > 1 for t in traces)} |"),
           (f"| Tool calls that overlap another call of the same task (parallel) | "
            f"{sum(overlapping_tool_calls(t) for t in traces)} |"),
           (f"| Tokens in / out | {sum(t['llm_tokens_in'] for t in traces)} / "
            f"{sum(t['llm_tokens_out'] for t in traces)} |"), "", "## Per app", "",
           "| App | Traces | Completed | Tool calls |", "| --- | --- | --- | --- |"]
    for app, ts in sorted(by_app.items()):
        n_tools = sum(s["kind"] == "tool" for t in ts for s in t["steps"])
        out.append(f"| {app} | {len(ts)} | {sum(t['completed'] for t in ts)} | {n_tools} |")
    out += ["", "## Tool calls per tool", "", "| Tool | Calls |", "| --- | --- |"]
    out += [f"| {k} | {v} |" for k, v in sorted(per_tool.items())]
    out += ["", "## Spend (USD, from the token counts and the price table)", "",
            "| Model | Traces | Spend | Mean per trace |", "| --- | --- | --- | --- |"]
    for m in models:
        ts = [t for t in traces if t["model_id"] == m]
        spend = sum(t["llm_cost_usd"] for t in ts)
        pin, pout = load_prices(m)
        out.append(f"| {m} (in {pin}, out {pout} USD per 1M tokens) | {len(ts)} | "
                   f"{spend:.4f} | {spend / len(ts):.5f} |")
    out += ["", "## Failures", ""]
    if failed:
        out += ["| Trace | Planner iterations | Tool calls |", "| --- | --- | --- |"]
        out += [f"| {t['task_id']} | {len(t['plans'])} | "
                f"{sum(s['kind'] == 'tool' for s in t['steps'])} |" for t in failed]
    else:
        out.append("No failed traces. A run that fails before the Planner replies is not saved; "
                   "such runs are printed as NOT SAVED in the run log and are not counted here.")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--title", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--out", type=Path, help="default: <folder>/DATA_CARD.md")
    a = p.parse_args()
    (a.out or a.folder / "DATA_CARD.md").write_text(
        build_card(a.folder, a.title, a.date, a.note), encoding="utf-8", newline="\n")
