"""Emulator tests T1 to T8 (SPEC section 4) plus extra checks. Written before the emulator."""
import dataclasses
import time

import pytest
from numpy.random import PCG64, Generator

from emu_helpers import (
    CFG,
    Oracle,
    PrewarmAtPlan,
    StandInPolicy,
    Ticker,
    build,
    llm,
    single_fn,
    tool,
)
from pwarm.agent.trace import Plan, Step, TaskTrace
from pwarm.emu import Arrival, FunctionSpec, NullPolicy, Prewarm, emulate, p95_ms, result_to_json
from pwarm.emu.layouts import merged_function
from pwarm.emu.synthetic import make_traces, poisson_arrivals

PLAN_STEP = llm("planner", 10)


def run(items, policy=None, cfg=CFG, layout=None, arrival=0.0, plan_tools=("a.x",)):
    t = build("t", items, plan_tools)
    return emulate([Arrival("t", t, arrival)], layout or single_fn(), policy or NullPolicy(), cfg)


# T1 single function, cold start 100 ms, exec 50 ms: first call 150 ms; second call is warm.
def test_t1_first_call_cold_second_warm():
    r = run([PLAN_STEP, llm("actor", 10), tool("a.x", 50), llm("actor", 100), tool("a.x", 50),
             llm("actor", 10)])
    assert [c.latency_ms for c in r.calls] == [150.0, 50.0]
    assert [c.kind for c in r.calls] == ["cold", "warm"]


# T2 a call after keep-alive expiry is cold again.
def test_t2_expiry_makes_it_cold_again():
    cfg = dataclasses.replace(CFG, keep_alive_s=1.0)
    r = run([PLAN_STEP, tool("a.x", 50), ("gap", 5000), tool("a.x", 50)], cfg=cfg)
    assert [c.kind for c in r.calls] == ["cold", "cold"]
    assert r.cold_start_count == 2


def test_keep_alive_boundary_is_exclusive():
    cfg = dataclasses.replace(CFG, keep_alive_s=1.0)
    # first call returns at 160; instance idle from 160, usable while t < 1160
    inside = run([PLAN_STEP, tool("a.x", 50), ("gap", 999), tool("a.x", 50)], cfg=cfg)
    outside = run([PLAN_STEP, tool("a.x", 50), ("gap", 1000), tool("a.x", 50)], cfg=cfg)
    assert inside.calls[1].kind == "warm" and outside.calls[1].kind == "cold"


# T3 two simultaneous calls cause two cold starts.
def test_t3_simultaneous_calls_two_cold_starts():
    r = run([PLAN_STEP, [tool("a.x", 50), tool("a.x", 50)]])
    assert r.cold_start_count == 2
    assert [c.latency_ms for c in r.calls] == [150.0, 150.0]


# T4 two tools in one merged function, called in sequence: one cold start.
def test_t4_merged_function_one_cold_start():
    layout = single_fn(("a.x", "a.y"))
    r = run([PLAN_STEP, tool("a.x", 50), tool("a.y", 50)], layout=layout)
    assert r.cold_start_count == 1
    assert [c.kind for c in r.calls] == ["cold", "warm"]


def test_merged_cold_start_multiplier():
    cfg = dataclasses.replace(CFG, merged_cold_start_multiplier=2.0)
    merged = run([PLAN_STEP, tool("a.x", 50)], layout=single_fn(("a.x", "a.y")), cfg=cfg)
    single = run([PLAN_STEP, tool("a.x", 50)], layout=single_fn(("a.x",)), cfg=cfg)
    assert merged.calls[0].latency_ms == 250.0 and single.calls[0].latency_ms == 150.0


