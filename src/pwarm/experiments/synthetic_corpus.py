"""SYNTHETIC corpus for testing the E1 runner. Not data, never a result.

Real task ids (from config/apps.yaml), real tool names, made-up step times, plans that are
sometimes exact and sometimes drift. Only for tests and `e1_run --synthetic`."""
from pathlib import Path

import numpy as np
import yaml

from pwarm.agent.trace import Plan, Step, TaskTrace
from pwarm.split import app_task_ids, make_split

APPS = Path(__file__).resolve().parents[3] / "config" / "apps.yaml"
MODELS = {"claude-haiku-5-5": 5, "claude-sonnet-5-5": 2}  # repetitions, as in the real corpus


def one_trace(task_id: str, app: str, model: str, tools: list[str], rng) -> TaskTrace:
    n = int(rng.integers(0, 5))
    called = [tools[int(rng.integers(0, len(tools)))] for _ in range(n)]
    plan = list(called)
    if plan and rng.random() < 0.4:  # drift: the plan misses one call
        plan.pop(int(rng.integers(0, len(plan))))
    t, steps = 0.0, []

    def add(role, kind, dur, tool=None):
        nonlocal t
        steps.append(Step(0, role, kind, t, t + dur, tool, True))
        t += dur

    add("planner", "llm", float(rng.uniform(800, 2500)))
    plan_t = t
    for tool in called:
        add("actor", "llm", float(rng.uniform(500, 2000)))
        add("actor", "tool", float(rng.uniform(10, 60)), tool)
    add("actor", "llm", float(rng.uniform(500, 1500)))
    add("evaluator", "llm", float(rng.uniform(500, 1500)))
    return TaskTrace(task_id, app, "q", model, 0, (Plan(0, plan_t, tuple(plan)),), tuple(steps),
                     True, 0, 0, 0.0)


def make_corpus(seed: int = 0):
    """(traces, split) with the real 24 task ids; trace ids carry .r0, .r1, ... like the real ones."""
    cfg = yaml.safe_load(APPS.read_text(encoding="utf-8"))
    rng = np.random.default_rng(seed)
    traces = []
    for app, ids in app_task_ids(cfg).items():
        for task in ids:
            for model, reps in MODELS.items():
                traces += [one_trace(f"{task}.r{r}", app, model, cfg["apps"][app]["tools"], rng)
                           for r in range(reps)]
    return traces, make_split(app_task_ids(cfg))


def make_fresh_corpus(seed: int = 1):
    """SYNTHETIC stand-in for the fresh traces: ids logs-9 .. logs-16 and so on, never the v1 ids."""
    cfg = yaml.safe_load(APPS.read_text(encoding="utf-8"))
    rng = np.random.default_rng(seed)
    traces = []
    for app, spec in cfg["apps"].items():
        for n in range(9, 17):
            for model, reps in MODELS.items():
                traces += [one_trace(f"{app}-{n}.r{r}", app, model, spec["tools"], rng)
                           for r in range(reps)]
    return traces
