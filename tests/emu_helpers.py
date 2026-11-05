"""Builders and stand-in policies for emulator tests (hand-made traces, no LLM)."""
from pwarm.agent.trace import Plan, Step, TaskTrace
from pwarm.emu import EmuConfig, FunctionSpec, Prewarm

CFG = EmuConfig(cold_start_ms=100.0, keep_alive_s=10.0, warm_overhead_ms=0.0, ping_handler_ms=5.0,
                merged_cold_start_multiplier=1.0, price_per_request_usd=1e-6,
                price_per_gb_second_usd=2e-5, actor_memory_mb=512)


def llm(role, dur):
    return (role, "llm", dur, None)


def tool(name, dur):
    return ("actor", "tool", dur, name)


def build(task_id, items, plan_tools=("a.x",)):
    """items: tuples (role, kind, dur, tool); ("gap", ms); or a list of tuples that start together.

    Steps run back to back, except a list (parallel group) and gaps. The plan is ready at the
    end of the first planner step."""
    cursor, steps, plans = 0.0, [], []
    for it in items:
        if it[0] == "gap":
            cursor += it[1]
            continue
        group = it if isinstance(it, list) else [it]
        end = cursor
        for role, kind, dur, name in group:
            steps.append(Step(0, role, kind, cursor, cursor + dur, name, True))
            end = max(end, cursor + dur)
            if role == "planner" and not plans:
                plans.append(Plan(0, cursor + dur, tuple(plan_tools)))
        cursor = end
    steps.sort(key=lambda s: s.t_start_ms)
    return TaskTrace(task_id, "app", "q", "m", 0, tuple(plans), tuple(steps), True, 0, 0, 0.0)


def single_fn(tools=("a.x",), mem=512, fid="F"):
    return {fid: FunctionSpec(fid, frozenset(tools), mem)}


class StandInPolicy:
    """Base for test policies. Real policies come in SC-06."""
    name = "standin"
    uses_future = False
    tick_ms = None

    def layout(self, tools, train):
        raise NotImplementedError

    def on_event(self, ev, view):
        return []


class PrewarmAtPlan(StandInPolicy):
    name = "prewarm_at_plan"

    def __init__(self, fid):
        self.fid = fid

    def on_event(self, ev, view):
        return [Prewarm(self.fid)] if ev.kind == "PLAN_READY" else []


class Ticker(StandInPolicy):
    name = "ticker"

    def __init__(self, fid, tick_ms):
        self.fid, self.tick_ms, self.ticks = fid, tick_ms, []

    def on_event(self, ev, view):
        if ev.kind == "TICK":
            self.ticks.append(ev.t_ms)
            return [Prewarm(self.fid)]
        return []


class Oracle(StandInPolicy):
    name = "oracle"
    uses_future = True
