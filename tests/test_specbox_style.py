"""specbox_style_tool and specbox_style_server (v2, descriptive only), a closer SpecBox stand-in.

Rules (docs/prior_work_notes.md, section 4):
- act only at TOOL_CALL, while the current tool runs, to prefetch for the next step;
  no prediction for the first step (nothing at PLAN_READY or LLM_START);
- first-order Markov model, Laplace add-one (alpha = 1), fitted offline on the training traces;
- candidates exclude the current state; keep the top-1 only if its probability is at least 0.6;
- _tool: states are tools, the predicted tool's function is prewarmed;
- _server: states are MCP servers, every function of the predicted server is prewarmed.

Add-one over V states, a successor seen k times in a row seen n times: (k + 1) / (n + V).
Setup: tools a.x, a.z (server a), b.y (server b), c.w (server c); one function per server.
"""
import dataclasses

import pytest

from emu_helpers import CFG, build, llm, tool
from pwarm.agent.trace import Step, TaskTrace
from pwarm.emu import Arrival, EmuView, Event, emulate
from pwarm.policies.registry import POLICY_NAMES, V2_POLICY_NAMES, build_policy
from pwarm.policies.specbox_style import (
    SPECBOX_BUDGET,
    SPECBOX_THRESHOLD,
    SpecBoxStyleServer,
    SpecBoxStyleTool,
)

TOOLS = ["a.x", "a.z", "b.y", "c.w"]
MEM = {"a": 128, "b": 128, "c": 128}
FUNCTION_OF = {"a.x": "a", "a.z": "a", "b.y": "b", "c.w": "c"}
BOTH = [SpecBoxStyleTool, SpecBoxStyleServer]


def seq(*names):
    steps = tuple(Step(0, "actor", "tool", 10.0 * i, 10.0 * i + 5, n, True)
                  for i, n in enumerate(names))
    return TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)


def fitted(cls, chains, **kw):
    policy = cls(MEM, **kw)
    policy.layout(TOOLS, chains)
    return policy


def view(called=(), warm=(), starting=(), plan=None, function_of=None):
    fo = function_of or FUNCTION_OF
    return EmuView(0.0, frozenset(warm), frozenset(starting), plan, tuple(called),
                   {f: 300.0 for f in set(fo.values())}, fo)


def call(tool_name, **kw):
    """The TOOL_CALL event of tool_name; the engine puts the tool in view.called already."""
    return Event(0.0, "TOOL_CALL", "t1", "actor", 0, tool_name), view(called=[tool_name], **kw)


def ids(actions):
    return [a.function_id for a in actions]


def act(policy, tool_name, **kw):
    ev, v = call(tool_name, **kw)
    return policy.on_event(ev, v)


# ---------- constants ----------

def test_the_constants_are_the_paper_values_used_in_the_prereg():
    assert SPECBOX_THRESHOLD == 0.6 and SPECBOX_BUDGET == 1
    for cls in BOTH:
        assert cls(MEM).threshold == 0.6


# ---------- timing: TOOL_CALL only, nothing for the first step ----------

@pytest.mark.parametrize("cls", BOTH)
@pytest.mark.parametrize("kind, role", [("PLAN_READY", "planner"), ("LLM_START", "actor"),
                                        ("LLM_START", "planner"), ("LLM_END", "actor"),
                                        ("TOOL_RETURN", "actor"), ("TICK", None)])
def test_it_never_acts_at_any_event_but_tool_call(cls, kind, role):
    p = fitted(cls, [seq("a.x", "b.y")] * 5)
    assert p.on_event(Event(0.0, kind, "t1", role, 0, "a.x"), view(called=["a.x"])) == []


@pytest.mark.parametrize("cls", BOTH)
def test_there_is_no_prediction_for_the_first_step_even_with_a_strong_start_row(cls):
    """Every training chain starts with a.x, so a start-token model would predict it at PLAN_READY and
    at the first LLM_START with probability above 0.6. Nothing happens there."""
    p = fitted(cls, [seq("a.x", "b.y")] * 10)
    assert p.on_event(Event(0.0, "PLAN_READY", "t1", "planner", 0), view(plan=("a.x",))) == []
    assert p.on_event(Event(0.0, "LLM_START", "t1", "actor", 0), view()) == []


