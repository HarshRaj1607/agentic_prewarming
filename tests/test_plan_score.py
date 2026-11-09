"""plan_score (SPEC 2.4): every expected prewarm is worked out by hand.

Setup used throughout. Three functions a, b, c (one tool each: a.x, b.y, c.z), cold start 300 ms
unless a test says otherwise, default parameters (k=3, a0=0.8, drift_decay=0.5, a_min=0.2, c_ms=100).
The Markov model is trained on two traces a.x -> b.y, so with vocabulary size 3:
  P(a.x | start) = 3/5, P(b.y | start) = P(c.z | start) = 1/5
  P(b.y | a.x) = 3/5,   P(a.x | a.x) = P(c.z | a.x) = 1/5
  any other last tool (b.y, c.z): uniform 1/3.
"""
import dataclasses

import pytest

from emu_helpers import CFG, build, llm, tool
from pwarm.agent.trace import Step, TaskTrace
from pwarm.emu import Arrival, EmuView, Event, NullPolicy, Prewarm, emulate
from pwarm.policies.plan_score import PlanScore, PlanScoreParams

TOOLS = ["a.x", "b.y", "c.z"]
MEM = {"a": 128, "b": 128, "c": 128}
FUNCTION_OF = {"a.x": "a", "b.y": "b", "c.z": "c"}


def train_trace(*names):
    steps = tuple(Step(0, "actor", "tool", 10.0 * i, 10.0 * i + 5, n, True)
                  for i, n in enumerate(names))
    return TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)


TRAIN = [train_trace("a.x", "b.y"), train_trace("a.x", "b.y")]


def make(**overrides):
    policy = PlanScore(PlanScoreParams(**overrides), MEM)
    policy.layout(TOOLS, TRAIN)  # fits the Markov model, as the emulator's caller does
    return policy


def view(plan, called=(), warm=(), starting=(), cold=300.0):
    return EmuView(0.0, frozenset(warm), frozenset(starting), tuple(plan), tuple(called),
                   {f: cold for f in "abc"}, FUNCTION_OF)


def ev(kind, task="t1", role=None, tool_name=None):
    return Event(0.0, kind, task, role, 0, tool_name)


def plan_ready(policy, plan, task="t1", **view_kw):
    return policy.on_event(ev("PLAN_READY", task, "planner"), view(plan, **view_kw))


def actor_start(policy, plan, task="t1", **view_kw):
    return policy.on_event(ev("LLM_START", task, "actor"), view(plan, **view_kw))


def call(policy, plan, name, task="t1"):
    return policy.on_event(ev("TOOL_CALL", task, "actor", name), view(plan))


def ids(actions):
    return sorted(a.function_id for a in actions)


# --- the score and the cost test ---

def test_plan_ready_prewarms_planned_functions():
    # a: p = 0.8*1 + 0.2*(3/5) = 0.92 -> 276 ms > 100.  b: 0.8 + 0.2*(1/5) = 0.84 -> 252 > 100.
    # c is not planned: p = 0.2*(1/5) = 0.04 -> 12 ms, not enough.
    assert ids(plan_ready(make(), ["a.x", "b.y"])) == ["a", "b"]


def test_cost_test_boundary_is_strict():
    p = make(a0=1.0, drift_decay=1.0)  # a = 1, so p = 1 for a planned function
    assert plan_ready(p, ["a.x"], cold=100.0) == []          # 1 * 100 > 100 is false
    assert ids(plan_ready(make(a0=1.0, drift_decay=1.0), ["a.x"], cold=101.0)) == ["a"]


def test_known_consequence_at_the_smallest_cold_start_nothing_is_prewarmed():
    # p can never exceed 1, so with c_ms = 100 and cold start 100 ms the policy never acts.
    p = make()
    assert plan_ready(p, ["a.x", "b.y", "c.z"], cold=100.0) == []
    assert actor_start(p, ["a.x", "b.y", "c.z"], called=("a.x",), cold=100.0) == []
    assert ids(plan_ready(make(), ["a.x", "b.y", "c.z"], cold=300.0)) != []


def test_cold_start_is_read_per_function():
    v = EmuView(0.0, frozenset(), frozenset(), ("a.x", "b.y"), (),
                {"a": 1000.0, "b": 100.0, "c": 100.0}, FUNCTION_OF)
    # a: 0.92 * 1000 > 100 yes. b: 0.84 * 100 = 84 no.
    assert ids(make().on_event(ev("PLAN_READY", "t1", "planner"), v)) == ["a"]


