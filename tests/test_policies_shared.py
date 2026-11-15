"""NK-06: tests every policy must pass (the registry, no look-ahead, determinism).

All eight policies are built the way the E1 runner will build them (`build_policy`), on the real
tool vocabulary, the real training split and `config/policies.yaml`.
"""
import dataclasses
import json
from pathlib import Path

import pytest
import yaml

from emu_helpers import CFG
from pwarm.agent.trace import Plan, Step, TaskTrace, load_traces
from pwarm.emu import Arrival, emulate, result_to_json
from pwarm.emu.workloads import load_workloads, make_arrivals
from pwarm.policies.plan_score import PlanScore, PlanScoreParams
from pwarm.policies.registry import POLICY_NAMES, build_policy
from pwarm.split import load_split, split_traces

ROOT = Path(__file__).resolve().parents[1]
APPS = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
MEM = APPS["server_memory_mb"]
APP_TOOLS = {a: s["tools"] for a, s in APPS["apps"].items()}
TOOLS = sorted({t for ts in APP_TOOLS.values() for t in ts})
TRAIN, TEST = split_traces(load_traces(ROOT / "data" / "traces" / "main"),
                           load_split(ROOT / "data" / "splits.json"))
SEEDED = [p for p in POLICY_NAMES if p != "oracle"]
KEEP_ALIVE_S = 1.0
# cold start 1000 ms, so that plan_score's cost test (p x cold start > 100) lets it prewarm
CONFIG = dataclasses.replace(CFG, cold_start_ms=1000.0, keep_alive_s=KEEP_ALIVE_S)


def make(name):
    return build_policy(name, MEM, APP_TOOLS, KEEP_ALIVE_S)


# ---------- registry ----------

def test_there_are_eight_policies_and_only_the_oracle_uses_the_future():
    assert sorted(POLICY_NAMES) == sorted(
        ["all_separate", "all_merged", "fusion_rule", "keep_warm", "history_only", "plan_all",
         "plan_score", "oracle"])
    for name in POLICY_NAMES:
        p = make(name)
        assert p.name == name
        assert p.uses_future is (name == "oracle")


def test_unknown_policy_name_is_an_error():
    with pytest.raises(ValueError, match="nope"):
        make("nope")


def test_parameters_come_from_config_policies_yaml():
    cfg = yaml.safe_load((ROOT / "config" / "policies.yaml").read_text(encoding="utf-8"))
    assert make("plan_score").params == PlanScoreParams(**cfg["plan_score"])
    assert make("keep_warm").tick_ms == pytest.approx(cfg["keep_warm"]["tau_fraction"] * 1000.0)
    assert make("fusion_rule").min_share == cfg["fusion_rule"]["min_share"]


def test_parameters_can_be_overridden_for_ablations():
    custom = {"plan_score": {"k": None, "a0": 1.0, "drift_decay": 1.0, "a_min": 0.2, "c_ms": 0}}
    p = build_policy("plan_score", MEM, APP_TOOLS, KEEP_ALIVE_S, params=custom)
    assert isinstance(p, PlanScore) and p.params.k is None and p.params.c_ms == 0


def test_history_only_smoothing_other_than_add_one_is_refused():
    """markov.py is fixed at add-one; a different yaml value must not be silently ignored."""
    with pytest.raises(ValueError, match="smoothing"):
        build_policy("history_only", MEM, APP_TOOLS, KEEP_ALIVE_S, params={"history_only": {"smoothing": 2}})


@pytest.mark.parametrize("name", POLICY_NAMES)
def test_every_policy_produces_a_layout_that_covers_every_tool(name):
    layout = make(name).layout(TOOLS, TRAIN)
    covered = {t for spec in layout.values() for t in spec.tools}
    assert covered == set(TOOLS)


# ---------- no look-ahead ----------

class Spy:
    """Wraps a policy and records every (event, actions) pair it produced."""

    def __init__(self, inner):
        self.inner = inner
        self.name, self.uses_future, self.tick_ms = inner.name, inner.uses_future, inner.tick_ms
        self.log = []

    def layout(self, tools, train):
        return self.inner.layout(tools, train)

    def on_event(self, ev, view):
        actions = self.inner.on_event(ev, view)
        self.log.append((ev, tuple(actions)))
        return actions


