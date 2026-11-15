"""NK-05: history_only (decisions D4 and D6). The prediction table is worked out by hand.

Setup: tools a.x, b.y, c.z (functions a, b, c). Training: two traces a.x -> b.y. Add-one smoothing
over 3 tools (see tests/test_markov.py):
  P(. | start) = a.x 3/5, b.y 1/5, c.z 1/5   -> top a.x
  P(. | a.x)   = b.y 3/5, a.x 1/5, c.z 1/5   -> top b.y
  b.y and c.z were never a "last" tool: uniform 1/3, tie goes to the smaller name -> top a.x
"""
import dataclasses
from pathlib import Path

import pytest
import yaml

from emu_helpers import CFG, build, llm, tool
from pwarm.agent.trace import Step, TaskTrace, load_traces
from pwarm.emu import Arrival, EmuView, Event, Prewarm, emulate
from pwarm.policies.history_only import HistoryOnly
from pwarm.policies.markov import START
from pwarm.split import load_split, split_traces

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ["a.x", "b.y", "c.z"]
MEM = {"a": 128, "b": 128, "c": 128}
FUNCTION_OF = {"a.x": "a", "b.y": "b", "c.z": "c"}


def seq(*names):
    steps = tuple(Step(0, "actor", "tool", 10.0 * i, 10.0 * i + 5, n, True)
                  for i, n in enumerate(names))
    return TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)


TRAIN = [seq("a.x", "b.y"), seq("a.x", "b.y")]


def fitted():
    policy = HistoryOnly(MEM)
    policy.layout(TOOLS, TRAIN)
    return policy


def view(called=(), warm=(), starting=(), plan=None):
    return EmuView(0.0, frozenset(warm), frozenset(starting), plan, tuple(called),
                   {f: 300.0 for f in "abc"}, FUNCTION_OF)


def ev(kind, role=None):
    return Event(0.0, kind, "t1", role, 0)


def ids(actions):
    return [a.function_id for a in actions]


def test_prediction_table_matches_the_hand_computation():
    p = fitted()
    assert p.model.top(START) == "a.x"
    assert p.model.top("a.x") == "b.y"
    assert p.model.top("b.y") == "a.x" and p.model.top("c.z") == "a.x"  # unseen: uniform, tie


def test_at_plan_ready_it_prewarms_the_function_of_the_first_predicted_tool():
    assert ids(fitted().on_event(ev("PLAN_READY", "planner"), view())) == ["a"]


def test_at_actor_llm_start_it_predicts_from_the_last_called_tool():
    p = fitted()
    assert ids(p.on_event(ev("LLM_START", "actor"), view(called=["a.x"]))) == ["b"]
    assert ids(p.on_event(ev("LLM_START", "actor"), view(called=["a.x", "b.y"]))) == ["a"]
    assert ids(p.on_event(ev("LLM_START", "actor"), view(called=[]))) == ["a"]  # start token


def test_the_plan_is_ignored():
    p = fitted()
    one = p.on_event(ev("PLAN_READY", "planner"), view(plan=("c.z",)))
    two = p.on_event(ev("PLAN_READY", "planner"), view(plan=("b.y", "c.z")))
    assert one == two == [Prewarm("a")]


@pytest.mark.parametrize("kind, role", [("LLM_START", "planner"), ("LLM_START", "evaluator"),
                                        ("LLM_END", "actor"), ("TOOL_CALL", "actor"),
                                        ("TOOL_RETURN", "actor"), ("TICK", None)])
def test_it_acts_only_at_plan_ready_and_actor_llm_start(kind, role):
    assert fitted().on_event(ev(kind, role), view()) == []


def test_a_warm_or_starting_function_is_skipped_d6():
    p = fitted()
    assert p.on_event(ev("PLAN_READY", "planner"), view(warm=["a"])) == []
    assert p.on_event(ev("PLAN_READY", "planner"), view(starting=["a"])) == []
    assert ids(p.on_event(ev("PLAN_READY", "planner"), view(warm=["b"]))) == ["a"]


def test_a_predicted_tool_that_is_not_in_the_layout_is_ignored():
    p = fitted()
    bare = EmuView(0.0, frozenset(), frozenset(), None, (), {"b": 300.0}, {"b.y": "b"})
    assert p.on_event(ev("PLAN_READY", "planner"), bare) == []  # top is a.x, not in this view


def test_layout_is_all_separate():
    lay = HistoryOnly(MEM).layout(TOOLS, TRAIN)
    assert sorted(lay) == ["a", "b", "c"] and all(spec.app is None for spec in lay.values())


def test_using_it_before_layout_is_an_error_not_a_silent_no_op():
    with pytest.raises(RuntimeError, match="layout"):
        HistoryOnly(MEM).on_event(ev("PLAN_READY", "planner"), view())


def test_refitting_replaces_the_model():
    p = fitted()
    p.layout(TOOLS, [seq("c.z", "c.z")])
    assert p.model.top(START) == "c.z"


def test_only_the_training_traces_it_is_given_are_used():
    """Real corpus: the fit with extra, scrambled test traces added to the corpus is the same, because
    the caller passes only the training side (split_traces)."""
    cfg = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
    tools = sorted({t for a in cfg["apps"].values() for t in a["tools"]})
    traces = load_traces(ROOT / "data" / "traces" / "main")
    split = load_split(ROOT / "data" / "splits.json")
    train, test = split_traces(traces, split)
    base = HistoryOnly(cfg["server_memory_mb"])
    base.layout(tools, train)
    scrambled = [dataclasses.replace(t, steps=tuple(
        dataclasses.replace(s, tool="calc.unit_convert" if s.kind == "tool" else s.tool)
        for s in t.steps)) for t in test]
    train2, _ = split_traces([t for t in traces if t not in test] + scrambled, split)
    other = HistoryOnly(cfg["server_memory_mb"])
    other.layout(tools, train2)
    assert other.model.pairs == base.model.pairs


def test_in_the_engine_both_predicted_calls_are_warm():
    """Plan ready at 10 ms: a is prewarmed (ready at 110 ms). The Actor's LLM call that starts at
    the same moment finds a starting, so nothing more. a.x is called at 510 ms (warm, 20 ms). The
    next Actor LLM starts at 530 ms with a.x called, predicts b.y, prewarms b (ready 630 ms), and
    b.y is called at 1030 ms: warm. Two prewarms in all."""
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 500),
             tool("b.y", 20), llm("actor", 10)]
    t = build("t", items, ("c.z",))  # the plan is wrong on purpose: history_only ignores it
    policy = HistoryOnly(MEM)
    layout = policy.layout(TOOLS, TRAIN)
    r = emulate([Arrival("t", t, 0.0)], layout, policy, CFG)
    assert [(c.tool, c.kind, c.latency_ms) for c in r.calls] == \
           [("a.x", "warm", 20.0), ("b.y", "warm", 20.0)]
    assert r.prewarm_count == 2
