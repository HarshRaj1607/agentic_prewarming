"""specbox_style_tool and specbox_style_server (v2, descriptive only; no hypothesis, no verdict).

SpecBox-inspired stand-ins for the cross-step part of SpecBox (arXiv 2607.23933, section 3.2,
Eqs. 3 to 7; see docs/prior_work_notes.md). Both:
- act only at TOOL_CALL, while the current tool is running, to prefetch for the next step; nothing is
  predicted for the first step (the paper has no Markov prediction for it);
- use a first-order Markov model with Laplace add-one (alpha = 1), fitted offline on the training
  traces it is given (the paper updates it online; this one is not updated during a replay);
- exclude the current state from the candidates, keep the top-1 (B = 1 per tool call), and prewarm it
  only if its probability is at least 0.6 (tau = 0.6), unless its function is already warm or starting.

They differ in what a state is, because the paper does not say which it uses for its experiments
(a "sandbox type or a typed tool-state tuple", p. 6):
- specbox_style_tool: states are tools; the predicted tool's function is prewarmed.
- specbox_style_server: states are MCP servers (SpecBox's sandbox types); every function of the
  predicted server is prewarmed.

Not implemented, and stated in PREREG_v2.md: the cold-start threshold lambda (no unit given in the
paper), the keyword and semantic routers with union assembly (they read streamed tokens), the semantic
result cache and the out-of-band data path. These are stand-ins, not reproductions of SpecBox.
"""
import dataclasses

from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm
from pwarm.policies.markov import MarkovModel

SPECBOX_THRESHOLD = 0.6  # tau, Eq. 6 and p. 7 of the paper
SPECBOX_BUDGET = 1       # B, Eq. 7 and p. 7: one prefetched state per step (here: per tool call)


def server_of(tool: str) -> str:
    return tool.split(".", 1)[0]


class _SpecBoxStyle:
    """Shared rule. A subclass says what a state is (`state_of`), how to fit (`fit`) and what to
    prewarm for a predicted state (`functions_of`)."""
    name = ""
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int], threshold: float = SPECBOX_THRESHOLD):
        self.server_memory_mb = server_memory_mb
        self.threshold = threshold
        self.model: MarkovModel | None = None

    def layout(self, tools, train) -> Layout:
        self.model = self.fit(list(tools), train)
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if self.model is None:
            raise RuntimeError(f"{self.name}: call layout(tools, train) before running")
        if ev.kind != "TOOL_CALL" or ev.tool is None:
            return []
        current = self.state_of(ev.tool)
        # Eq. 5 (without lambda), Eq. 6, Eq. 7: drop the current state, keep P >= tau, take the top B
        likely = [s for s in self.model.tools
                  if s != current and self.model.prob(current, s) >= self.threshold]
        likely.sort(key=lambda s: (-self.model.prob(current, s), s))
        return [Prewarm(f) for state in likely[:SPECBOX_BUDGET] for f in self.functions_of(state, view)
                if f not in view.warm_functions and f not in view.starting_functions]

    def state_of(self, tool: str) -> str:
        raise NotImplementedError

    def fit(self, tools: list[str], train) -> MarkovModel:
        raise NotImplementedError

    def functions_of(self, state: str, view: EmuView) -> list[str]:
        raise NotImplementedError


class SpecBoxStyleTool(_SpecBoxStyle):
    name = "specbox_style_tool"

    def state_of(self, tool: str) -> str:
        return tool

    def fit(self, tools, train) -> MarkovModel:
        return MarkovModel.fit(train, tools)

    def functions_of(self, state: str, view: EmuView) -> list[str]:
        fid = view.function_of.get(state)
        return [] if fid is None else [fid]


class SpecBoxStyleServer(_SpecBoxStyle):
    name = "specbox_style_server"

    def state_of(self, tool: str) -> str:
        return server_of(tool)

    def fit(self, tools, train) -> MarkovModel:
        """The same model over servers: every tool step of a training trace becomes its server."""
        as_servers = [dataclasses.replace(t, steps=tuple(
            dataclasses.replace(s, tool=server_of(s.tool)) if s.kind == "tool" else s
            for s in t.steps)) for t in train]
        return MarkovModel.fit(as_servers, sorted({server_of(t) for t in tools}))

    def functions_of(self, state: str, view: EmuView) -> list[str]:
        """All functions that hold a tool of the predicted server, once each, in name order."""
        return sorted({fid for tool, fid in view.function_of.items() if server_of(tool) == state})
