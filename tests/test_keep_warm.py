"""NK-04: keep_warm (decision D3). Ping every function every tau = 0.8 x keep_alive_s.

Engine setup (emu_helpers.CFG): cold start 100 ms, warm overhead 0, keep-alive 10 s, so tau = 8 s
and the ticks fall at the first arrival and every 8000 ms after it (while any task is unfinished).
"""
import pytest

from emu_helpers import CFG, build, llm, tool
from pwarm.emu import Arrival, EmuView, Event, Prewarm, emulate
from pwarm.policies.keep_warm import KeepWarm

MEM = {"a": 128, "b": 128}
FUNCTION_OF = {"a.x": "a", "a.z": "a", "b.y": "b"}


def tick_view():
    return EmuView(0.0, frozenset(), frozenset(), None, (), {"a": 100.0, "b": 100.0}, FUNCTION_OF)


def tick(policy, view=None):
    return policy.on_event(Event(8000.0, "TICK", ""), view or tick_view())


@pytest.mark.parametrize("keep_alive_s, tick_ms", [(60, 48_000), (300, 240_000), (900, 720_000)])
def test_tick_period_is_08_times_the_keep_alive(keep_alive_s, tick_ms):
    assert KeepWarm(MEM, keep_alive_s).tick_ms == pytest.approx(tick_ms)


def test_tau_fraction_is_a_parameter():
    assert KeepWarm(MEM, 100, tau_fraction=0.5).tick_ms == pytest.approx(50_000)


@pytest.mark.parametrize("bad", [0, -0.1, 1.5])
def test_bad_tau_fraction_is_rejected(bad):
    with pytest.raises(ValueError):
        KeepWarm(MEM, 300, tau_fraction=bad)


def test_bad_keep_alive_is_rejected():
    with pytest.raises(ValueError):
        KeepWarm(MEM, 0)


def test_a_tick_pings_every_function_once_in_name_order():
    # three tools, two functions: a.x and a.z share function a
    assert tick(KeepWarm(MEM, 300)) == [Prewarm("a"), Prewarm("b")]


def test_a_tick_pings_functions_that_are_already_warm_or_starting():
    """The point is to renew the idle timer, so warm functions are pinged too."""
    view = EmuView(0.0, frozenset({"a"}), frozenset({"b"}), None, (), {"a": 100.0, "b": 100.0},
                   FUNCTION_OF)
    assert tick(KeepWarm(MEM, 300), view) == [Prewarm("a"), Prewarm("b")]


@pytest.mark.parametrize("kind", ["PLAN_READY", "LLM_START", "LLM_END", "TOOL_CALL", "TOOL_RETURN"])
def test_only_ticks_cause_pings(kind):
    ev = Event(0.0, kind, "t1", "actor", 0, "a.x")
    assert KeepWarm(MEM, 300).on_event(ev, tick_view()) == []


def test_layout_is_all_separate_and_flags():
    policy = KeepWarm(MEM, 300)
    assert sorted(policy.layout(["a.x", "a.z", "b.y"], [])) == ["a", "b"]
    assert policy.uses_future is False and policy.name == "keep_warm"


class Recorded(KeepWarm):
    """KeepWarm that remembers when its ticks arrived."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.ticks = []

    def on_event(self, ev, view):
        if ev.kind == "TICK":
            self.ticks.append(ev.t_ms)
        return super().on_event(ev, view)


def one_call_task(task_id, plan=("a.x",)):
    return build(task_id, [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)],
                 plan)


def run_two_tasks(policy, second_arrival):
    layout = policy.layout(["a.x"], [])
    arrivals = [Arrival("t1", one_call_task("t1"), 0.0),
                Arrival("t2", one_call_task("t2"), second_arrival)]
    return emulate(arrivals, layout, policy, CFG)


def test_pings_fall_at_the_first_arrival_and_every_tau_after_it_including_between_tasks():
    """Task 1 runs 0 to 50 ms, task 2 runs 20000 to 20050 ms. Ticks: 0, 8000, 16000. The one that
    would be at 24000 is after the last task ended, so it never happens."""
    policy = Recorded({"a": 128}, 10)
    run_two_tasks(policy, 20_000.0)
    assert policy.ticks == [0.0, 8000.0, 16000.0]


def test_nothing_is_pinged_after_the_last_task_ends():
    policy = Recorded({"a": 128}, 10)
    r = run_two_tasks(policy, 20_000.0)
    assert max(policy.ticks) < 20_050.0
    assert r.prewarm_count == 3  # one ping per tick, one function


def test_a_ping_in_the_gap_keeps_the_instance_alive_for_the_second_task():
    """Without pings the instance used at ~100 ms is gone after 10 s, and task 2 (call at 20020 ms)
    pays a cold start. With pings at 8000 and 16000 it is warm: latency is just the 20 ms exec.
    Task 1's call (at 20 ms) meets the instance the first ping started at 0 ms, which is ready at
    100 ms: it waits 80 ms, then executes 20 ms, so its latency is 100 ms."""
    policy = Recorded({"a": 128}, 10)
    r = run_two_tasks(policy, 20_000.0)
    assert [(c.task_id, c.kind, c.latency_ms) for c in r.calls] == \
           [("t1", "prewarm_wait", 100.0), ("t2", "warm", 20.0)]


def test_keep_warm_pays_for_its_pings():
    """Pings are billed: cost is higher than doing nothing, and the call is faster."""
    from pwarm.policies.simple import AllSeparate
    base = AllSeparate({"a": 128})
    r_base = emulate([Arrival("t1", one_call_task("t1"), 0.0),
                      Arrival("t2", one_call_task("t2"), 20_000.0)],
                     base.layout(["a.x"], []), base, CFG)
    r_keep = run_two_tasks(KeepWarm({"a": 128}, 10), 20_000.0)
    assert r_keep.mcp_cost_usd > r_base.mcp_cost_usd
    assert [c.kind for c in r_base.calls] == ["cold", "cold"]


def test_tau_fraction_one_is_allowed():
    assert KeepWarm(MEM, 300, tau_fraction=1.0).tick_ms == pytest.approx(300_000)
