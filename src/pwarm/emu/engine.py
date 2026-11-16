"""Deterministic discrete-event emulator of tool functions on FaaS (SPEC 2.2).

Replays recorded agent traces. LLM steps keep their recorded duration. Tool steps get a latency
from the instance model (warm, cold start, or waiting for a prewarm). Timelines dilate: a step
starts after every step that finished before it in the recording, plus the recorded gap, so one
delayed call delays everything after it.

Rules I chose where the spec is silent (all in docs/decisions.md):
- an instance is usable while now < idle_since + keep_alive (the boundary instant is expired);
- latency = wait (cold start or remaining prewarm time) + warm overhead + recorded exec time;
- the policy is told about a TOOL_CALL after the call has been served, so it cannot react to a
  call by warming the very instance that call needs;
- events at the same time run in creation order (a counter breaks ties).
"""
import heapq
import math
from collections import Counter, defaultdict
from types import MappingProxyType

from pwarm.agent.trace import TaskTrace
from pwarm.emu.types import (
    Arrival,
    CallRecord,
    EmuConfig,
    EmuView,
    Event,
    Layout,
    Policy,
    Result,
)

EPS = 1e-9


def ceil_ms(x: float) -> int:
    """Billing rounds up to whole milliseconds (rounding first removes float noise)."""
    return math.ceil(round(x, 6))


class Instance:
    __slots__ = ("claimed", "free_at", "id", "ready_at")

    def __init__(self, id_, ready_at, free_at, claimed):
        self.id, self.ready_at, self.free_at, self.claimed = id_, ready_at, free_at, claimed


def build_graph(trace: TaskTrace):
    """For each step: the steps that had finished before it started (preds) and the recorded
    gap between the latest of those and the step's start. Returns (preds, succs, gaps)."""
    steps = trace.steps
    n = len(steps)
    preds = [[j for j in range(n) if j != i and steps[j].t_end_ms <= steps[i].t_start_ms + EPS]
             for i in range(n)]
    succs = [[] for _ in range(n)]
    for i, ps in enumerate(preds):
        for j in ps:
            succs[j].append(i)
    gaps = [steps[i].t_start_ms - max((steps[j].t_end_ms for j in preds[i]), default=0.0)
            for i in range(n)]
    return preds, succs, gaps


class TaskState:
    def __init__(self, arrival: Arrival, graph):
        self.arrival = arrival
        self.preds, self.succs, self.gaps = graph
        self.pending = [len(p) for p in self.preds]
        n = len(arrival.trace.steps)
        self.em_start = [0.0] * n
        self.em_end = [0.0] * n
        self.remaining = n
        self.plan: tuple[str, ...] | None = None  # revealed at PLAN_READY only
        self.called: list[str] = []


