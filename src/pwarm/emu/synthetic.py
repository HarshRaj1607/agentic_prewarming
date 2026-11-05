"""Synthetic traces and arrivals, only for tests and the speed check (SYNTHETIC, not data).

The real workload generator for E1 comes later (SC-07)."""
from numpy.random import Generator

from pwarm.agent.trace import Plan, Step, TaskTrace
from pwarm.emu.types import Arrival


def _add(steps: list, role: str, kind: str, start: float, dur: float, tool=None) -> float:
    """Append a step and return its end time."""
    steps.append(Step(0, role, kind, start, start + dur, tool, True))
    return start + dur


def make_traces(n: int, rng: Generator, tools: tuple[str, ...]) -> list[TaskTrace]:
    """Planner, 1 to 3 Actor turns (each an LLM call then 1 to 2 parallel tools), Evaluator.
    The plan is exactly the tools the Actor then calls."""
    out = []
    for k in range(n):
        steps: list[Step] = []
        planned: list[str] = []
        t = _add(steps, "planner", "llm", 0.0, round(float(rng.uniform(300, 900)), 3))
        t_plan = t
        for _ in range(int(rng.integers(1, 4))):
            t = _add(steps, "actor", "llm", t, round(float(rng.uniform(500, 2000)), 3))
            ends = []
            for _ in range(int(rng.integers(1, 3))):
                tool = tools[int(rng.integers(0, len(tools)))]
                planned.append(tool)
                ends.append(_add(steps, "actor", "tool", t, round(float(rng.uniform(10, 40)), 3),
                                 tool))
            t = max(ends)
        _add(steps, "evaluator", "llm", t, round(float(rng.uniform(300, 900)), 3))
        out.append(TaskTrace(f"syn{k}", "synthetic", "synthetic", "synthetic", 0,
                             (Plan(0, t_plan, tuple(planned)),), tuple(steps), True, 0, 0, 0.0))
    return out


def poisson_arrivals(traces: list[TaskTrace], n_tasks: int, mean_gap_ms: float,
                     rng: Generator) -> list[Arrival]:
    t, out = 0.0, []
    for i in range(n_tasks):
        t += float(rng.exponential(mean_gap_ms))
        trace = traces[int(rng.integers(0, len(traces)))]
        out.append(Arrival(f"task{i}", trace, t))
    return out
