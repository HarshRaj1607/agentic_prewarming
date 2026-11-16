"""The four simple policies (SPEC 2.4): all_separate, all_merged, plan_all, oracle.

All use plain state-free rules, so nothing here can read the future. Only the oracle sets
`uses_future`; the engine then serves its calls warm and reports no cost.
"""
from pwarm.emu.layouts import all_separate_layout, merged_function
from pwarm.emu.types import EmuView, Event, Layout, Prewarm


class AllSeparate:
    """One function per tool server. Does nothing."""
    name = "all_separate"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int]):
        self.server_memory_mb = server_memory_mb

    def layout(self, tools, train) -> Layout:
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        return []


class AllMerged:
    """One function per application holding all of that app's tools (decision D1).

    A tool two apps share (calc, chart) is duplicated: each app has its own function, so the
    apps never share an instance. Memory is the largest member's. Does nothing at run time."""
    name = "all_merged"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int], app_tools: dict[str, list[str]]):
        self.server_memory_mb = server_memory_mb
        self.app_tools = app_tools

    def layout(self, tools, train) -> Layout:
        missing = sorted({t for ts in self.app_tools.values() for t in ts} - set(tools))
        if missing:
            raise ValueError(f"app tools missing from the tool list: {missing}")
        return {f"merged_{app}": merged_function(f"merged_{app}", list(ts), self.server_memory_mb,
                                                 app=app)
                for app, ts in sorted(self.app_tools.items())}

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        return []


class PlanAll:
    """At PLAN_READY, prewarm the function of every planned tool (decision D6).

    Each function once, in plan order, even if several planned tools share it. A function that is
    already warm or starting is skipped, and a planned tool that is not in the layout is ignored."""
    name = "plan_all"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int]):
        self.server_memory_mb = server_memory_mb

    def layout(self, tools, train) -> Layout:
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if ev.kind != "PLAN_READY" or not view.plan:
            return []
        out: list[str] = []
        for t in view.plan:
            fid = view.function_of.get(t)
            if fid is None or fid in out:
                continue
            if fid in view.warm_functions or fid in view.starting_functions:
                continue
            out.append(fid)
        return [Prewarm(f) for f in out]


class Oracle:
    """Upper bound on latency only: the engine serves every call warm. Its cost is never reported."""
    name = "oracle"
    uses_future = True
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int]):
        self.server_memory_mb = server_memory_mb

    def layout(self, tools, train) -> Layout:
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        return []