def two_step_trace(task_id, later_tool, later_plan):
    """Identical up to 600 ms. Common start: planner 0 to 100 (plan: parse_log, count_by_level),
    Actor LLM 100 to 300, call logs.parse_log 300 to 500. Then it differs: a second planner round
    (replan) 500 to 600 with a different plan, and a different later tool call."""
    steps = (
        Step(0, "planner", "llm", 0.0, 100.0, None, True),
        Step(0, "actor", "llm", 100.0, 300.0, None, True),
        Step(0, "actor", "tool", 300.0, 500.0, "logs.parse_log", True),
        Step(1, "planner", "llm", 500.0, 600.0, None, True),
        Step(1, "actor", "llm", 600.0, 800.0, None, True),
        Step(1, "actor", "tool", 800.0, 900.0, later_tool, True),
        Step(1, "evaluator", "llm", 900.0, 1000.0, None, True),
    )
    plans = (Plan(0, 100.0, ("logs.parse_log", "logs.count_by_level")), Plan(1, 600.0, later_plan))
    return TaskTrace(task_id, "logs", "q", "m", 0, plans, steps, True, 0, 0, 0.0)


DIVERGE_MS = 600.0  # the first event whose content differs: the second plan becoming ready
TRACE_A = two_step_trace("a", "logs.find_errors", ("logs.find_errors",))
TRACE_B = two_step_trace("a", "chart.make_bar_chart", ("chart.make_bar_chart", "calc.unit_convert"))


def spy_run(name, trace):
    spy = Spy(make(name))
    layout = spy.layout(TOOLS, TRAIN)
    emulate([Arrival("t", trace, 0.0)], layout, spy, CONFIG)
    return spy.log


@pytest.mark.parametrize("name", SEEDED)
def test_nothing_from_the_future_reaches_a_policy(name):
    """Two traces that are identical before 600 ms and differ after it (later tool, later plan).
    Every event before 600 ms, and everything the policy did at those events, must be identical."""
    before_a = [x for x in spy_run(name, TRACE_A) if x[0].t_ms < DIVERGE_MS]
    before_b = [x for x in spy_run(name, TRACE_B) if x[0].t_ms < DIVERGE_MS]
    assert before_a == before_b
    assert before_a, "the policy saw no events before the divergence: the test would be empty"


@pytest.mark.parametrize("name", ["plan_all", "plan_score", "history_only", "keep_warm"])
def test_the_no_lookahead_check_is_not_vacuous(name):
    """These policies do prewarm before the divergence, so equality above compares real actions."""
    acted = [x for x in spy_run(name, TRACE_A) if x[0].t_ms < DIVERGE_MS and x[1]]
    assert acted


def test_a_policy_that_peeks_at_the_future_would_be_caught():
    """A deliberately cheating policy sees the final tool of the trace; the same check fails for it."""
    class Cheat(Spy):
        def __init__(self, inner, final_tool):
            super().__init__(inner)
            self.final_tool = final_tool

        def on_event(self, ev, view):
            actions = super().on_event(ev, view)
            if ev.kind == "PLAN_READY" and ev.t_ms < DIVERGE_MS:
                self.log[-1] = (ev, (self.final_tool,))
            return actions

    def run(trace, final):
        spy = Cheat(make("plan_all"), final)
        emulate([Arrival("t", trace, 0.0)], spy.layout(TOOLS, TRAIN), spy, CONFIG)
        return [x for x in spy.log if x[0].t_ms < DIVERGE_MS]

    assert run(TRACE_A, "logs.find_errors") != run(TRACE_B, "chart.make_bar_chart")


# ---------- determinism ----------

def arrivals_for(seed, n=15):
    spec = load_workloads()["workloads"]["steady"]
    haiku = [t for t in TEST if "haiku" in t.model_id]
    return make_arrivals(haiku, spec, n, seed)


def run_json(name, seed, policy=None):
    policy = policy or make(name)
    layout = policy.layout(TOOLS, TRAIN)
    return result_to_json(emulate(arrivals_for(seed), layout, policy, CONFIG))


@pytest.mark.parametrize("name", POLICY_NAMES)
def test_same_seed_and_input_give_byte_identical_results(name):
    first, second = run_json(name, 3), run_json(name, 3)
    assert first.encode("utf-8") == second.encode("utf-8")
    json.loads(first)  # it is real JSON, not an empty string


@pytest.mark.parametrize("name", POLICY_NAMES)
def test_a_policy_object_can_be_reused_for_another_run(name):
    """Per-task state must not leak between runs (task ids repeat: task0, task1, ...)."""
    policy = make(name)
    fresh = run_json(name, 5)
    run_json(name, 9, policy)                      # an unrelated run first
    assert run_json(name, 5, policy) == fresh


def test_a_different_seed_gives_a_different_result():
    assert run_json("plan_all", 3) != run_json("plan_all", 4)
