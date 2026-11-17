"""specbox_style (v2, descriptive only): the Markov model of history_only (Laplace add-one), but
prewarm only the top-1 candidate and only when its probability is at least 0.6; same events as
history_only (PLAN_READY and every Actor LLM_START).

Setup: tools a.x, b.y, c.z (functions a, b, c). Add-one over 3 tools, so with n training chains the
probability of a successor seen k times out of n is (k + 1) / (n + 3):
  2 chains a.x -> b.y : P(a.x | start) = 3/5 = 0.6 (exactly the threshold), P(b.y | a.x) = 3/5
                        b.y and c.z were never a last tool: uniform 1/3
  1 chain  a.x -> b.y : P(a.x | start) = 2/4 = 0.5 (below)
  3 chains a.x -> b.y : P(a.x | start) = 4/6 = 0.667
"""
import pytest

from emu_helpers import CFG, build, llm, tool
from pwarm.agent.trace import Step, TaskTrace
from pwarm.emu import Arrival, EmuView, Event, Prewarm, emulate
from pwarm.policies.history_only import HistoryOnly
from pwarm.policies.markov import START
from pwarm.policies.registry import POLICY_NAMES, V2_POLICY_NAMES, build_policy
from pwarm.policies.specbox_style import SPECBOX_THRESHOLD, SpecBoxStyle

TOOLS = ["a.x", "b.y", "c.z"]
MEM = {"a": 128, "b": 128, "c": 128}
FUNCTION_OF = {"a.x": "a", "b.y": "b", "c.z": "c"}


def seq(*names):
    steps = tuple(Step(0, "actor", "tool", 10.0 * i, 10.0 * i + 5, n, True)
                  for i, n in enumerate(names))
    return TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)


def fitted(n_chains=2, **kw):
    policy = SpecBoxStyle(MEM, **kw)
    policy.layout(TOOLS, [seq("a.x", "b.y")] * n_chains)
    return policy


def view(called=(), warm=(), starting=(), plan=None):
    return EmuView(0.0, frozenset(warm), frozenset(starting), plan, tuple(called),
                   {f: 300.0 for f in "abc"}, FUNCTION_OF)


def ev(kind, role=None):
    return Event(0.0, kind, "t1", role, 0)


def ids(actions):
    return [a.function_id for a in actions]


# ---------- the threshold ----------

def test_the_constants_are_the_ones_in_the_prereg():
    assert SPECBOX_THRESHOLD == 0.6
    assert SpecBoxStyle(MEM).threshold == 0.6


def test_a_probability_of_exactly_0_6_prewarms():
    p = fitted(2)
    assert p.model.prob(START, "a.x") == 0.6            # 3 / 5, the add-one value
    assert ids(p.on_event(ev("PLAN_READY", "planner"), view())) == ["a"]


def test_a_probability_below_0_6_does_nothing():
    p = fitted(1)
    assert p.model.prob(START, "a.x") == 0.5            # 2 / 4
    assert p.on_event(ev("PLAN_READY", "planner"), view()) == []
    assert p.on_event(ev("LLM_START", "actor"), view(called=["a.x"])) == []  # P(b.y | a.x) = 0.5


def test_a_probability_above_0_6_prewarms():
    p = fitted(3)
    assert p.model.prob(START, "a.x") == pytest.approx(4 / 6)
    assert ids(p.on_event(ev("PLAN_READY", "planner"), view())) == ["a"]


def test_the_threshold_is_a_parameter_for_the_check_only():
    assert fitted(1, threshold=0.5).on_event(ev("PLAN_READY", "planner"), view()) == [Prewarm("a")]
    assert fitted(2, threshold=0.61).on_event(ev("PLAN_READY", "planner"), view()) == []


# ---------- what it predicts, and when ----------

def test_it_predicts_from_the_last_called_tool():
    p = fitted(2)
    assert ids(p.on_event(ev("LLM_START", "actor"), view(called=["a.x"]))) == ["b"]
    assert ids(p.on_event(ev("LLM_START", "actor"), view())) == ["a"]           # start token


def test_when_the_last_tool_was_never_seen_the_row_is_uniform_and_nothing_is_prewarmed():
    """After b.y the model has no successor: 1/3 each. history_only would still prewarm a.x (tie to the
    smaller name); specbox_style does not."""
    p = fitted(2)
    assert p.on_event(ev("LLM_START", "actor"), view(called=["a.x", "b.y"])) == []
    h = HistoryOnly(MEM)
    h.layout(TOOLS, [seq("a.x", "b.y")] * 2)
    assert ids(h.on_event(ev("LLM_START", "actor"), view(called=["a.x", "b.y"]))) == ["a"]


def test_only_the_top_candidate_is_prewarmed_at_most_one_function():
    for n in (2, 3, 10):
        p = fitted(n)
        assert len(p.on_event(ev("PLAN_READY", "planner"), view())) <= 1


