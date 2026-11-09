"""Data types for the emulator (SPEC 2.2 and 2.3). Times are milliseconds."""
import json
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

import numpy as np
import yaml

from pwarm.agent.trace import TaskTrace

CONSTANTS = Path(__file__).resolve().parents[3] / "config" / "constants.yaml"


@dataclass(frozen=True)
class FunctionSpec:
    """app is None for a function shared by all apps. A function with an app serves only the
    tasks of that app, so a tool used by two apps can sit in one function per app (all_merged)."""
    id: str
    tools: frozenset[str]
    memory_mb: int
    app: str | None = None


Layout = Mapping[str, FunctionSpec]


@dataclass(frozen=True)
class Event:
    """What a policy is told. kind is PLAN_READY, LLM_START, LLM_END, TOOL_CALL, TOOL_RETURN
    or TICK. TICK has an empty task_id. role, iteration and tool are set where they apply."""
    t_ms: float
    kind: str
    task_id: str
    role: str | None = None
    iteration: int | None = None
    tool: str | None = None


@dataclass(frozen=True)
class Prewarm:
    function_id: str


@dataclass(frozen=True)
class EmuView:
    """A snapshot of the past and present, built fresh for every event.

    It holds only numbers, names and tuples of names: no trace, step or plan object, so a policy
    cannot look ahead. `plan` and `called` belong to the event's own task (None and () for TICK).
    """
    now_ms: float
    warm_functions: frozenset[str]      # functions with an idle, unexpired instance
    starting_functions: frozenset[str]  # functions with an unclaimed instance still starting
    plan: tuple[str, ...] | None        # latest plan of this task, None before PLAN_READY
    called: tuple[str, ...]             # tools this task has already called, in order
    cold_start_ms: Mapping[str, float]  # per function
    function_of: Mapping[str, str]      # tool -> function id, for the app of this task (TICK: unscoped functions only)


class Policy(Protocol):
    name: str
    uses_future: bool      # True only for the oracle
    tick_ms: float | None  # optional: ask for TICK events every tick_ms

    def layout(self, tools, train) -> Layout: ...
    def on_event(self, ev: Event, view: EmuView) -> list[Prewarm]: ...


class NullPolicy:
    """Does nothing (the all_separate behaviour). The real policies come in SC-06."""
    name = "null"
    uses_future = False
    tick_ms = None

    def layout(self, tools, train):
        raise NotImplementedError("pass a layout to emulate() directly")

    def on_event(self, ev, view):
        return []


@dataclass(frozen=True)
class EmuConfig:
    cold_start_ms: float
    keep_alive_s: float
    warm_overhead_ms: float
    ping_handler_ms: float
    merged_cold_start_multiplier: float
    price_per_request_usd: float
    price_per_gb_second_usd: float
    actor_memory_mb: int = 512

    @classmethod
    def from_constants(cls, cold_start_ms: float, keep_alive_s: float,
                       merged_cold_start_multiplier: float = 1.0, path: Path = CONSTANTS):
        """Grid values are passed in. Non-grid assumptions take the midpoint of their range
        (Harsh's decision, logged in docs/decisions.md); the multiplier defaults to SPEC's 1.0."""
        rows = yaml.safe_load(path.read_text(encoding="utf-8"))["constants"]

        def mid(name):
            lo, hi = min(rows[name]["range"]), max(rows[name]["range"])
            return (lo + hi) / 2

        return cls(cold_start_ms, keep_alive_s, mid("warm_overhead_ms"), mid("ping_handler_ms"),
                   merged_cold_start_multiplier, rows["lambda_price_per_request_usd"]["value"],
                   rows["lambda_price_per_gb_second_usd"]["value"],
                   max(rows["function_memory_mb"]["range"]))


@dataclass(frozen=True)
class Arrival:
    task_id: str
    trace: TaskTrace
    arrival_ms: float


@dataclass(frozen=True)
class CallRecord:
    task_id: str
    tool: str
    function_id: str
    issue_ms: float
    return_ms: float
    latency_ms: float
    exec_ms: float
    kind: str  # "warm", "cold", or "prewarm_wait" (waited for an instance a prewarm was starting)


@dataclass(frozen=True)
class Result:
    policy: str
    n_tasks: int
    calls: tuple[CallRecord, ...]
    prewarm_count: int
    cold_start_count: int  # instances started by a real call (prewarm starts are not counted)
    mcp_cost_usd: float | None    # None for a policy that uses the future (oracle): not reported
    actor_cost_usd: float | None
    total_cost_usd: float | None


def result_to_json(result: Result) -> str:
    """Deterministic text: sorted keys, no spaces."""
    return json.dumps(asdict(result), sort_keys=True, separators=(",", ":"))


def p95_ms(result: Result) -> float:
    """95th percentile of tool-call latency, linear interpolation (SPEC 2.5)."""
    return float(np.percentile([c.latency_ms for c in result.calls], 95, method="linear"))
