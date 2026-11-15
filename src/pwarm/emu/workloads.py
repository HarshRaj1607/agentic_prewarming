"""Arrival generators for E1 and E2 (config/workloads.yaml). Emulated workloads, not measured.

Same seed gives the same arrival times and the same trace draws, so every policy sees the
same tasks (paired comparison)."""
from collections import Counter
from pathlib import Path

import numpy as np
import yaml

from pwarm.agent.trace import TaskTrace
from pwarm.emu.types import Arrival

WORKLOADS = Path(__file__).resolve().parents[3] / "config" / "workloads.yaml"


def load_workloads(path: Path = WORKLOADS) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def gaps_s(spec: dict, n: int, rng: np.random.Generator) -> np.ndarray:
    """n gaps in seconds. The first gap is the delay before the first task, so the start of a
    replication has every function cold."""
    if spec["process"] == "poisson":
        return rng.exponential(spec["mean_gap_s"], size=n)
    if spec["process"] == "bursts":
        size = spec["burst_size"]
        inside = rng.exponential(spec["within_gap_s"], size=n)
        between = rng.exponential(spec["between_gap_s"], size=n)
        starts_burst = np.arange(n) % size == 0
        return np.where(starts_burst, between, inside)
    raise ValueError(f"unknown arrival process: {spec['process']}")


def make_arrivals(traces: list[TaskTrace], spec: dict, n_tasks: int, seed: int) -> list[Arrival]:
    """n_tasks arrivals, traces drawn uniformly with replacement."""
    if not traces:
        raise ValueError("no traces to draw from")
    counts = Counter(t.task_id for t in traces)
    dup = sorted(i for i, n in counts.items() if n > 1)
    if dup:  # e.g. Haiku and Sonnet traces share ids (logs-1.r0): replay one model at a time
        raise ValueError(f"duplicate trace ids in the pool ({len(dup)}): {dup[:5]}")
    rng = np.random.default_rng(seed)
    times_ms = np.cumsum(gaps_s(spec, n_tasks, rng)) * 1000.0
    picks = rng.integers(0, len(traces), size=n_tasks)
    return [Arrival(f"task{i}", traces[int(p)], float(t))
            for i, (t, p) in enumerate(zip(times_ms, picks, strict=True))]