# T5 prewarm at t=0 (plan ready): a call at or after the cold start time has no cold start;
# an earlier call waits only the remaining time.
def test_t5_prewarm_hides_cold_start_or_waits_remaining():
    pol = PrewarmAtPlan("F")  # plan is ready at t=10, so the instance is ready at t=110
    late = run([PLAN_STEP, llm("actor", 100), tool("a.x", 50)], policy=pol)  # call at 110
    assert late.calls[0].latency_ms == 50.0 and late.calls[0].kind == "warm"
    early = run([PLAN_STEP, llm("actor", 20), tool("a.x", 50)], policy=pol)  # call at 30
    assert early.calls[0].latency_ms == 80.0 + 50.0  # remaining 80 ms, then exec
    assert early.calls[0].kind == "prewarm_wait"
    assert early.cold_start_count == 0 and early.prewarm_count == 1


# T6 billing equals a hand-computed value.
def test_t6_billing_hand_computed():
    r = run([PLAN_STEP, llm("actor", 10), tool("a.x", 50)])  # one cold call, exec 50, init 100
    fee, gbs = CFG.price_per_request_usd, CFG.price_per_gb_second_usd
    mcp = fee + 0.5 * (150 / 1000) * gbs  # 512 MB, init + exec billed = 150 ms
    # Actor span: LLM starts at 10, tool returns at 20 + 150 = 170 -> 160 ms at 512 MB
    actor = fee + 0.5 * (160 / 1000) * gbs
    assert r.mcp_cost_usd == pytest.approx(mcp, rel=1e-12)
    assert r.actor_cost_usd == pytest.approx(actor, rel=1e-12)
    assert r.total_cost_usd == pytest.approx(mcp + actor, rel=1e-12)


def test_billing_prewarm_and_ping():
    fee, gbs = CFG.price_per_request_usd, CFG.price_per_gb_second_usd
    # prewarm starts an instance: init 100 + ping handler 5 billed; the later call is warm: exec 50
    r = run([PLAN_STEP, llm("actor", 200), tool("a.x", 50)], policy=PrewarmAtPlan("F"))
    assert r.mcp_cost_usd == pytest.approx(2 * fee + 0.5 * ((105 + 50) / 1000) * gbs, rel=1e-12)


def test_prewarm_on_idle_instance_is_a_ping():
    fee, gbs = CFG.price_per_request_usd, CFG.price_per_gb_second_usd
    # ticks at 0, 100, 200, 300, 400: the first starts an instance (ready at 100); the other four
    # find it idle and only refresh it. Billed: 5 requests, init 100 + five 5 ms handlers.
    r = run([PLAN_STEP, llm("actor", 450)], policy=Ticker("F", 100.0))
    assert r.prewarm_count == 5 and r.cold_start_count == 0
    assert r.mcp_cost_usd == pytest.approx(5 * fee + 0.5 * ((100 + 5 * 5) / 1000) * gbs, rel=1e-12)


# T7 same seed gives byte-identical results.
def test_t7_same_seed_byte_identical():
    def once(seed):
        rng = Generator(PCG64(seed))
        traces = make_traces(20, rng, ("a.x", "b.y"))
        arr = poisson_arrivals(traces, 60, 500.0, rng)
        layout = {"A": FunctionSpec("A", frozenset({"a.x"}), 128),
                  "B": FunctionSpec("B", frozenset({"b.y"}), 256)}
        return result_to_json(emulate(arr, layout, Ticker("A", 2000.0), CFG)).encode()
    assert once(7) == once(7)
    assert once(7) != once(8)


# T8 with cold start = 0 every policy gives the same latencies.
def test_t8_zero_cold_start_all_policies_equal():
    cfg = dataclasses.replace(CFG, cold_start_ms=0.0)
    rng = Generator(PCG64(3))
    traces = make_traces(10, rng, ("a.x", "b.y"))
    arr = poisson_arrivals(traces, 30, 400.0, rng)
    layout = {"A": FunctionSpec("A", frozenset({"a.x"}), 128),
              "B": FunctionSpec("B", frozenset({"b.y"}), 256)}
    lats = [[c.latency_ms for c in emulate(arr, layout, p, cfg).calls]
            for p in (NullPolicy(), PrewarmAtPlan("A"), Ticker("B", 1000.0), Oracle())]
    assert all(x == lats[0] for x in lats)


# --- extra checks ---