@pytest.mark.parametrize("cls", BOTH)
def test_a_tool_call_without_a_tool_does_nothing(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 5)
    assert p.on_event(Event(0.0, "TOOL_CALL", "t1", "actor", 0, None), view()) == []


# ---------- the threshold (>= 0.6) ----------

def test_tool_variant_boundary_at_exactly_0_6():
    """Vocabulary of 3 tools. Two chains a.x -> b.y: P(b.y | a.x) = (2 + 1) / (2 + 3) = 0.6 exactly,
    which prewarms; one chain: (1 + 1) / (1 + 3) = 0.5, which does not."""
    three = ["a.x", "b.y", "c.w"]
    p = SpecBoxStyleTool(MEM)
    p.layout(three, [seq("a.x", "b.y"), seq("a.x", "b.y")])        # (2 + 1) / (2 + 3) = 0.6
    assert p.model.prob("a.x", "b.y") == 0.6
    fo = {"a.x": "a", "b.y": "b", "c.w": "c"}
    ev, v = call("a.x", function_of=fo)
    assert ids(p.on_event(ev, v)) == ["b"]                          # exactly 0.6 prewarms
    q = SpecBoxStyleTool(MEM)
    q.layout(three, [seq("a.x", "b.y")])                            # (1 + 1) / (1 + 3) = 0.5
    ev, v = call("a.x", function_of=fo)
    assert q.on_event(ev, v) == []


def test_server_variant_boundary_at_exactly_0_6():
    p = SpecBoxStyleServer(MEM)
    p.layout(TOOLS, [seq("a.x", "b.y"), seq("a.x", "b.y")])         # servers a, b, c: 3 / 5 = 0.6
    assert p.model.prob("a", "b") == 0.6
    assert ids(act(p, "a.x")) == ["b"]
    q = SpecBoxStyleServer(MEM)
    q.layout(TOOLS, [seq("a.x", "b.y")])                            # 2 / 4 = 0.5
    assert act(q, "a.x") == []


@pytest.mark.parametrize("cls", BOTH)
def test_a_weak_prediction_does_nothing(cls):
    p = fitted(cls, [seq("a.x", "b.y"), seq("a.x", "c.w"), seq("a.x", "c.w")])
    assert act(p, "a.x") == []                                      # best successor 4/7 < 0.6 (tools)


# ---------- the current state is excluded ----------

def test_tool_variant_never_prefetches_the_tool_just_called():
    """a.x is followed by a.x in every chain (P = 0.7), the others are 1/10 each: the current state is
    excluded, so no candidate reaches 0.6 and nothing is prewarmed."""
    p = fitted(SpecBoxStyleTool, [seq("a.x", "a.x")] * 6)
    assert p.model.prob("a.x", "a.x") == pytest.approx(0.7)
    assert act(p, "a.x") == []


def test_server_variant_never_prefetches_the_server_just_called():
    p = fitted(SpecBoxStyleServer, [seq("a.x", "a.z")] * 6)         # a -> a every time
    assert p.model.prob("a", "a") > 0.6
    assert act(p, "a.x") == []


def test_exclusion_is_of_the_state_not_of_its_function_tool_variant():
    """a.x -> a.z (same function a). The state excluded is the tool a.x, so a.z is a candidate and
    function a gets a second instance while a.x runs (a is busy, so not in warm_functions)."""
    p = fitted(SpecBoxStyleTool, [seq("a.x", "a.z")] * 8)           # (8 + 1) / (8 + 4) = 0.75
    assert ids(act(p, "a.x")) == ["a"]


# ---------- the two granularities differ ----------

def test_states_as_servers_pool_the_tools_of_a_server():
    """a.x -> b.y and a.z -> b.y: per tool each row is 2 / 5 = 0.4 (no action); per server a -> b is
    (2 + 1) / (2 + 3) = 0.6 (acts)."""
    chains = [seq("a.x", "b.y"), seq("a.z", "b.y")]
    tool_p, server_p = fitted(SpecBoxStyleTool, chains), fitted(SpecBoxStyleServer, chains)
    assert act(tool_p, "a.x") == [] and act(tool_p, "a.z") == []
    assert ids(act(server_p, "a.x")) == ["b"] and ids(act(server_p, "a.z")) == ["b"]