def test_the_plan_is_ignored():
    p = fitted(2)
    assert p.on_event(ev("PLAN_READY", "planner"), view(plan=("c.z",))) == [Prewarm("a")]


@pytest.mark.parametrize("kind, role", [("LLM_START", "planner"), ("LLM_START", "evaluator"),
                                        ("LLM_END", "actor"), ("TOOL_CALL", "actor"),
                                        ("TOOL_RETURN", "actor"), ("TICK", None)])
def test_it_acts_only_at_plan_ready_and_actor_llm_start(kind, role):
    assert fitted(2).on_event(ev(kind, role), view()) == []


def test_a_warm_or_starting_function_is_skipped():
    p = fitted(2)
    assert p.on_event(ev("PLAN_READY", "planner"), view(warm=["a"])) == []
    assert p.on_event(ev("PLAN_READY", "planner"), view(starting=["a"])) == []
    assert ids(p.on_event(ev("PLAN_READY", "planner"), view(warm=["b"]))) == ["a"]


def test_a_predicted_tool_outside_the_layout_is_ignored():
    p = fitted(2)
    bare = EmuView(0.0, frozenset(), frozenset(), None, (), {"b": 300.0}, {"b.y": "b"})
    assert p.on_event(ev("PLAN_READY", "planner"), bare) == []


# ---------- model and fit ----------

def test_it_uses_the_same_model_as_history_only():
    s = fitted(3)
    h = HistoryOnly(MEM)
    h.layout(TOOLS, [seq("a.x", "b.y")] * 3)
    assert s.model.pairs == h.model.pairs and s.model.tools == h.model.tools


def test_layout_is_all_separate_and_flags():
    p = SpecBoxStyle(MEM)
    assert sorted(p.layout(TOOLS, [])) == ["a", "b", "c"]
    assert (p.name, p.uses_future, p.tick_ms) == ("specbox_style", False, None)


def test_using_it_before_layout_is_an_error_not_a_silent_no_op():
    with pytest.raises(RuntimeError, match="layout"):
        SpecBoxStyle(MEM).on_event(ev("PLAN_READY", "planner"), view())


def test_refitting_replaces_the_model():
    p = fitted(2)
    p.layout(TOOLS, [seq("c.z", "c.z")] * 3)
    assert ids(p.on_event(ev("PLAN_READY", "planner"), view())) == ["c"]


# ---------- in the engine ----------

def test_in_the_engine_a_confident_prediction_makes_the_call_warm():
    """3 chains a.x -> b.y: P(a.x | start) = 0.667. Plan ready at 10 ms starts a (ready at 110 ms);
    the Actor LLM call ends at 510 ms, so a.x is warm (20 ms). Then P(b.y | a.x) = 0.667: b is
    prewarmed at 530 ms and b.y at 1030 ms is warm. Two prewarms."""
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 500),
             tool("b.y", 20), llm("actor", 10)]
    policy = SpecBoxStyle(MEM)
    layout = policy.layout(TOOLS, [seq("a.x", "b.y")] * 3)
    r = emulate([Arrival("t", build("t", items, ("c.z",)), 0.0)], layout, policy, CFG)
    assert [(c.tool, c.kind, c.latency_ms) for c in r.calls] == \
           [("a.x", "warm", 20.0), ("b.y", "warm", 20.0)]
    assert r.prewarm_count == 2


def test_in_the_engine_a_weak_prediction_does_nothing():
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 10)]
    policy = SpecBoxStyle(MEM)
    layout = policy.layout(TOOLS, [seq("a.x", "b.y")])   # 1 chain: 0.5 < 0.6
    r = emulate([Arrival("t", build("t", items, ("a.x",)), 0.0)], layout, policy, CFG)
    assert r.prewarm_count == 0 and [c.kind for c in r.calls] == ["cold"]


# ---------- registry and shared checks ----------

def test_registry_builds_it_and_v1_stays_eight():
    assert len(POLICY_NAMES) == 8
    assert V2_POLICY_NAMES == (*POLICY_NAMES, "plan_width", "specbox_style")
    p = build_policy("specbox_style", {"logs": 400}, {"logs": ["logs.parse_log"]}, 300.0)
    assert isinstance(p, SpecBoxStyle) and p.name == "specbox_style"


def test_no_lookahead_and_determinism_hold_for_specbox_style():
    import test_policies_shared as S
    a = [x for x in S.spy_run("specbox_style", S.TRACE_A) if x[0].t_ms < S.DIVERGE_MS]
    b = [x for x in S.spy_run("specbox_style", S.TRACE_B) if x[0].t_ms < S.DIVERGE_MS]
    assert a == b and a
    assert S.run_json("specbox_style", 3) == S.run_json("specbox_style", 3)
    policy = S.make("specbox_style")
    fresh = S.run_json("specbox_style", 5)
    S.run_json("specbox_style", 9, policy)
    assert S.run_json("specbox_style", 5, policy) == fresh
