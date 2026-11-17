"""specbox_style (v2, descriptive only; no hypothesis, no verdict): a SpecBox-inspired baseline.

It is history_only with a confidence gate. The same first-order Markov model of the next tool
(`markov.py`, Laplace add-one), the same moments (PLAN_READY and every Actor LLM_START), the same
skip of a function that is already warm or starting. The difference: only the top-1 candidate is
prewarmed, and only when its probability is at least 0.6 (SPECBOX_THRESHOLD, a value taken from the
SpecBox paper as stated by Harsh, not tuned here).

Not implemented, and stated in PREREG_v2.md: the paper's cold-start threshold (lambda, no units given
in the paper, so it cannot be set without inventing a number) and its keyword/streaming component
(it reads the streamed LLM text, which a recorded trace does not contain). This is therefore a
simplified stand-in, not a reproduction of SpecBox.
"""
from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm
from pwarm.policies.markov import START, MarkovModel

SPECBOX_THRESHOLD = 0.6


class SpecBoxStyle:
    name = "specbox_style"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int], threshold: float = SPECBOX_THRESHOLD):
        self.server_memory_mb = server_memory_mb
        self.threshold = threshold
        self.model: MarkovModel | None = None

    def layout(self, tools, train) -> Layout:
        self.model = MarkovModel.fit(train, list(tools))
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if self.model is None:
            raise RuntimeError("specbox_style: call layout(tools, train) before running")
        if not (ev.kind == "PLAN_READY" or (ev.kind == "LLM_START" and ev.role == "actor")):
            return []
        last = view.called[-1] if view.called else START
        top = self.model.top(last)
        if self.model.prob(last, top) < self.threshold:
            return []
        fid = view.function_of.get(top)
        if fid is None or fid in view.warm_functions or fid in view.starting_functions:
            return []
        return [Prewarm(fid)]
