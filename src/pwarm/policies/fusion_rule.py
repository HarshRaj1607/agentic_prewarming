"""fusion_rule (decision D2): fuse tools that the training chains call together.

Inspired by Fusionize, not a reproduction: Fusionize fuses on profiled call graphs; this uses only
which tools each training trace called. SPEC's "at least half of the training tasks" cannot work
over all tasks (apps use different tools), so the share is taken among the chains that call
either tool of a pair.

A chain is one training trace, as the set of tools it called. Tools `a` and `b` fuse if, among the
chains that call a or b, at least `min_share` call both. Fused groups are joined transitively. The
layout starts all-separate; each group is pulled out into one function `fused_<n>` (memory = largest
member). Tools left behind stay in their server's function. Does nothing at run time.
"""
from itertools import combinations

from pwarm.emu.layouts import all_separate_layout, merged_function
from pwarm.emu.types import EmuView, Event, Layout, Prewarm
from pwarm.policies.markov import tool_sequence


class FusionRule:
    name = "fusion_rule"
    uses_future = False
    tick_ms = None

    def __init__(self, server_memory_mb: dict[str, int], min_share: float = 0.5):
        self.server_memory_mb = server_memory_mb
        self.min_share = min_share

    def layout(self, tools, train) -> Layout:
        """Fitted on the training traces it is given, and on nothing else."""
        groups = self.fused_groups(list(tools), train)
        fused = {t for g in groups for t in g}
        base = all_separate_layout([t for t in tools if t not in fused], self.server_memory_mb)
        out = dict(base)
        for n, group in enumerate(groups, start=1):
            fid = f"fused_{n}"
            out[fid] = merged_function(fid, group, self.server_memory_mb)
        return dict(sorted(out.items()))

    def fused_groups(self, tools: list[str], train) -> list[list[str]]:
        known = set(tools)
        chains = []
        for trace in train:
            called = set(tool_sequence(trace))
            if called - known:
                raise ValueError(f"tools outside the vocabulary: {sorted(called - known)}")
            chains.append(called)
        parent = {t: t for t in tools}  # union-find for the transitive closure

        def find(t):
            while parent[t] != t:
                parent[t] = parent[parent[t]]
                t = parent[t]
            return t

        for a, b in combinations(sorted(tools), 2):
            either = sum(1 for c in chains if a in c or b in c)
            both = sum(1 for c in chains if a in c and b in c)
            if either and both / either >= self.min_share:
                parent[find(a)] = find(b)
        members: dict[str, list[str]] = {}
        for t in tools:
            members.setdefault(find(t), []).append(t)
        return sorted(sorted(g) for g in members.values() if len(g) > 1)

    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]:
        return []
