"""plan_width (v2 proposal, variant A): at PLAN_READY, prewarm one instance per planned call to each
function. Expected prewarms are worked out by hand.

View-level setup: functions a (tools a.x, a.y, a.z), b (tool b.y), c (tool c.w).
Engine-level setup: cold start 100 ms, warm overhead 0, keep-alive 10 s (emu_helpers.CFG).
"""
import dataclasses
import json
from pathlib import Path

import pytest

from emu_helpers import CFG, build, llm, tool
from pwarm.emu import Arrival, EmuView, Event, Prewarm, emulate
from pwarm.policies.plan_width import PlanWidth
from pwarm.policies.registry import POLICY_NAMES, V2_POLICY_NAMES, build_policy
from pwarm.policies.simple import PlanAll

MEM = {"a": 128, "b": 128, "c": 128}
FUNCTION_OF = {"a.x": "a", "a.y": "a", "a.z": "a", "b.y": "b", "c.w": "c"}
ROOT = Path(__file__).resolve().parents[1]


def view(plan, warm=(), starting=()):
    return EmuView(0.0, frozenset(warm), frozenset(starting), None if plan is None else tuple(plan),
                   (), {f: 300.0 for f in "abc"}, FUNCTION_OF)


def at_plan(policy, plan, **kw):
    return policy.on_event(Event(0.0, "PLAN_READY", "t1", "planner", 0), view(plan, **kw))


def ids(actions):
    return [a.function_id for a in actions]


# ---------- the rule: N planned entries on a function prewarm N instances ----------

def test_two_planned_tools_on_one_function_prewarm_two_instances():
    assert ids(at_plan(PlanWidth(MEM), ["a.x", "a.y", "b.y"])) == ["a", "a", "b"]


def test_three_planned_entries_on_one_function_prewarm_three_instances():
    assert ids(at_plan(PlanWidth(MEM), ["a.x", "a.y", "a.z"])) == ["a", "a", "a"]


def test_the_same_tool_planned_twice_counts_twice():
    """Variant A counts planned entries, not distinct tools."""
    assert ids(at_plan(PlanWidth(MEM), ["a.x", "a.x"])) == ["a", "a"]


def test_functions_come_in_order_of_first_appearance_in_the_plan():
    assert ids(at_plan(PlanWidth(MEM), ["b.y", "a.x", "c.w", "a.z"])) == ["b", "a", "a", "c"]


def test_every_action_is_a_prewarm_of_a_function_id():
    assert at_plan(PlanWidth(MEM), ["a.x", "a.y"]) == [Prewarm("a"), Prewarm("a")]


def test_a_plan_with_one_entry_per_function_is_exactly_plan_all():
    plan = ["b.y", "a.x", "c.w"]
    assert at_plan(PlanWidth(MEM), plan) == at_plan(PlanAll(MEM), plan)


# ---------- skips, as plan_all (decision D6) ----------

def test_a_warm_or_starting_function_is_skipped_with_no_top_up():
    """Known limit: a function with one idle instance is not topped up, since a second Prewarm of
    a function with an idle instance would only be a ping."""
    assert ids(at_plan(PlanWidth(MEM), ["a.x", "a.y", "b.y"], warm=["a"])) == ["b"]
    assert ids(at_plan(PlanWidth(MEM), ["a.x", "a.y", "b.y"], starting=["a"])) == ["b"]


def test_planned_tools_outside_the_layout_are_ignored():
    assert ids(at_plan(PlanWidth(MEM), ["nope.tool", "b.y", "nope.tool"])) == ["b"]


def test_an_empty_or_missing_plan_does_nothing():
    assert at_plan(PlanWidth(MEM), []) == []
    assert at_plan(PlanWidth(MEM), None) == []


@pytest.mark.parametrize("kind", ["LLM_START", "LLM_END", "TOOL_CALL", "TOOL_RETURN", "TICK"])
def test_it_acts_only_at_plan_ready(kind):
    ev = Event(0.0, kind, "t1", "actor", 0, "a.x")
    assert PlanWidth(MEM).on_event(ev, view(["a.x", "a.y"])) == []


def test_flags_layout_and_name():
    p = PlanWidth(MEM)
    assert (p.name, p.uses_future, p.tick_ms) == ("plan_width", False, None)
    assert sorted(p.layout(["a.x", "b.y"], [])) == ["a", "b"]


# ---------- in the engine ----------

def parallel_trace(n_calls, plan_tools):
    """Planner 10 ms, Actor LLM 500 ms, then n_calls parallel calls to function F (20 ms each)."""
    calls = [("actor", "tool", 20, f"a.t{i}") for i in range(n_calls)]
    return build("t", [llm("planner", 10), llm("actor", 500), calls, llm("actor", 10)], plan_tools)


def run_engine(policy, n_calls, plan_tools):
    from emu_helpers import single_fn
    tools = tuple(f"a.t{i}" for i in range(max(n_calls, len(plan_tools))))
    layout = single_fn(tools=tools, mem=128, fid="a")
    return emulate([Arrival("t", parallel_trace(n_calls, plan_tools), 0.0)], layout, policy, CFG)