def test_server_vocabulary_is_the_set_of_servers():
    p = fitted(SpecBoxStyleServer, [seq("a.x", "b.y")])
    assert p.model.tools == ["a", "b", "c"]


def test_the_server_variant_prewarms_every_function_of_the_predicted_server():
    fo = {"a.x": "fa", "b.y": "fb1", "b.v": "fb2", "c.w": "fc"}
    p = SpecBoxStyleServer(MEM)
    p.layout(["a.x", "b.y", "b.v", "c.w"], [seq("a.x", "b.y")] * 4)   # a -> b: (4 + 1) / (4 + 3)
    ev, v = call("a.x", function_of=fo)
    assert ids(p.on_event(ev, v)) == ["fb1", "fb2"]                  # sorted, once each
    ev, v = call("a.x", function_of=fo, warm=["fb1"])
    assert ids(p.on_event(ev, v)) == ["fb2"]                         # a warm function is skipped
    ev, v = call("a.x", function_of=fo, starting=["fb2"], warm=["fb1"])
    assert p.on_event(ev, v) == []


# ---------- budget and order (the threshold is lowered only to give two candidates) ----------

@pytest.mark.parametrize("cls", BOTH)
def test_with_two_likely_candidates_only_the_most_probable_is_taken(cls):
    chains = [seq("a.x", "b.y")] * 4 + [seq("a.x", "c.w")] * 3
    p = fitted(cls, chains, threshold=0.3)
    # tools: b.y (4 + 1) / (7 + 4) = 0.455, c.w (3 + 1) / 11 = 0.364; servers: (4 + 1) / (7 + 3) = 0.5
    # and (3 + 1) / 10 = 0.4. Both pass 0.3; B = 1 keeps the first.
    assert ids(act(p, "a.x")) == ["b"]


@pytest.mark.parametrize("cls", BOTH)
def test_equal_probabilities_go_to_the_smaller_name(cls):
    chains = [seq("a.x", "b.y"), seq("a.x", "c.w")]
    p = fitted(cls, chains, threshold=0.1)
    assert ids(act(p, "a.x")) == ["b"]


@pytest.mark.parametrize("cls", BOTH)
def test_the_threshold_argument_is_used(cls):
    chains = [seq("a.x", "b.y")] * 6
    assert act(fitted(cls, chains, threshold=0.9), "a.x") == []
    assert ids(act(fitted(cls, chains, threshold=0.3), "a.x")) == ["b"]


# ---------- skips, budget, order ----------

@pytest.mark.parametrize("cls", BOTH)
def test_a_warm_or_starting_function_is_skipped(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 6)
    assert act(p, "a.x", warm=["b"]) == [] and act(p, "a.x", starting=["b"]) == []
    assert ids(act(p, "a.x", warm=["c"])) == ["b"]


@pytest.mark.parametrize("cls", BOTH)
def test_at_most_one_candidate_per_tool_call_b_is_1(cls):
    for n in (3, 6, 20):
        p = fitted(cls, [seq("a.x", "b.y")] * n)
        assert len(act(p, "a.x")) <= 1


@pytest.mark.parametrize("cls", BOTH)
def test_a_predicted_tool_outside_the_layout_is_ignored(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 6)
    ev, v = call("a.x", function_of={"a.x": "a"})
    assert p.on_event(ev, v) == []


@pytest.mark.parametrize("cls", BOTH)
def test_an_unseen_current_state_has_a_uniform_row_and_no_action(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 6)
    assert act(p, "c.w") == []


@pytest.mark.parametrize("cls", BOTH)
def test_the_plan_is_ignored(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 6)
    ev, v = call("a.x")
    v = dataclasses.replace(v, plan=("c.w",))
    assert ids(p.on_event(ev, v)) == ["b"]


# ---------- model and fit ----------

