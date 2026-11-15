"""NK-03: fusion_rule (decision D2). Layouts and shares are worked out by hand.

Hand setup: tools a.x, b.y, c.w, d.q (servers a, b, c, d); memory a 128, b 200, c 400, d 512.
A chain is one training trace, as the set of tools it called. A pair of tools fuses if, among the
chains that call either, at least half call both; groups are then joined transitively.
"""
import dataclasses
from pathlib import Path

import pytest
import yaml

from emu_helpers import CFG, build, llm, tool
from pwarm.agent.trace import Step, TaskTrace, load_traces
from pwarm.emu import Arrival, EmuView, Event, emulate
from pwarm.policies.fusion_rule import FusionRule
from pwarm.split import load_split, split_traces

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ["a.x", "b.y", "c.w", "d.q"]
MEM = {"a": 128, "b": 200, "c": 400, "d": 512}


def chain(*names):
    steps = tuple(Step(0, "actor", "tool", 10.0 * i, 10.0 * i + 5, n, True)
                  for i, n in enumerate(names))
    return TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)


def layout_of(train, tools=TOOLS, mem=MEM, **kw):
    return FusionRule(mem, **kw).layout(tools, train)


def groups(layout):
    return {fid: sorted(spec.tools) for fid, spec in layout.items()}


def test_exactly_one_pair_fuses():
    """Chains: [a,b] [a,b] [c] [a]. (a,b): 3 chains call either, 2 call both = 2/3, fuse.
    (a,c): 4 call either, 0 both. (b,c): 3 either, 0 both. Nothing else is called together."""
    train = [chain("a.x", "b.y"), chain("a.x", "b.y"), chain("c.w"), chain("a.x")]
    lay = layout_of(train)
    assert groups(lay) == {"c": ["c.w"], "d": ["d.q"], "fused_1": ["a.x", "b.y"]}
    assert lay["fused_1"].memory_mb == 200       # largest member (b: 200), not a's 128
    assert lay["c"].memory_mb == 400 and lay["d"].memory_mb == 512
    assert all(spec.app is None for spec in lay.values())  # shared by all apps


def test_exactly_half_fuses_and_just_below_does_not():
    half = [chain("a.x", "b.y"), chain("a.x")]                       # 1 of 2 chains call both
    below = [chain("a.x", "b.y"), chain("a.x"), chain("b.y")]        # 1 of 3
    assert "fused_1" in layout_of(half)
    assert "fused_1" not in layout_of(below)


def test_fusion_is_transitive():
    """[a,b] and [b,c]: (a,b) 1/2 fuse, (b,c) 1/2 fuse, (a,c) 0/2 no. Closure: a, b, c in one."""
    lay = layout_of([chain("a.x", "b.y"), chain("b.y", "c.w")])
    assert groups(lay) == {"d": ["d.q"], "fused_1": ["a.x", "b.y", "c.w"]}
    assert lay["fused_1"].memory_mb == 400


def test_two_groups_are_numbered_by_their_first_tool():
    lay = layout_of([chain("c.w", "d.q"), chain("a.x", "b.y")] * 2)
    assert groups(lay) == {"fused_1": ["a.x", "b.y"], "fused_2": ["c.w", "d.q"]}


def test_a_tool_left_behind_stays_in_its_server_function():
    """a.z shares server a with a.x. Only a.x fuses with b.y; a.z stays in function a."""
    tools = ["a.x", "a.z", "b.y"]
    lay = layout_of([chain("a.x", "b.y")] * 2, tools=tools, mem={"a": 128, "b": 200})
    assert groups(lay) == {"a": ["a.z"], "fused_1": ["a.x", "b.y"]}
    assert lay["a"].memory_mb == 128


def test_no_training_chain_means_no_fusion():
    assert groups(layout_of([])) == {"a": ["a.x"], "b": ["b.y"], "c": ["c.w"], "d": ["d.q"]}
    # tools never called together are not fused either
    assert "fused_1" not in layout_of([chain("a.x"), chain("b.y"), chain("c.w")])


def test_a_tool_repeated_inside_one_chain_counts_once():
    """[a,a,a] and [b]: if repeats counted, a would look 'more called'. Sets: (a,b) 0 of 2."""
    assert "fused_1" not in layout_of([chain("a.x", "a.x", "a.x"), chain("b.y")])


