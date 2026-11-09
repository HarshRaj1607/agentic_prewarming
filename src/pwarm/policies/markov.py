"""First-order Markov model of the next tool (SPEC 2.4), shared by `plan_score` and `history_only`.

One model for both, so the history-only ablation (A2) and `plan_score` use the same smoothing.
Fit on training traces only: the caller passes just those.
"""
from collections import Counter

from pwarm.agent.trace import TaskTrace

START = "<start>"  # the "last tool" before a task has called anything


def tool_sequence(trace: TaskTrace) -> list[str]:
    """The tools a task called, in start order (steps are stored sorted by start time).
    Failed calls count: the Actor did call the tool."""
    return [s.tool for s in trace.steps if s.kind == "tool"]


class MarkovModel:
    def __init__(self, tools: list[str], pairs: Counter):
        self.tools = sorted(tools)
        self.pairs = pairs
        self.row_total: Counter = Counter()
        for (last, _), n in pairs.items():
            self.row_total[last] += n

    @classmethod
    def fit(cls, traces: list[TaskTrace], tools: list[str]) -> "MarkovModel":
        known = set(tools)
        pairs: Counter = Counter()
        for tr in traces:
            seq = tool_sequence(tr)
            for t in seq:
                if t not in known:
                    raise ValueError(f"tool {t} in a training trace is not in the vocabulary")
            # pairs (previous, next); the list of previous tools is one longer on purpose
            for last, nxt in zip([START, *seq], seq, strict=False):
                pairs[(last, nxt)] += 1
        return cls(tools, pairs)

    def prob(self, last: str, nxt: str) -> float:
        """Laplace smoothing (add one): (count + 1) / (times `last` was followed + vocabulary size).
        A tool never seen in a row gives the uniform 1 / vocabulary size."""
        if nxt not in self.tools:
            raise ValueError(f"tool {nxt} is not in the vocabulary")
        return (self.pairs[(last, nxt)] + 1) / (self.row_total[last] + len(self.tools))

    def top(self, last: str) -> str:
        """The most likely next tool; ties go to the smaller name, so results are deterministic."""
        return min(self.tools, key=lambda t: (-self.prob(last, t), t))