def test_timeline_dilation_delays_later_steps():
    seen = []

    class Spy(StandInPolicy):
        def on_event(self, ev, view):
            if ev.kind == "LLM_START" and ev.role == "evaluator":
                seen.append(ev.t_ms)
            return []

    # recorded: evaluator starts at 10+50 = 60 ms after planner; cold start adds 100 ms
    run([PLAN_STEP, tool("a.x", 50), llm("evaluator", 5)], policy=Spy())
    assert seen == [160.0]


def test_parallel_calls_next_step_waits_for_slowest():
    seen = []

    class Spy(StandInPolicy):
        def on_event(self, ev, view):
            if ev.kind == "LLM_START" and ev.role == "evaluator":
                seen.append(ev.t_ms)
            return []

    run([PLAN_STEP, [tool("a.x", 50), tool("a.x", 20)], llm("evaluator", 5)], policy=Spy())
    assert seen == [160.0]  # both cold: 100 + 50 and 100 + 20; waits for the slower


def test_oracle_every_call_warm_and_cost_not_reported():
    r = run([PLAN_STEP, tool("a.x", 50)], policy=Oracle())
    assert r.calls[0].latency_ms == 50.0
    assert r.mcp_cost_usd is None and r.actor_cost_usd is None and r.total_cost_usd is None


def test_tick_events_until_last_task_finishes():
    pol = Ticker("F", 100.0)
    run([PLAN_STEP, llm("actor", 450)], policy=pol)  # task lasts 460 ms
    assert pol.ticks[0] == 0.0 and pol.ticks == sorted(pol.ticks)
    assert max(pol.ticks) <= 460.0 and len(pol.ticks) == 5


def test_tool_outside_layout_is_an_error():
    with pytest.raises(ValueError):
        run([PLAN_STEP, tool("zzz.unknown", 50)])


def test_overlapping_layout_is_an_error():
    layout = {"F": FunctionSpec("F", frozenset({"a.x"}), 128),
              "G": FunctionSpec("G", frozenset({"a.x"}), 128)}
    with pytest.raises(ValueError):
        run([PLAN_STEP, tool("a.x", 50)], layout=layout)


def test_p95_linear_interpolation():
    r = run([PLAN_STEP, tool("a.x", 50)])
    assert p95_ms(r) == 150.0  # one call: the percentile of a single value is that value


def test_policy_cannot_see_the_future():
    """The view holds no trace data: not a TaskTrace, not a Step, not a Plan, only names."""
    leaks = []

    def scan(obj, depth=0, seen=None):
        seen = seen if seen is not None else set()
        if id(obj) in seen or depth > 6:
            return
        seen.add(id(obj))
        if isinstance(obj, (TaskTrace, Step, Plan)):
            leaks.append(type(obj).__name__)
        children = []
        if hasattr(obj, "__dict__"):
            children += list(vars(obj).values())
        if isinstance(obj, dict):
            children += list(obj.keys()) + list(obj.values())
        elif isinstance(obj, (list, tuple, set, frozenset)):
            children += list(obj)
        for c in children:
            scan(c, depth + 1, seen)

    log = []

    class Adversary(StandInPolicy):
        def on_event(self, ev, view):
            scan(view)
            log.append((ev.kind, ev.t_ms, view.plan, view.called))
            return []

    # the plan lists a tool that is called only later; before PLAN_READY the plan must be hidden
    run([PLAN_STEP, llm("actor", 10), tool("a.x", 50), llm("evaluator", 5)], policy=Adversary())
    assert leaks == []
    assert log[0][0] == "LLM_START" and log[0][2] is None and log[0][3] == ()  # nothing known yet
    assert next(e for e in log if e[0] == "PLAN_READY")[2] == ("a.x",)
    first_call = next(e for e in log if e[0] == "TOOL_CALL")
    assert first_call[3] == ("a.x",)  # the call just issued is visible
    last = log[-1]
    assert last[3] == ("a.x",)  # and nothing beyond what has happened