def test_skips_functions_already_warm_or_starting():
    out = plan_ready(make(), ["a.x", "b.y", "c.z"], warm=("a",), starting=("b",))
    assert ids(out) == ["c"]


def test_actions_are_prewarms_of_function_ids():
    assert all(isinstance(a, Prewarm) for a in plan_ready(make(), ["a.x"]))


# --- the plan window (k) and the remaining list ---

def test_only_the_first_k_remaining_entries_count():
    plan = ["a.x", "a.x", "a.x", "c.z"]
    assert ids(plan_ready(make(), plan)) == ["a"]                 # c.z is the 4th entry
    assert ids(plan_ready(make(k=4), plan)) == ["a", "c"]
    assert ids(plan_ready(make(k=None), plan)) == ["a", "c"]      # None means the whole plan
    assert ids(plan_ready(make(k=1), ["a.x", "b.y"])) == ["a"]


def test_a_called_tool_leaves_remaining_by_its_first_occurrence_only():
    p = make(k=2)
    assert ids(plan_ready(p, ["a.x", "a.x", "b.y", "c.z"])) == ["a"]   # window a.x, a.x
    call(p, ["a.x", "a.x", "b.y", "c.z"], "a.x")                        # remaining a.x, b.y, c.z
    # Window is now a.x, b.y. (Removing every a.x would give b.y, c.z and prewarm c.)
    assert ids(actor_start(p, ["a.x", "a.x", "b.y", "c.z"], called=("a.x",))) == ["a", "b"]


def test_first_occurrence_is_removed_not_the_last():
    p = make(k=1)
    plan_ready(p, ["a.x", "b.y", "a.x"])
    call(p, ["a.x", "b.y", "a.x"], "a.x")        # remaining b.y, a.x; window of 1 is b.y
    assert ids(actor_start(p, ["a.x", "b.y", "a.x"], called=("a.x",))) == ["b"]


# --- drift ---

def drift_setup(**overrides):
    """Plan has only a.x; function b is judged on history alone. After a drift to c.z the last
    called tool is c.z (unseen in training), so hist(b) = 1/3 and p(b) = (1 - a) / 3."""
    p = make(**overrides)
    plan_ready(p, ["a.x"], cold=1000.0)
    return p


def b_prewarmed(p, cold=1000.0):
    return "b" in ids(actor_start(p, ["a.x"], called=("c.z",), cold=cold))


def test_a_planned_call_does_not_lower_trust():
    p = drift_setup()
    call(p, ["a.x"], "a.x")
    # a stays 0.8: p(b) = 0.2/3 = 0.067 -> 67 ms at cold start 1000, not enough
    assert not b_prewarmed(p)


def test_a_drift_halves_trust():
    p = drift_setup()
    call(p, ["a.x"], "c.z")            # not in remaining: a = 0.8 * 0.5 = 0.4
    assert b_prewarmed(p)              # p(b) = 0.6/3 = 0.2 -> 200 ms > 100


def test_trust_never_drops_below_a_min():
    # a0 = 0.5, decay 0.1, a_min 0.3. One drift: a = max(0.3, 0.05) = 0.3, p(b) = 0.7/3 = 0.233.
    # At cold start 400 that is 93 ms: not enough. Without the floor a = 0.05, p = 0.317, 127 ms.
    p = make(a0=0.5, drift_decay=0.1, a_min=0.3)
    plan_ready(p, ["a.x"], cold=400.0)
    call(p, ["a.x"], "c.z")
    assert not b_prewarmed(p, cold=400.0)


def test_trust_drops_further_on_a_second_drift_down_to_the_floor():
    # a0 = 0.8, decay 0.5, a_min 0.2: 0.8 -> 0.4 -> 0.2 -> 0.2. At a = 0.2, p(b) = 0.8/3 = 0.267.
    # Choose c_ms = 70 and cold 300: 0.4 gives 0.2 * 300 = 60 (no), 0.2 gives 80 (yes).
    p = make(c_ms=70.0)
    plan_ready(p, ["a.x"], cold=300.0)
    call(p, ["a.x"], "c.z")
    assert not b_prewarmed(p, cold=300.0)
    call(p, ["a.x"], "c.z")
    assert b_prewarmed(p, cold=300.0)
    call(p, ["a.x"], "c.z")            # stays at the floor
    assert b_prewarmed(p, cold=300.0)