class Emulator:
    def __init__(self, arrivals, layout: Layout, policy: Policy, config: EmuConfig):
        self.policy, self.cfg = policy, config
        self.layout = layout
        self.fn_of = self.build_routing(layout, {a.trace.app for a in arrivals})
        self.cold_ms = {fid: config.cold_start_ms * (config.merged_cold_start_multiplier
                                                       if len(spec.tools) > 1 else 1.0)
                        for fid, spec in layout.items()}
        self.keep_alive_ms = config.keep_alive_s * 1000.0
        self.instances: dict[str, list[Instance]] = defaultdict(list)
        self.next_instance_id = 0
        self.heap: list = []
        self.seq = 0
        self.calls: list[CallRecord] = []
        self.prewarm_count = self.cold_start_count = 0
        self.mcp_cost = 0.0
        self.oracle = bool(policy.uses_future)
        self.tick_ms = getattr(policy, "tick_ms", None)
        self.graphs: dict[int, tuple] = {}
        self.tasks: list[TaskState] = []
        self.unfinished = 0
        # Policies keep per-task state by task id, so two arrivals must never share one
        counts = Counter(a.task_id for a in arrivals)
        dup = sorted(i for i, n in counts.items() if n > 1)
        if dup:
            raise ValueError(f"duplicate task ids in the replay: {dup[:5]}")
        for a in arrivals:
            g = self.graphs.get(id(a.trace)) or self.graphs.setdefault(id(a.trace),
                                                                       build_graph(a.trace))
            self.tasks.append(TaskState(a, g))
        self.unfinished = len(self.tasks)

    @staticmethod
    def build_routing(layout: Layout, apps) -> dict[str | None, dict[str, str]]:
        """Per app, which function serves each tool. Key None holds the unscoped functions
        (the TICK view). A tool may be in several functions only if each is for a different app."""
        shared: dict[str, str] = {}
        scoped: dict[str, dict[str, str]] = {}
        for fid, spec in layout.items():
            table = shared if spec.app is None else scoped.setdefault(spec.app, {})
            for t in spec.tools:
                if t in table:
                    raise ValueError(f"tool {t} belongs to two functions")
                table[t] = fid
        routing = {None: shared}
        for app in apps | set(scoped):
            table = dict(scoped.get(app, {}))
            for t, fid in shared.items():
                if t in table:  # also in an unscoped function: ambiguous
                    raise ValueError(f"tool {t} belongs to two functions")
                table[t] = fid
            routing[app] = table
        return routing

    # --- event queue ---
    def push(self, t, kind, ti=-1, si=-1):
        heapq.heappush(self.heap, (t, self.seq, kind, ti, si))
        self.seq += 1

    def run(self) -> Result:
        for ti, st in enumerate(self.tasks):
            if not st.arrival.trace.steps:
                self.unfinished -= 1
            for si, p in enumerate(st.preds):
                if not p:
                    self.push(st.arrival.arrival_ms + st.gaps[si], "start", ti, si)
        if self.tick_ms and self.tasks:
            self.push(min(a.arrival.arrival_ms for a in self.tasks), "tick")
        while self.heap:
            t, _, kind, ti, si = heapq.heappop(self.heap)
            if kind == "start":
                self.start_step(ti, si, t)
            elif kind == "end":
                self.end_step(ti, si, t)
            elif self.unfinished > 0:  # tick: stop once every task is done
                self.notify(Event(t, "TICK", ""), None, t)
                self.push(t + self.tick_ms, "tick")
        return self.result()

    # --- steps ---
    def start_step(self, ti, si, t):
        st = self.tasks[ti]
        step = st.arrival.trace.steps[si]
        task_id = st.arrival.task_id
        st.em_start[si] = t
        dur = step.t_end_ms - step.t_start_ms
        if step.kind == "llm":
            self.push(t + dur, "end", ti, si)
            self.notify(Event(t, "LLM_START", task_id, step.role, step.iteration), st, t)
            return
        ret = self.serve_call(task_id, st.arrival.trace.app, step.tool, t, dur)
        st.called.append(step.tool)
        self.push(ret, "end", ti, si)
        self.notify(Event(t, "TOOL_CALL", task_id, step.role, step.iteration, step.tool), st, t)

    def end_step(self, ti, si, t):
        st = self.tasks[ti]
        trace = st.arrival.trace
        step = trace.steps[si]
        task_id = st.arrival.task_id
        st.em_end[si] = t
        if step.kind == "llm":
            self.notify(Event(t, "LLM_END", task_id, step.role, step.iteration), st, t)
            if step.role == "planner":
                plan = next((p for p in trace.plans if p.iteration == step.iteration), None)
                st.plan = tuple(plan.tools) if plan else ()
                self.notify(Event(t, "PLAN_READY", task_id, "planner", step.iteration), st, t)
        else:
            self.notify(Event(t, "TOOL_RETURN", task_id, step.role, step.iteration, step.tool),
                        st, t)
        st.remaining -= 1
        if st.remaining == 0:
            self.unfinished -= 1
        for nxt in st.succs[si]:
            st.pending[nxt] -= 1
            if st.pending[nxt] == 0:
                ready = max(st.em_end[p] for p in st.preds[nxt]) + st.gaps[nxt]
                self.push(max(ready, t), "start", ti, nxt)

    # --- instances ---
    def purge(self, fid, t):
        """Drop idle instances whose keep-alive has run out."""
        self.instances[fid] = [i for i in self.instances[fid]
                               if not (i.free_at <= t and i.free_at + self.keep_alive_ms <= t)]

    def idle(self, fid, t):
        return [i for i in self.instances[fid] if i.free_at <= t]

    def starting(self, fid, t):
        return [i for i in self.instances[fid] if i.ready_at > t and not i.claimed]

    def new_instance(self, fid, t, claimed):
        inst = Instance(self.next_instance_id, t + self.cold_ms[fid], t + self.cold_ms[fid], claimed)
        self.next_instance_id += 1
        self.instances[fid].append(inst)
        return inst

    def bill(self, fid, billed_ms):
        gb = self.layout[fid].memory_mb / 1024.0
        self.mcp_cost += (self.cfg.price_per_request_usd
                          + gb * (ceil_ms(billed_ms) / 1000.0) * self.cfg.price_per_gb_second_usd)

    def serve_call(self, task_id, app, tool, t, exec_ms) -> float:
        """Serve one tool call issued at t. Returns the return time."""
        fid = self.fn_of[app].get(tool)
        if fid is None:
            raise ValueError(f"tool {tool} is not in any function of the layout for app {app}")
        wait, billed, kind = 0.0, exec_ms, "warm"
        if not self.oracle:
            self.purge(fid, t)
            idle = self.idle(fid, t)
            if idle:
                inst = max(idle, key=lambda i: (i.free_at, -i.id))
            else:
                starting = self.starting(fid, t)
                if starting:
                    inst = min(starting, key=lambda i: (i.ready_at, i.id))
                    inst.claimed = True
                    wait, kind = inst.ready_at - t, "prewarm_wait"
                else:
                    inst = self.new_instance(fid, t, claimed=True)
                    wait, kind = self.cold_ms[fid], "cold"
                    billed += wait  # init time is billed (constants: lambda_init_billing)
                    self.cold_start_count += 1
            ret = t + wait + self.cfg.warm_overhead_ms + exec_ms
            inst.free_at = ret
        else:  # oracle: a warm instance is always available (upper bound)
            ret = t + self.cfg.warm_overhead_ms + exec_ms
        self.bill(fid, billed)
        self.calls.append(CallRecord(task_id, tool, fid, t, ret, ret - t, exec_ms, kind))
        return ret

    def prewarm(self, fid, t):
        if fid not in self.layout:
            raise ValueError(f"prewarm of unknown function {fid}")
        self.prewarm_count += 1
        self.purge(fid, t)
        idle = self.idle(fid, t)
        if idle:  # a ping: refresh the keep-alive of an idle instance
            max(idle, key=lambda i: (i.free_at, -i.id)).free_at = t
            self.bill(fid, self.cfg.ping_handler_ms)
        else:
            self.new_instance(fid, t, claimed=False)
            self.bill(fid, self.cold_ms[fid] + self.cfg.ping_handler_ms)

    # --- policy ---
    def view(self, st, t) -> EmuView:
        warm, starting = set(), set()
        for fid in self.layout:
            self.purge(fid, t)
            if self.idle(fid, t):
                warm.add(fid)
            if self.starting(fid, t):
                starting.add(fid)
        return EmuView(t, frozenset(warm), frozenset(starting),
                       st.plan if st else None, tuple(st.called) if st else (),
                       MappingProxyType(self.cold_ms),
                       MappingProxyType(self.fn_of[st.arrival.trace.app if st else None]))

    def notify(self, ev, st, t):
        for action in self.policy.on_event(ev, self.view(st, t)) or []:
            self.prewarm(action.function_id, t)

    # --- results ---
    def actor_cost(self) -> float:
        total = 0.0
        gb = self.cfg.actor_memory_mb / 1024.0
        for st in self.tasks:
            spans = defaultdict(list)
            for i, s in enumerate(st.arrival.trace.steps):
                if s.role == "actor":
                    spans[s.iteration].append((st.em_start[i], st.em_end[i]))
            for parts in spans.values():
                span = max(e for _, e in parts) - min(s for s, _ in parts)
                total += (self.cfg.price_per_request_usd
                          + gb * (ceil_ms(span) / 1000.0) * self.cfg.price_per_gb_second_usd)
        return total

    def result(self) -> Result:
        if self.oracle:  # an upper bound only: its cost is never reported
            mcp = actor = total = None
        else:
            mcp, actor = self.mcp_cost, self.actor_cost()
            total = mcp + actor
        return Result(self.policy.name, len(self.tasks), tuple(self.calls), self.prewarm_count,
                      self.cold_start_count, mcp, actor, total)


def emulate(arrivals: list[Arrival], layout: Layout, policy: Policy, config: EmuConfig) -> Result:
    return Emulator(arrivals, layout, policy, config).run()