class AllInFunctionA:
    """PlanWidth / PlanAll with a one-function layout (the helper layout), same on_event."""

    def __init__(self, inner):
        self.inner = inner
        self.name, self.uses_future, self.tick_ms = inner.name, False, None

    def layout(self, tools, train):
        raise NotImplementedError

    def on_event(self, ev, view):
        return self.inner.on_event(ev, view)


def test_n_planned_entries_start_n_instances_so_n_parallel_calls_are_all_warm():
    """3 planned and 3 parallel calls: 3 prewarms, 3 warm calls, no cold start (plan_all gets 1 warm
    and 2 cold ones). This is the mutation target: if the count were 1, or N - 1, this fails."""
    plan = ["a.t0", "a.t1", "a.t2"]
    r = run_engine(AllInFunctionA(PlanWidth(MEM)), 3, plan)
    assert r.prewarm_count == 3 and r.cold_start_count == 0
    assert [c.kind for c in r.calls] == ["warm", "warm", "warm"]
    base = run_engine(AllInFunctionA(PlanAll(MEM)), 3, plan)
    assert base.prewarm_count == 1 and sorted(c.kind for c in base.calls) == ["cold", "cold", "warm"]


def test_a_plan_of_two_for_three_parallel_calls_leaves_one_cold():
    r = run_engine(AllInFunctionA(PlanWidth(MEM)), 3, ["a.t0", "a.t1"])
    assert r.prewarm_count == 2 and sorted(c.kind for c in r.calls) == ["cold", "warm", "warm"]


def test_sequential_calls_waste_the_extra_instances_but_stay_warm():
    """A plan of 3 for calls that run one after another: 3 instances start, the calls are warm, and
    the cost of the 2 unused ones is billed (the stated waste)."""
    from emu_helpers import single_fn
    items = [llm("planner", 10), llm("actor", 500), tool("a.t0", 20), llm("actor", 10),
             tool("a.t1", 20), llm("actor", 10), tool("a.t2", 20), llm("actor", 10)]
    t = build("t", items, ["a.t0", "a.t1", "a.t2"])
    layout = single_fn(tools=("a.t0", "a.t1", "a.t2"), mem=128, fid="a")
    wide = emulate([Arrival("t", t, 0.0)], layout, AllInFunctionA(PlanWidth(MEM)), CFG)
    one = emulate([Arrival("t", t, 0.0)], layout, AllInFunctionA(PlanAll(MEM)), CFG)
    assert wide.prewarm_count == 3 and one.prewarm_count == 1
    assert wide.mcp_cost_usd > one.mcp_cost_usd
    assert all(c.kind == "warm" for c in wide.calls)


# ---------- registry, shared checks ----------

def test_registry_builds_it_and_the_v1_policy_list_is_unchanged():
    assert len(POLICY_NAMES) == 8 and "plan_width" not in POLICY_NAMES
    assert V2_POLICY_NAMES[:9] == (*POLICY_NAMES, "plan_width") and len(V2_POLICY_NAMES) == 11
    apps = {"logs": ["logs.parse_log"]}
    p = build_policy("plan_width", {"logs": 400}, apps, 300.0)
    assert isinstance(p, PlanWidth) and p.name == "plan_width"


def test_no_lookahead_and_determinism_hold_for_plan_width():
    """The two shared checks of NK-06, reused: events before the divergence are identical for
    two traces that differ afterwards, and a rerun is byte-identical."""
    import test_policies_shared as S
    before_a = [x for x in S.spy_run("plan_width", S.TRACE_A) if x[0].t_ms < S.DIVERGE_MS]
    before_b = [x for x in S.spy_run("plan_width", S.TRACE_B) if x[0].t_ms < S.DIVERGE_MS]
    assert before_a == before_b and any(x[1] for x in before_a)
    assert S.run_json("plan_width", 3) == S.run_json("plan_width", 3)
    policy = S.make("plan_width")
    fresh = S.run_json("plan_width", 5)
    S.run_json("plan_width", 9, policy)
    assert S.run_json("plan_width", 5, policy) == fresh


# ---------- v1 must be unchanged ----------

E1_RESULTS = ROOT / "runs" / "e1" / "results.jsonl"


@pytest.mark.skipif(not E1_RESULTS.exists(), reason="runs/e1 is not on this machine")
def test_v1_run_hashes_still_reproduce_after_plan_width_was_added():
    """Re-run three E1 chunks (one per workload, seed 0, whole grid of the chunk) and compare every
    run hash with the stored E1 results. Reads the real test traces, as E1 did."""
    from pwarm.agent.trace import load_traces
    from pwarm.experiments import e1_run as E1
    from pwarm.split import load_split
    stored = {}
    for line in E1_RESULTS.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        stored[(r["side"], r["workload"], r["policy"], r["cold_ms"], r["keep_s"], r["variant"],
                r["seed"])] = r["hash"]
    d = E1.design_from(load_traces(ROOT / "data" / "traces" / "main"),
                       load_split(ROOT / "data" / "splits.json"), seeds=range(1),
                       colds=(300.0, 1000.0), keeps=(300.0,))
    n = 0
    for w in d.workloads:
        records, _ = E1.run_chunk(("main", w, 0), d)
        for r in records:
            k = (r["side"], r["workload"], r["policy"], r["cold_ms"], r["keep_s"], r["variant"],
                 r["seed"])
            assert stored[k] == r["hash"], k
            n += 1
    assert n > 60
    assert dataclasses.is_dataclass(d)