def test_each_task_keeps_its_own_trust_and_plan():
    p = make()
    plan_ready(p, ["a.x"], task="t1", cold=1000.0)
    plan_ready(p, ["a.x"], task="t2", cold=1000.0)
    call(p, ["a.x"], "c.z", task="t1")                      # only t1 drifts
    t1 = actor_start(p, ["a.x"], task="t1", called=("c.z",), cold=1000.0)
    t2 = actor_start(p, ["a.x"], task="t2", called=("c.z",), cold=1000.0)
    assert "b" in ids(t1) and "b" not in ids(t2)


def test_a_new_plan_resets_trust_and_remaining():
    p = drift_setup()
    call(p, ["a.x"], "c.z")                                  # a = 0.4
    out = plan_ready(p, ["a.x"], called=("c.z",), cold=1000.0)   # re-plan: a = 0.8 again
    assert "b" not in ids(out)
    assert not b_prewarmed(p)


# --- history ---

def test_history_uses_start_token_then_the_last_called_tool():
    p = make(a0=0.0, a_min=0.0)              # a = 0: p is the Markov probability alone
    # Need p * 300 > 100, i.e. p > 1/3. At start: P(a.x) = 3/5 only.
    assert ids(plan_ready(p, [])) == ["a"]
    # After a.x: P(b.y | a.x) = 3/5 only (P(a.x | a.x) = 1/5).
    assert ids(actor_start(p, [], called=("a.x",))) == ["b"]


# --- when it acts ---

def test_acts_only_at_plan_ready_and_actor_llm_start():
    p = make()
    plan_ready(p, ["a.x", "b.y"])
    assert ids(actor_start(p, ["a.x", "b.y"])) == ["a", "b"]
    quiet = [ev("LLM_START", "t1", "planner"), ev("LLM_START", "t1", "evaluator"),
             ev("LLM_END", "t1", "actor"), ev("TOOL_CALL", "t1", "actor", "a.x"),
             ev("TOOL_RETURN", "t1", "actor", "a.x"), ev("TICK", "")]
    for e in quiet:
        assert p.on_event(e, view(["a.x", "b.y"])) == []


def test_deterministic_order_of_actions():
    out = plan_ready(make(c_ms=0.0), ["c.z", "b.y", "a.x"])
    assert [a.function_id for a in out] == ["a", "b", "c"]


# --- ablations are parameter settings (SPEC section 3) ---

def test_a1_plan_only_trust_never_changes():
    p = make(a0=1.0, drift_decay=1.0)
    plan_ready(p, ["a.x"], cold=1000.0)
    for _ in range(3):
        call(p, ["a.x"], "c.z")
    assert not b_prewarmed(p)                  # history has weight 0


def test_a3_no_drift_decay():
    p = make(drift_decay=1.0)
    plan_ready(p, ["a.x"], cold=1000.0)
    call(p, ["a.x"], "c.z")
    assert not b_prewarmed(p)


def test_a4_no_cost_test_prewarms_everything_with_positive_score():
    assert ids(plan_ready(make(c_ms=0.0), ["a.x"])) == ["a", "b", "c"]


# --- layout and training ---

def test_layout_is_all_separate_with_server_memory():
    layout = make().layout(TOOLS, TRAIN)
    assert {f: (sorted(s.tools), s.memory_mb) for f, s in layout.items()} == {
        "a": (["a.x"], 128), "b": (["b.y"], 128), "c": (["c.z"], 128)}


def test_fit_uses_only_the_training_traces_it_is_given():
    other = [train_trace("c.z", "c.z"), train_trace("c.z", "c.z")]
    p = PlanScore(PlanScoreParams(a0=0.0, a_min=0.0), MEM)
    p.layout(TOOLS, other)                          # history now says c.z follows start
    assert ids(plan_ready(p, [])) == ["c"]


def test_not_a_future_policy():
    assert PlanScore(PlanScoreParams(), MEM).uses_future is False
    assert PlanScore(PlanScoreParams(), MEM).tick_ms is None


# --- inside the emulator ---

CFG1000 = dataclasses.replace(CFG, cold_start_ms=1000.0)


def one_task(items, plan_tools, policy):
    t = build("t", items, plan_tools)
    return emulate([Arrival("t", t, 0.0)], policy.layout(TOOLS, TRAIN), policy, CFG1000), t


