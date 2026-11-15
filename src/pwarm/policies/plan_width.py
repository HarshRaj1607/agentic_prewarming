"""plan_width (v2, variant A): prewarm one instance per planned call to each function.

plan_all prewarms each planned function once. When the plan lists several calls that live in the
same function (two tools of one server, or one tool twice), the Actor often issues them together,
and one instance serves only one call at a time, so the others start cold. plan_width starts as many
instances as the plan has entries for that function. No parameters.

The engine already starts a new instance for every Prewarm of a function that has no idle instance,
so repeating Prewarm(f) N times in one list starts N instances; no emulator change is needed. A
function that is already warm or starting is skipped, as in plan_all (D6): there is no top-up,
because a Prewarm of a function with an idle instance is only a ping.
"""
from collections import Counter

from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm


class PlanWidth:
    name = "plan_width"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int]):
        self.server_memory_mb = server_memory_mb

    def layout(self, tools, train) -> Layout:
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if ev.kind != "PLAN_READY" or not view.plan:
            return []
        entries = Counter(view.function_of[t] for t in view.plan if t in view.function_of)
        out: list[Prewarm] = []
        for fid, n in entries.items():  # Counter keeps first-appearance order
            if fid in view.warm_functions or fid in view.starting_functions:
                continue
            out += [Prewarm(fid)] * n
        return out