def test_the_tool_variant_uses_the_markov_model_of_history_only():
    from pwarm.policies.history_only import HistoryOnly
    chains = [seq("a.x", "b.y")] * 3
    h = HistoryOnly(MEM)
    h.layout(TOOLS, chains)
    assert fitted(SpecBoxStyleTool, chains).model.pairs == h.model.pairs


@pytest.mark.parametrize("cls", BOTH)
def test_layout_flags_and_names(cls):
    p = cls(MEM)
    assert sorted(p.layout(TOOLS, [])) == ["a", "b", "c"]
    assert (p.uses_future, p.tick_ms) == (False, None)
    assert p.name == ("specbox_style_tool" if cls is SpecBoxStyleTool else "specbox_style_server")


@pytest.mark.parametrize("cls", BOTH)
def test_using_it_before_layout_is_an_error(cls):
    with pytest.raises(RuntimeError, match="layout"):
        ev, v = call("a.x")
        cls(MEM).on_event(ev, v)


@pytest.mark.parametrize("cls", BOTH)
def test_refitting_replaces_the_model(cls):
    p = fitted(cls, [seq("a.x", "b.y")] * 6)
    p.layout(TOOLS, [seq("a.x", "c.w")] * 6)
    assert ids(act(p, "a.x")) == ["c"]


# ---------- in the engine ----------

def test_in_the_engine_the_first_call_is_cold_and_the_next_is_prefetched_during_the_current_tool():
    """Plan ready at 10 ms, nothing predicted for step 1: a.x is issued at 510 ms and is cold
    (100 + 20 = 120 ms). At that TOOL_CALL the model (5 chains a.x -> b.y, P = 0.75 with 3 tools... here
    4 tools: 6/9 = 0.667) prewarms b, ready at 610 ms. b.y is issued at 1030 ms: warm (20 ms)."""
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 500),
             tool("b.y", 20), llm("actor", 10)]
    policy = SpecBoxStyleTool(MEM)
    layout = policy.layout(TOOLS, [seq("a.x", "b.y")] * 5)
    r = emulate([Arrival("t", build("t", items, ("a.x",)), 0.0)], layout, policy, CFG)
    assert [(c.tool, c.kind, c.latency_ms) for c in r.calls] == \
           [("a.x", "cold", 120.0), ("b.y", "warm", 20.0)]
    assert r.prewarm_count == 1


def test_in_the_engine_a_weak_prediction_does_nothing():
    items = [llm("planner", 10), llm("actor", 500), tool("a.x", 20), llm("actor", 500),
             tool("b.y", 20), llm("actor", 10)]
    policy = SpecBoxStyleTool(MEM)
    layout = policy.layout(TOOLS, [seq("a.x", "b.y")])
    r = emulate([Arrival("t", build("t", items, ("a.x",)), 0.0)], layout, policy, CFG)
    assert r.prewarm_count == 0 and [c.kind for c in r.calls] == ["cold", "cold"]


# ---------- registry and shared checks ----------

def test_registry_builds_both_and_v1_stays_eight():
    assert len(POLICY_NAMES) == 8
    assert V2_POLICY_NAMES == (*POLICY_NAMES, "plan_width", "specbox_style_tool",
                               "specbox_style_server") and len(V2_POLICY_NAMES) == 11
    for name, cls in (("specbox_style_tool", SpecBoxStyleTool),
                      ("specbox_style_server", SpecBoxStyleServer)):
        p = build_policy(name, {"logs": 400}, {"logs": ["logs.parse_log"]}, 300.0)
        assert isinstance(p, cls) and p.name == name


@pytest.mark.parametrize("name", ["specbox_style_tool", "specbox_style_server"])
def test_no_lookahead_and_determinism_hold(name):
    import test_policies_shared as S
    a = [x for x in S.spy_run(name, S.TRACE_A) if x[0].t_ms < S.DIVERGE_MS]
    b = [x for x in S.spy_run(name, S.TRACE_B) if x[0].t_ms < S.DIVERGE_MS]
    assert a == b and a
    assert S.run_json(name, 3) == S.run_json(name, 3)
    policy = S.make(name)
    fresh = S.run_json(name, 5)
    S.run_json(name, 9, policy)
    assert S.run_json(name, 5, policy) == fresh