def test_emulated_prewarm_hides_part_of_the_cold_start():
    # Plan ready at 10 ms. The Actor LLM call runs 10 to 610 ms, then a.x is called at 610.
    # plan_score prewarms a at 10 ms (p = 0.8 + 0.2/3 = 0.867 -> 867 ms > 100); b: 0.067 -> 67, no.
    # The instance is ready at 1010 ms, so the call waits 400 ms: 400 + 0 overhead + 50 exec.
    items = [llm("planner", 10), llm("actor", 600), tool("a.x", 50)]
    policy = PlanScore(PlanScoreParams(), MEM)
    r, _ = one_task(items, ("a.x",), policy)
    (c,) = r.calls
    assert (c.kind, c.latency_ms) == ("prewarm_wait", 450.0)
    assert r.prewarm_count == 1
    base = emulate([Arrival("t", build("t", items, ("a.x",)), 0.0)],
                   policy.layout(TOOLS, TRAIN), NullPolicy(), CFG1000)
    assert base.calls[0].latency_ms == 1050.0      # cold: 1000 + 50


def test_no_lookahead_prefix_of_actions_is_the_same_when_the_future_differs():
    # Two tasks identical up to the second tool call; it is b.y in one and c.z in the other.
    def actions_log(second_tool):
        items = [llm("planner", 10), llm("actor", 100), tool("a.x", 20),
                 llm("actor", 100), tool(second_tool, 20)]
        log = []
        inner = PlanScore(PlanScoreParams(), MEM)

        class Spy:
            name, uses_future, tick_ms = "spy", False, None

            def layout(self, tools, train):
                return inner.layout(tools, train)

            def on_event(self, e, v):
                out = inner.on_event(e, v)
                log.append((e.t_ms, e.kind, e.tool, tuple(a.function_id for a in out)))
                return out

        t = build("t", items, ("a.x", "b.y"))
        r = emulate([Arrival("t", t, 0.0)], Spy().layout(TOOLS, TRAIN), Spy(), CFG1000)
        return log, r.calls[1].issue_ms

    log_b, t_b = actions_log("b.y")
    log_c, t_c = actions_log("c.z")
    assert t_b == t_c
    before_b = [e for e in log_b if e[0] < t_b]
    before_c = [e for e in log_c if e[0] < t_c]
    assert before_b == before_c and len(before_b) > 5
    assert any(e[3] for e in before_b)             # the prefix does contain real prewarms


def test_a_tool_outside_the_vocabulary_in_the_plan_is_ignored():
    assert plan_ready(make(), ["zzz.nope"]) == plan_ready(make(), [])


def test_params_are_checked():
    with pytest.raises(ValueError):
        PlanScoreParams(a0=1.5)
    with pytest.raises(ValueError):
        PlanScoreParams(k=0)


# --- functions holding several tools, ordering, and events before a plan ---

def merged_view(plan, called=()):
    """Function m holds a.x and b.y (as in a merged layout); c holds c.z."""
    return EmuView(0.0, frozenset(), frozenset(), tuple(plan), tuple(called),
                   {"m": 300.0, "c": 300.0}, {"a.x": "m", "b.y": "m", "c.z": "c"})


def test_a_function_is_planned_if_any_of_its_tools_is_in_the_window():
    p = make()
    out = p.on_event(ev("PLAN_READY", "t1", "planner"), merged_view(["a.x"]))
    # m: plan = 1 because a.x is planned: p = 0.8 + 0.2 * 3/5 = 0.92 -> 276 ms, prewarmed
    assert ids(out) == ["m"]


def test_history_of_a_function_is_its_best_tool():
    p = make(a0=0.0, a_min=0.0)           # p is history alone
    out = p.on_event(ev("PLAN_READY", "t1", "planner"), merged_view([]))
    # m: max(P(a.x | start) = 3/5, P(b.y | start) = 1/5) = 0.6 -> 180 ms, prewarmed.
    # (Taking the smaller, 0.2, gives 60 ms and no prewarm.)
    assert ids(out) == ["m"]


def test_actions_come_in_sorted_function_order_whatever_the_view_order():
    reversed_view = EmuView(0.0, frozenset(), frozenset(), ("a.x",), (),
                            {"a": 300.0, "b": 300.0, "c": 300.0},
                            {"c.z": "c", "b.y": "b", "a.x": "a"})
    out = make(c_ms=0.0).on_event(ev("PLAN_READY", "t1", "planner"), reversed_view)
    assert [a.function_id for a in out] == ["a", "b", "c"]


def test_events_before_any_plan_are_harmless():
    p = make()
    assert call(p, ["a.x"], "a.x", task="never_planned") == []
    assert actor_start(p, ["a.x"], task="never_planned") == []
