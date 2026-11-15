"""history_only (decisions D4 and D6): prewarm what a Markov model of past tasks says comes next.

A simplified stand-in for SpecBox-style prediction, not a reproduction. It uses the shared model in
`markov.py` (the same one `plan_score` uses, so ablation A2 has the same smoothing), fitted inside
`layout` on the training traces it is given. It ignores the plan.

It acts when `plan_score` does: at PLAN_READY and at every Actor LLM_START. It predicts the single
most likely next tool from the last tool the task called (the start token if none) and prewarms that
tool's function, unless that function is already warm or starting. All-separate layout.
"""
from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm
from pwarm.policies.markov import START, MarkovModel


class HistoryOnly:
    name = "history_only"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int]):
        self.server_memory_mb = server_memory_mb
        self.model: MarkovModel | None = None

    def layout(self, tools, train) -> Layout:
        self.model = MarkovModel.fit(train, list(tools))
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if self.model is None:
            raise RuntimeError("history_only: call layout(tools, train) before running")
        if not (ev.kind == "PLAN_READY" or (ev.kind == "LLM_START" and ev.role == "actor")):
            return []
        last = view.called[-1] if view.called else START
        fid = view.function_of.get(self.model.top(last))
        if fid is None or fid in view.warm_functions or fid in view.starting_functions:
            return []
        return [Prewarm(fid)]
