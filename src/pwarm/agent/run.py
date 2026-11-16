"""Run tasks through the agent and append traces to <out-dir>/<model>__<label>.jsonl.

Example (smoke run):
    python -m pwarm.agent.run --tasks research-1,research-2,logs-2,logs-5,report-3 --label smoke
Tasks run one at a time so tool timings are not disturbed by other tasks.
"""
import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import yaml

from pwarm.agent.budget import Budget, BudgetExceeded, Meter, load_prices
from pwarm.agent.env import load_env
from pwarm.agent.llm import ClaudeLLM
from pwarm.agent.loop import run_task
from pwarm.agent.mcp_pool import McpPool
from pwarm.agent.trace import to_json_line, validate

ROOT = Path(__file__).resolve().parents[3]


def pick_tasks(apps: dict, wanted: str) -> list[tuple[str, str, str, list[str]]]:
    """Return (task_id, app, query, app_tools) for the requested task ids ('all' = every task)."""
    out = [(t["id"], name, t["query"], app["tools"])
           for name, app in apps.items() for t in app["tasks"]]
    if wanted == "all":
        return out
    ids = wanted.split(",")
    known = {t[0] for t in out}
    missing = [i for i in ids if i not in known]
    if missing:
        raise SystemExit(f"unknown task ids: {missing}")
    return [t for t in out if t[0] in ids]


async def main(args) -> int:
    load_env(ROOT / ".env")
    model_id = args.model or os.environ.get("LLM_MODEL_ID", "")
    cap = float(args.budget if args.budget is not None else os.environ.get("LLM_BUDGET_USD", "10"))
    if not model_id:
        raise SystemExit("no model: pass --model or set LLM_MODEL_ID in .env")
    apps = yaml.safe_load((ROOT / args.apps_file).read_text(encoding="utf-8"))["apps"]
    tasks = pick_tasks(apps, args.tasks)

    budget = Budget(cap, ROOT / "runs" / "spend_ledger.jsonl")
    meter = Meter(ClaudeLLM(model_id), budget, load_prices(model_id))
    out_path = ROOT / args.out_dir / f"{model_id}__{args.label}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"model {model_id} | {len(tasks)} tasks x {args.reps} | cap {cap:.2f} USD, "
          f"already spent {budget.spent_usd:.4f} | out {out_path.name}")

    async with McpPool() as pool:
        for rep in range(args.reps):
            for task_id, app, query, app_tools in tasks:
                trace = await run_task(f"{task_id}.r{rep}", app, query, app_tools, pool, meter,
                                       seed=rep, max_iterations=args.max_iterations)
                if not trace.plans:  # failed before the Planner replied: nothing to keep
                    print(f"{trace.task_id:<14} NOT SAVED: failed before any plan was made")
                    continue
                line = to_json_line(trace)
                validate(json.loads(line))
                with out_path.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
                n_tools = sum(s.kind == "tool" for s in trace.steps)
                print(f"{trace.task_id:<14} completed={trace.completed!s:<5} tools={n_tools:<2} "
                      f"tok={trace.llm_tokens_in}/{trace.llm_tokens_out} "
                      f"cost=${trace.llm_cost_usd:.5f} total_spent=${budget.spent_usd:.4f}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", help="model id; default LLM_MODEL_ID from .env")
    p.add_argument("--tasks", default="all", help="comma-separated task ids, or 'all'")
    p.add_argument("--apps-file", default="config/apps.yaml",
                   help="file with the apps and tasks (config/fresh_tasks.yaml for prereg-v2)")
    p.add_argument("--reps", type=int, default=1)
    p.add_argument("--label", default="run", help="part of the output file name")
    p.add_argument("--out-dir", default="data/traces", help="folder for the trace file")
    p.add_argument("--budget", type=float, help="cap in USD; default LLM_BUDGET_USD")
    p.add_argument("--max-iterations", type=int, default=2)
    try:
        sys.exit(asyncio.run(main(p.parse_args())))
    except BudgetExceeded as e:
        print(f"ABORTED by spend cap: {e}")
        sys.exit(3)
