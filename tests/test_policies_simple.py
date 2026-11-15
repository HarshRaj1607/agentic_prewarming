"""NK-02: all_separate, all_merged, plan_all, oracle. Expected prewarms are worked out by hand.

Setup for the view-level tests: functions a (tools a.x, a.z) and b (tool b.y), c (tool c.w).
Setup for the engine tests: cold start 100 ms, warm overhead 0, keep-alive 10 s (emu_helpers.CFG).
"""
import dataclasses
from pathlib import Path

import pytest
import yaml

from emu_helpers import CFG, build, llm, tool
from pwarm.emu import Arrival, EmuView, Event, NullPolicy, Prewarm, emulate
from pwarm.policies.simple import AllMerged, AllSeparate, Oracle, PlanAll

ROOT = Path(__file__).resolve().parents[1]
APPS = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
MEM = APPS["server_memory_mb"]
APP_TOOLS = {a: s["tools"] for a, s in APPS["apps"].items()}
ALL_TOOLS = sorted({t for ts in APP_TOOLS.values() for t in ts})
FUNCTION_OF = {"a.x": "a", "a.z": "a", "b.y": "b", "c.w": "c"}


def view(plan, called=(), warm=(), starting=()):
    return EmuView(0.0, frozenset(warm), frozenset(starting), None if plan is None else tuple(plan),
                   tuple(called), {f: 300.0 for f in "abc"}, FUNCTION_OF)


def ev(kind, role=None, tool_name=None):
    return Event(0.0, kind, "t1", role, 0, tool_name)


def at_plan(policy, plan, **kw):
    return policy.on_event(ev("PLAN_READY", "planner"), view(plan, **kw))


def ids(actions):
    return [a.function_id for a in actions]


# ---------- all_separate ----------

def test_all_separate_layout_is_one_function_per_server():
    layout = AllSeparate(MEM).layout(ALL_TOOLS, [])
    assert sorted(layout) == ["calc", "chart", "logs", "papers", "rag"]
    assert layout["logs"].tools == frozenset(
        {"logs.parse_log", "logs.count_by_level", "logs.find_errors"})
    assert layout["rag"].memory_mb == 512 and layout["calc"].memory_mb == 128
    assert all(spec.app is None for spec in layout.values())


@pytest.mark.parametrize("kind", ["PLAN_READY", "LLM_START", "LLM_END", "TOOL_CALL",
                                  "TOOL_RETURN", "TICK"])
def test_all_separate_never_prewarms(kind):
    assert AllSeparate(MEM).on_event(ev(kind, "actor", "a.x"), view(["a.x"])) == []


def test_all_separate_gives_the_same_result_as_the_null_policy():
    t = build("t", [llm("planner", 10), llm("actor", 10), tool("a.x", 50), llm("actor", 10)])
    policy = AllSeparate({"a": 128})
    layout = policy.layout(["a.x"], [])
    same = emulate([Arrival("t", t, 0.0)], layout, policy, CFG)
    null = emulate([Arrival("t", t, 0.0)], layout, NullPolicy(), CFG)
    assert (same.calls, same.prewarm_count, same.total_cost_usd) == \
           (null.calls, null.prewarm_count, null.total_cost_usd)
    assert same.prewarm_count == 0 and same.calls[0].kind == "cold"


def test_flags_of_the_simple_policies():
    for p in (AllSeparate(MEM), AllMerged(MEM, APP_TOOLS), PlanAll(MEM)):
        assert p.uses_future is False and p.tick_ms is None
    assert Oracle(MEM).uses_future is True


# ---------- all_merged (D1) ----------

def merged_layout():
    return AllMerged(MEM, APP_TOOLS).layout(ALL_TOOLS, [])


def test_all_merged_has_one_function_per_app_tied_to_the_app():
    layout = merged_layout()
    assert list(layout) == ["merged_logs", "merged_report", "merged_research"]  # fixed order
    for app, app_tools in APP_TOOLS.items():
        spec = layout[f"merged_{app}"]
        assert spec.app == app and spec.tools == frozenset(app_tools)


def test_all_merged_memory_is_the_largest_member():
    layout = merged_layout()
    assert layout["merged_logs"].memory_mb == 400      # logs 400, chart 200, calc 128
    assert layout["merged_report"].memory_mb == 200    # calc 128, chart 200
    assert layout["merged_research"].memory_mb == 512  # papers 400, rag 512


def test_shared_tool_is_in_both_the_logs_and_the_report_function():
    layout = merged_layout()
    shared = "calc.statistics_summary"
    holders = sorted(fid for fid, s in layout.items() if shared in s.tools)
    assert holders == ["merged_logs", "merged_report"]
    # and a tool of one app only is in just one function
    assert [f for f, s in layout.items() if "papers.search_papers" in s.tools] == ["merged_research"]


def in_app(task_id, app, items):
    return dataclasses.replace(build(task_id, items, ("calc.statistics_summary",)), app=app)


