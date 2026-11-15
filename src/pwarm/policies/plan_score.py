"""plan_score (SPEC 2.4): trust the Planner's plan, and fall back on history when the Actor drifts.

Per task it keeps `a` (trust in the plan) and `remaining` (planned tools not yet called).
At PLAN_READY and at every Actor LLM_START, each function with no warm or starting instance gets
    p = a * plan(f) + (1 - a) * hist(f)
and is prewarmed when p * cold_start_ms(f) > c_ms.

Known consequence, kept as SPEC says: p is at most 1, so with c_ms = 100 and a cold start of 100 ms
nothing is ever prewarmed (the policy then behaves like all_separate). See docs/decisions.md.
"""
from dataclasses import dataclass

from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm
from pwarm.policies.markov import START, MarkovModel


@dataclass(frozen=True)
class PlanScoreParams:
    """SPEC defaults. k=None means the whole remaining plan (ablation A6)."""
    k: int | None = 3
    a0: float = 0.8
    drift_decay: float = 0.5
    a_min: float = 0.2
    c_ms: float = 100.0

    def __post_init__(self):
        for name in ("a0", "drift_decay", "a_min"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if self.k is not None and self.k < 1:
            raise ValueError("k must be at least 1, or None for the whole plan")
        if self.c_ms < 0:
            raise ValueError("c_ms must not be negative")


class TaskState:
    def __init__(self, a: float, plan: tuple[str, ...]):
        self.a = a
        self.remaining = list(plan)


class PlanScore:
    name = "plan_score"
    uses_future = False
    tick_ms = None

    def __init__(self, params: PlanScoreParams, server_memory_mb: dict[str, int]):
        self.params = params
        self.server_memory_mb = server_memory_mb
        self.model: MarkovModel | None = None
        self.tasks: dict[str, TaskState] = {}  # by task id: tasks overlap in time

    def layout(self, tools, train) -> Layout:
        """All-separate layout. The history part is fitted here, on the training traces only."""
        self.model = MarkovModel.fit(train, list(tools))
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if ev.kind == "PLAN_READY":
            self.tasks[ev.task_id] = TaskState(self.params.a0, view.plan or ())
            return self.decide(ev.task_id, view)
        if ev.kind == "TOOL_CALL":
            self.note_call(ev.task_id, ev.tool)
        elif ev.kind == "LLM_START" and ev.role == "actor":
            return self.decide(ev.task_id, view)
        return []

    def note_call(self, task_id: str, tool: str) -> None:
        """A planned call leaves `remaining`; any other call is drift and lowers the trust."""
        state = self.tasks.get(task_id)
        if state is None:
            return
        if tool in state.remaining:
            state.remaining.remove(tool)  # removes the first occurrence
        else:
            state.a = max(self.params.a_min, state.a * self.params.drift_decay)

    def decide(self, task_id: str, view: EmuView) -> list[Prewarm]:
        state = self.tasks.get(task_id)
        if state is None or self.model is None:
            return []
        window = state.remaining if self.params.k is None else state.remaining[:self.params.k]
        last = view.called[-1] if view.called else START
        by_function: dict[str, list[str]] = {}
        for tool, fid in view.function_of.items():
            by_function.setdefault(fid, []).append(tool)
        out = []
        for fid in sorted(by_function):
            if fid in view.warm_functions or fid in view.starting_functions:
                continue
            tools = by_function[fid]
            in_plan = 1.0 if any(t in window for t in tools) else 0.0
            history = max(self.model.prob(last, t) for t in tools)
            p = state.a * in_plan + (1.0 - state.a) * history
            if p * view.cold_start_ms[fid] > self.params.c_ms:
                out.append(Prewarm(fid))
        return out