def test_1000_tasks_replay_under_10_seconds():
    rng = Generator(PCG64(1))
    traces = make_traces(50, rng, ("a.x", "b.y", "c.z"))
    arr = poisson_arrivals(traces, 1000, 300.0, rng)
    layout = {f: FunctionSpec(f, frozenset({t}), 128) for f, t in (("A", "a.x"), ("B", "b.y"),
                                                                    ("C", "c.z"))}
    t0 = time.perf_counter()
    r = emulate(arr, layout, PrewarmAtPlan("A"), CFG)
    elapsed = time.perf_counter() - t0
    assert len(r.calls) > 1000
    assert elapsed < 10.0, f"replay took {elapsed:.1f} s"


def test_recorded_gap_is_kept_after_a_delayed_call():
    seen = []

    class Spy(StandInPolicy):
        def on_event(self, ev, view):
            if ev.kind == "LLM_START" and ev.role == "evaluator":
                seen.append(ev.t_ms)
            return []

    # call returns at 10 + 150 = 160 (cold); the recorded 30 ms gap then follows
    run([PLAN_STEP, tool("a.x", 50), ("gap", 30), llm("evaluator", 5)], policy=Spy())
    assert seen == [190.0]


def test_gap_after_parallel_calls_is_added_to_the_slowest_call():
    """Parallel calls finish in a different order than they are listed; a recorded gap follows.
    (A version that waited for the last-listed call instead of the slowest lost the gap.)"""
    seen = []

    class Spy(StandInPolicy):
        def on_event(self, ev, view):
            if ev.kind == "LLM_START" and ev.role == "evaluator":
                seen.append(ev.t_ms)
            return []

    # tools return at 10 + 150 = 160 (listed first, slowest) and 10 + 120 = 130; then 30 ms gap
    run([PLAN_STEP, [tool("a.x", 50), tool("a.x", 20)], ("gap", 30), llm("evaluator", 5)],
        policy=Spy())
    assert seen == [190.0]


def test_merged_function_with_different_member_memory_bills_the_largest():
    mem = {"calc": 128, "rag": 512}
    merged = {"M": merged_function("M", ["calc.add", "rag.find"], mem)}
    assert merged["M"].memory_mb == 512
    cfg = dataclasses.replace(CFG, merged_cold_start_multiplier=1.5)  # cold start 150 ms
    fee, gbs = cfg.price_per_request_usd, cfg.price_per_gb_second_usd
    items = [PLAN_STEP, tool("calc.add", 50), tool("rag.find", 30)]
    r = run(items, layout=merged, cfg=cfg)
    assert [c.kind for c in r.calls] == ["cold", "warm"]
    # call 1 bills init 150 + exec 50 = 200 ms and call 2 bills 30 ms, both at 512 MB (0.5 GB)
    assert r.mcp_cost_usd == pytest.approx(2 * fee + 0.5 * (0.200 + 0.030) * gbs, rel=1e-12)
    # separate functions bill each tool at its own size, with the normal 100 ms cold start
    separate = {"calc": FunctionSpec("calc", frozenset({"calc.add"}), 128),
                "rag": FunctionSpec("rag", frozenset({"rag.find"}), 512)}
    s = run(items, layout=separate, cfg=cfg)
    assert s.mcp_cost_usd == pytest.approx(
        2 * fee + 0.125 * 0.150 * gbs + 0.5 * 0.130 * gbs, rel=1e-12)
    assert merged["M"].memory_mb > separate["calc"].memory_mb  # the merge raised calc's memory


# --- app-scoped functions (all_merged with a tool shared by two apps) ---

def app_trace(task_id, app, tool_name):
    return dataclasses.replace(build(task_id, [PLAN_STEP, tool(tool_name, 50)], (tool_name,)), app=app)


def two_app_layout():
    """calc.sum is in both apps, so each app has its own merged function holding it."""
    return {"M_logs": FunctionSpec("M_logs", frozenset({"calc.sum", "logs.parse"}), 400, app="logs"),
            "M_report": FunctionSpec("M_report", frozenset({"calc.sum", "chart.bar"}), 200,
                                     app="report")}