def test_a_failed_call_still_counts():
    failed = dataclasses.replace(
        chain("a.x", "b.y"),
        steps=tuple(dataclasses.replace(s, ok=False) for s in chain("a.x", "b.y").steps))
    assert "fused_1" in layout_of([failed])


def test_train_order_does_not_matter_and_fits_do_not_accumulate():
    train = [chain("a.x", "b.y"), chain("c.w"), chain("a.x", "b.y")]
    policy = FusionRule(MEM)
    first = policy.layout(TOOLS, train)
    assert policy.layout(TOOLS, list(reversed(train))) == first
    other = policy.layout(TOOLS, [chain("c.w", "d.q")])           # a second fit on other data
    assert groups(other) == {"a": ["a.x"], "b": ["b.y"], "fused_1": ["c.w", "d.q"]}
    assert policy.layout(TOOLS, train) == first                   # nothing left over from it


def test_tool_outside_the_vocabulary_is_an_error():
    with pytest.raises(ValueError, match="z.nope"):
        layout_of([chain("a.x", "z.nope")])


def test_min_share_is_a_parameter():
    train = [chain("a.x", "b.y"), chain("a.x"), chain("b.y")]    # 1 of 3
    assert "fused_1" not in layout_of(train)
    assert "fused_1" in layout_of(train, min_share=0.3)


def test_policy_takes_no_runtime_action():
    p = FusionRule(MEM)
    view = EmuView(0.0, frozenset(), frozenset(), ("a.x",), (), {}, {})
    assert p.on_event(Event(0.0, "PLAN_READY", "t1", "planner", 0), view) == []
    assert p.uses_future is False and p.tick_ms is None


def test_fused_chain_pays_one_cold_start_in_the_engine():
    """a.x then b.y are in one function: cold 100 + exec 20 = 120, then warm 20."""
    policy = FusionRule({"a": 128, "b": 200})
    lay = policy.layout(["a.x", "b.y"], [chain("a.x", "b.y")] * 2)
    items = [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10),
             tool("b.y", 20), llm("actor", 10)]
    r = emulate([Arrival("t", build("t", items, ("a.x",)), 0.0)], lay, policy, CFG)
    assert [(c.kind, c.latency_ms) for c in r.calls] == [("cold", 120.0), ("warm", 20.0)]


# ---------- real corpus ----------

def real_vocabulary():
    cfg = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
    tools = sorted({t for a in cfg["apps"].values() for t in a["tools"]})
    return tools, cfg["server_memory_mb"]


def test_on_the_real_training_split_every_tool_is_in_exactly_one_function():
    tools, mem = real_vocabulary()
    train, _ = split_traces(load_traces(ROOT / "data" / "traces" / "main"),
                            load_split(ROOT / "data" / "splits.json"))
    lay = FusionRule(mem).layout(tools, train)
    placed = sorted(t for spec in lay.values() for t in spec.tools)
    assert placed == tools
    assert all(len(spec.tools) >= 2 for fid, spec in lay.items() if fid.startswith("fused_"))


def test_test_split_traces_never_change_the_fit():
    """Change the test traces completely: the layout fitted on the training side is the same."""
    tools, mem = real_vocabulary()
    traces = load_traces(ROOT / "data" / "traces" / "main")
    split = load_split(ROOT / "data" / "splits.json")
    train, test = split_traces(traces, split)
    baseline = FusionRule(mem).layout(tools, train)
    scrambled = [dataclasses.replace(t, steps=tuple(
        dataclasses.replace(s, tool="chart.make_line_chart" if s.kind == "tool" else s.tool)
        for s in t.steps)) for t in test]
    train2, _ = split_traces([t for t in traces if t not in test] + scrambled, split)
    assert train2 == train
    assert FusionRule(mem).layout(tools, train2) == baseline


def test_layout_does_not_depend_on_the_order_of_the_tool_list():
    train = [chain("c.w", "d.q"), chain("a.x", "b.y")] * 2
    lay = layout_of(train, tools=list(reversed(TOOLS)))
    assert groups(lay) == {"fused_1": ["a.x", "b.y"], "fused_2": ["c.w", "d.q"]}
    assert lay == layout_of(train)
    assert list(lay) == sorted(lay)  # function order is fixed too


def test_function_order_is_sorted_even_when_a_server_sorts_after_fused():
    tools = ["a.x", "b.y", "z.k"]
    lay = layout_of([chain("a.x", "b.y")] * 2, tools=tools, mem={"a": 128, "b": 200, "z": 128})
    assert list(lay) == ["fused_1", "z"]
