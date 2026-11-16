"""keep_warm (decision D3): ping every function every tau = tau_fraction x keep_alive_s.

The ping lands just before an idle instance would expire (tau_fraction 0.8), so instances stay
warm between tasks. The engine sends TICK events every `tick_ms` while any task is unfinished, so
nothing is pinged after the last task ends. A function that is already warm is pinged too: that
is what renews its idle timer. The layout is all-separate.
"""
from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.types import EmuView, Event, Layout, Prewarm


class KeepWarm:
    name = "keep_warm"
    uses_future = False

    def __init__(self, server_memory_mb: dict[str, int], keep_alive_s: float,
                 tau_fraction: float = 0.8):
        if keep_alive_s <= 0:
            raise ValueError("keep_alive_s must be positive")
        if not 0 < tau_fraction <= 1:
            raise ValueError("tau_fraction must be in (0, 1]")
        self.server_memory_mb = server_memory_mb
        self.tick_ms = tau_fraction * keep_alive_s * 1000.0

    def layout(self, tools, train) -> Layout:
        return all_separate_layout(list(tools), self.server_memory_mb)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        if ev.kind != "TICK":
            return []
        return [Prewarm(fid) for fid in sorted(set(view.function_of.values()))]