def test_shared_tool_is_routed_by_the_task_app():
    arrivals = [Arrival("l", app_trace("l", "logs", "calc.sum"), 0.0),
                Arrival("r", app_trace("r", "report", "calc.sum"), 1000.0)]
    r = emulate(arrivals, two_app_layout(), NullPolicy(), CFG)
    by_task = {c.task_id: c for c in r.calls}
    assert by_task["l"].function_id == "M_logs"
    assert by_task["r"].function_id == "M_report"


def test_apps_do_not_share_instances():
    # The report call comes inside keep-alive of the logs call, but it is another function: cold.
    arrivals = [Arrival("l", app_trace("l", "logs", "calc.sum"), 0.0),
                Arrival("r", app_trace("r", "report", "calc.sum"), 1000.0)]
    r = emulate(arrivals, two_app_layout(), NullPolicy(), CFG)
    assert [c.kind for c in r.calls] == ["cold", "cold"]
    assert r.cold_start_count == 2


def test_same_app_still_shares_the_instance():
    arrivals = [Arrival("l1", app_trace("l1", "logs", "calc.sum"), 0.0),
                Arrival("l2", app_trace("l2", "logs", "calc.sum"), 1000.0)]
    r = emulate(arrivals, two_app_layout(), NullPolicy(), CFG)
    assert [c.kind for c in r.calls] == ["cold", "warm"]


def test_task_of_an_app_without_the_tool_is_an_error():
    arrivals = [Arrival("r", app_trace("r", "report", "logs.parse"), 0.0)]  # not in M_report
    with pytest.raises(ValueError):
        emulate(arrivals, two_app_layout(), NullPolicy(), CFG)


def test_scoped_and_unscoped_overlap_is_an_error():
    layout = {"S": FunctionSpec("S", frozenset({"calc.sum"}), 128),
              "M": FunctionSpec("M", frozenset({"calc.sum"}), 128, app="logs")}
    with pytest.raises(ValueError):
        emulate([Arrival("l", app_trace("l", "logs", "calc.sum"), 0.0)], layout, NullPolicy(), CFG)


def test_two_scoped_functions_of_one_app_may_not_share_a_tool():
    layout = {"M1": FunctionSpec("M1", frozenset({"calc.sum"}), 128, app="logs"),
              "M2": FunctionSpec("M2", frozenset({"calc.sum"}), 128, app="logs")}
    with pytest.raises(ValueError):
        emulate([Arrival("l", app_trace("l", "logs", "calc.sum"), 0.0)], layout, NullPolicy(), CFG)


def test_policy_view_maps_tools_for_the_task_app_only():
    class Spy(StandInPolicy):
        def __init__(self):
            self.seen = {}

        def on_event(self, ev, view):
            if ev.kind == "PLAN_READY":
                self.seen[ev.task_id] = dict(view.function_of)
            return []

    spy = Spy()
    arrivals = [Arrival("l", app_trace("l", "logs", "calc.sum"), 0.0),
                Arrival("r", app_trace("r", "report", "calc.sum"), 1000.0)]
    emulate(arrivals, two_app_layout(), spy, CFG)
    assert spy.seen["l"] == {"calc.sum": "M_logs", "logs.parse": "M_logs"}
    assert spy.seen["r"] == {"calc.sum": "M_report", "chart.bar": "M_report"}


def test_scoped_function_can_be_prewarmed_by_id():
    class P(StandInPolicy):
        def on_event(self, ev, view):
            return [Prewarm("M_report")] if ev.kind == "PLAN_READY" else []

    t = dataclasses.replace(build("r", [PLAN_STEP, ("gap", 200), tool("calc.sum", 50)],
                                  ("calc.sum",)), app="report")
    r = emulate([Arrival("r", t, 0.0)], two_app_layout(), P(), CFG)
    assert r.calls[0].kind == "warm" and r.calls[0].function_id == "M_report"


def test_merged_function_can_be_tied_to_an_app():
    mem = {"calc": 128, "chart": 200}
    f = merged_function("M_report", ["calc.sum", "chart.bar"], mem, app="report")
    assert (f.app, f.memory_mb) == ("report", 200)
    assert merged_function("M", ["calc.sum"], mem).app is None