def test_each_apps_task_is_served_by_its_own_function():
    """Both tasks call the shared tool. Each is served by its own app's function, so they do not
    share an instance: two cold starts, not one. (cold 100 ms, exec 20 ms, so latency 120.)"""
    items = [llm("planner", 10), llm("actor", 10), tool("calc.statistics_summary", 20),
             llm("actor", 10)]
    arrivals = [Arrival("logs-t", in_app("logs-t", "logs", items), 0.0),
                Arrival("report-t", in_app("report-t", "report", items), 1000.0)]
    r = emulate(arrivals, merged_layout(), AllMerged(MEM, APP_TOOLS), CFG)
    assert {c.task_id: c.function_id for c in r.calls} == \
           {"logs-t": "merged_logs", "report-t": "merged_report"}
    assert [c.kind for c in r.calls] == ["cold", "cold"]
    assert [c.latency_ms for c in r.calls] == [120.0, 120.0]


def test_a_chain_inside_one_app_pays_one_cold_start():
    """logs.parse_log then chart.make_bar_chart are in the same merged function: the second call
    finds the instance warm (separate servers would have paid two cold starts)."""
    items = [llm("planner", 10), llm("actor", 10), tool("logs.parse_log", 20), llm("actor", 10),
             tool("chart.make_bar_chart", 20), llm("actor", 10)]
    t = dataclasses.replace(build("t", items, ("logs.parse_log",)), app="logs")
    r = emulate([Arrival("t", t, 0.0)], merged_layout(), AllMerged(MEM, APP_TOOLS), CFG)
    assert [c.kind for c in r.calls] == ["cold", "warm"]
    assert [c.latency_ms for c in r.calls] == [120.0, 20.0]


def test_all_merged_never_prewarms():
    p = AllMerged(MEM, APP_TOOLS)
    assert p.on_event(ev("PLAN_READY", "planner"), view(["a.x"])) == []


def test_app_tool_outside_the_vocabulary_is_an_error():
    with pytest.raises(ValueError, match="calc.evaluate_expression"):
        AllMerged(MEM, APP_TOOLS).layout(["calc.statistics_summary"], [])


# ---------- plan_all (D6) ----------

def test_plan_all_prewarms_each_planned_function_once_in_plan_order():
    # a.x and a.z share function a, so it is prewarmed once; b.y gives b
    assert ids(at_plan(PlanAll(MEM), ["b.y", "a.x", "a.z"])) == ["b", "a"]


def test_plan_all_skips_warm_and_starting_functions():
    assert ids(at_plan(PlanAll(MEM), ["a.x", "b.y", "c.w"], warm=["a"], starting=["c"])) == ["b"]


def test_plan_all_ignores_planned_tools_that_are_not_in_the_layout():
    assert ids(at_plan(PlanAll(MEM), ["nope.tool", "b.y"])) == ["b"]


def test_plan_all_with_an_empty_or_missing_plan_does_nothing():
    assert at_plan(PlanAll(MEM), []) == []
    assert at_plan(PlanAll(MEM), None) == []


@pytest.mark.parametrize("kind", ["LLM_START", "LLM_END", "TOOL_CALL", "TOOL_RETURN", "TICK"])
def test_plan_all_acts_only_at_plan_ready(kind):
    assert PlanAll(MEM).on_event(ev(kind, "actor", "a.x"), view(["a.x", "b.y"])) == []


def test_plan_all_prewarm_is_returned_as_prewarm_actions():
    assert at_plan(PlanAll(MEM), ["a.x"]) == [Prewarm("a")]


def test_plan_all_in_the_engine_turns_a_cold_call_into_a_warm_one():
    """Plan ready at 10 ms; the prewarm starts then and is done at 110 ms. The Actor's LLM call
    ends at 10 + 500 = 510 ms, so the call finds a warm instance: latency = exec 20 ms, one prewarm."""
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 10)]
    t = build("t", items, ("a.x",))
    policy = PlanAll({"a": 128})
    layout = policy.layout(["a.x"], [])
    r = emulate([Arrival("t", t, 0.0)], layout, policy, CFG)
    assert r.prewarm_count == 1 and r.cold_start_count == 0
    assert [(c.kind, c.latency_ms) for c in r.calls] == [("warm", 20.0)]


# ---------- oracle ----------

def test_oracle_layout_is_all_separate_and_it_takes_no_actions():
    layout = Oracle(MEM).layout(ALL_TOOLS, [])
    assert layout == AllSeparate(MEM).layout(ALL_TOOLS, [])
    assert Oracle(MEM).on_event(ev("PLAN_READY", "planner"), view(["a.x"])) == []


def test_oracle_serves_every_call_warm_and_reports_no_cost():
    items = [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)]
    t = build("t", items, ("a.x",))
    policy = Oracle({"a": 128})
    r = emulate([Arrival("t", t, 0.0)], policy.layout(["a.x"], []), policy, CFG)
    assert [(c.kind, c.latency_ms) for c in r.calls] == [("warm", 20.0)]
    assert r.mcp_cost_usd is None and r.total_cost_usd is None  # cost is never reported
