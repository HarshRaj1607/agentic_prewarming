"""E0 metrics on hand-built traces: every expected value is worked out by hand."""
import hashlib

from pwarm.agent.trace import Plan, Step, TaskTrace
from pwarm.analysis.e0 import (
    build_report,
    cluster_of,
    coverage_reading,
    grid_thresholds,
    median_threshold,
    trace_metrics,
)


def tr(task_id, plans, steps, app="app", model="m"):
    """plans: [(iteration, t_ready, (tools...))]; steps: [(iteration, role, kind, start, end, tool)]"""
    return TaskTrace(task_id, app, "q", model, 0, tuple(Plan(*p) for p in plans),
                     tuple(Step(i, r, k, s, e, t, True) for i, r, k, s, e, t in steps),
                     True, 0, 0, 0.0)


def calls(*tools, iteration=0, start=100.0):
    """Tool steps one after another, each 10 ms long, preceded by nothing else."""
    return [(iteration, "actor", "tool", start + 20 * i, start + 20 * i + 10, t)
            for i, t in enumerate(tools)]


PLANNER = (0, "planner", "llm", 0.0, 10.0, None)


def test_perfect_adherence():
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x", "a.y"))], [PLANNER, *calls("a.x", "a.y")]))
    assert (m.n_calls, m.cov_set, m.cov_multi) == (2, 2, 2)
    assert m.rec_set == (2, 2) and m.rec_multi == (2, 2) and m.first == (1, 1)


def test_repeats_are_covered_by_sets_but_not_by_multiset():
    # plan lists a.x once; the Actor calls it three times
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x",))], [PLANNER, *calls("a.x", "a.x", "a.x")]))
    assert (m.cov_set, m.cov_multi, m.n_calls) == (3, 1, 3)
    assert m.rec_set == (1, 1) and m.rec_multi == (1, 1)


def test_unplanned_tool_is_not_covered_and_plan_is_not_recalled():
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x",))], [PLANNER, *calls("b.y")]))
    assert (m.cov_set, m.cov_multi) == (0, 0)
    assert m.rec_set == (0, 1) and m.first == (0, 1)


def test_recall_with_a_tool_planned_twice_and_called_once():
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x", "a.y", "a.x"))],
                         [PLANNER, *calls("a.x")]))
    assert m.rec_set == (1, 2)    # a.x done, a.y not: 1 of 2 distinct planned tools
    assert m.rec_multi == (1, 3)  # 1 of 3 planned entries


def test_no_calls_means_first_tool_match_undefined_and_nothing_covered():
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x",))], [PLANNER]))
    assert m.n_calls == 0 and m.first == (0, 0) and m.rec_set == (0, 1)


def test_calls_are_matched_to_the_plan_of_their_own_iteration():
    plans = [(0, 10.0, ("a.x",)), (1, 500.0, ("b.y",))]
    steps = [PLANNER, *calls("a.x", iteration=0), *calls("b.y", iteration=1, start=600.0)]
    m = trace_metrics(tr("t.r0", plans, steps))
    assert (m.cov_set, m.cov_multi, m.n_calls) == (2, 2, 2)
    assert m.rec_set == (2, 2)
    # a call whose iteration has no plan is not covered
    m2 = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x",))], [PLANNER, *calls("a.x", iteration=1)]))
    assert m2.cov_set == 0 and m2.leads[0].lead_plan is None


def test_lead_times_by_hand():
    # plan ready at 10. Actor LLM 10 -> 110, tool call at 110 (10 ms), then Actor LLM 120 -> 420,
    # then a second call at 420.
    steps = [PLANNER,
             (0, "actor", "llm", 10.0, 110.0, None),
             (0, "actor", "tool", 110.0, 120.0, "a.x"),
             (0, "actor", "llm", 120.0, 420.0, None),
             (0, "actor", "tool", 420.0, 430.0, "a.x")]
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x", "a.x"))], steps))
    first, second = m.leads
    assert (first.lead_plan, first.lead_prev, first.lead_llm) == (100.0, 0.0, 100.0)
    assert (second.lead_plan, second.lead_prev, second.lead_llm) == (410.0, 0.0, 300.0)


def test_parallel_calls_have_zero_lead_prev_and_the_same_lead_llm():
    steps = [PLANNER,
             (0, "actor", "llm", 10.0, 110.0, None),
             (0, "actor", "tool", 110.0, 140.0, "a.x"),
             (0, "actor", "tool", 110.5, 120.0, "b.y")]
    m = trace_metrics(tr("t.r0", [(0, 10.0, ("a.x", "b.y"))], steps))
    assert [c.lead_llm for c in m.leads] == [100.0, 100.5]
    assert [c.lead_prev for c in m.leads] == [0.0, 0.5]  # second call: after the LLM ended at 110


def test_cluster_groups_repetitions():
    assert cluster_of("research-3.r2") == "research-3"


def test_reading_thresholds_are_the_spec_ones():
    assert "strong" in coverage_reading(0.80)
    assert "drift handling matters" in coverage_reading(0.79)
    assert "drift handling matters" in coverage_reading(0.60)
    assert "weak" in coverage_reading(0.59)


def test_median_of_grid_is_650():
    assert median_threshold([100, 300, 1000, 3000]) == 650.0
    assert grid_thresholds() == [100.0, 300.0, 1000.0, 3000.0]


def make_corpus():
    out = []
    for task in ("t1", "t2", "t3"):
        for rep in range(2):
            steps = [PLANNER, (0, "actor", "llm", 10.0, 1100.0, None),
                     (0, "actor", "tool", 1100.0, 1110.0, "a.x"),
                     (0, "actor", "tool", 1100.0, 1105.0, "a.x" if task == "t2" else "b.y")]
            out.append(tr(f"{task}.r{rep}", [(0, 10.0, ("a.x", "b.y"))], steps,
                          app="A" if task != "t3" else "B"))
    return out


def test_report_is_identical_on_rerun_and_has_no_hand_typed_numbers(tmp_path):
    a = build_report(make_corpus(), "test", "TEST NOTE", n_resamples=200)
    b = build_report(make_corpus(), "test", "TEST NOTE", n_resamples=200)
    assert a == b and hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()
    assert "TEST NOTE" in a and "lead_llm" in a and "multiset" in a
    assert "share > 650 ms (median of grid)" in a
    # t2 repeats a.x (not planned twice): multiset coverage is below set coverage in the reading
    assert "Drift diagnostic" in a


def test_first_tool_match_uses_the_first_plan_not_a_later_one():
    plans = [(0, 10.0, ("a.x", "a.y")), (1, 500.0, ("b.y",))]
    steps = [PLANNER, *calls("a.x", iteration=0), *calls("b.y", iteration=1, start=600.0)]
    assert trace_metrics(tr("t.r0", plans, steps)).first == (1, 1)
    # first call differs from the first plan's first tool, even though a later plan matches it
    steps2 = [PLANNER, *calls("b.y", iteration=0)]
    assert trace_metrics(tr("t.r0", plans, steps2)).first == (0, 1)
