"""E2 runner and report, and the post-hoc cause classifier. SYNTHETIC traces only."""
import json

import numpy as np
import pytest

from emu_helpers import CFG, PrewarmAtPlan, build, llm, single_fn, tool
from pwarm.agent.trace import Plan
from pwarm.emu import Arrival, NullPolicy, emulate
from pwarm.experiments import e1_run as E1
from pwarm.experiments import e2_report as R2
from pwarm.experiments import e2_run as E2
from pwarm.experiments import exploratory_causes as X
from pwarm.experiments.e1_report import load_run
from pwarm.experiments.synthetic_corpus import make_corpus

SEEDS, N_TASKS = range(2), 10
WORKLOADS = ["steady", "sparse", "bursty"]


# ---------- the variants ----------

def test_the_variants_are_the_ones_in_prereg_section_10():
    labels = [v.label for v in E2.variants()]
    assert len(labels) == len(set(labels)) == 2 + 4 + 4 + 4 + 4 + 3
    assert {v.ablation for v in E2.variants()} == {"ref", "A1", "A2", "A3", "A4", "A5", "A6", "A7",
                                                   "A8"}
    by = {v.label: v for v in E2.variants()}
    assert dict(by["A1 plan only"].plan_score) == {"a0": 1.0, "drift_decay": 1.0}
    assert dict(by["A3 drift_decay=1"].plan_score) == {"drift_decay": 1.0}
    assert dict(by["A4 c_ms=0"].plan_score) == {"c_ms": 0.0}
    assert [by[f"A5 noise {p:g}"].noise for p in (0, 0.1, 0.2, 0.4)] == [0.0, 0.1, 0.2, 0.4]
    assert [dict(by[k].plan_score)["k"] for k in ("A6 k=1", "A6 k=2", "A6 k=3", "A6 k=all")] == [
        1, 2, 3, None]
    assert [dict(by[f"A7 c_ms={c}"].plan_score)["c_ms"] for c in (0, 50, 100, 200)] == [
        0.0, 50.0, 100.0, 200.0]
    assert [by[f"A8 merged x{m:g}"].merged_multiplier for m in (1, 1.5, 2)] == [1.0, 1.5, 2.0]
    assert by["A2 history_only"].policy == "history_only"


# ---------- plan noise ----------

VOCAB = tuple(f"t{i}" for i in range(12))


def trace_with_plan(tools):
    t = build("x", [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)])
    return t.__class__(**{**t.__dict__, "plans": (Plan(0, 10.0, tuple(tools)),)})


def test_noise_zero_changes_nothing_and_keeps_the_steps():
    t = trace_with_plan(["a.x", "b.y", "c.z"])
    out = E2.noisy_plans(t, 0.0, np.random.default_rng(1), VOCAB)
    assert out.plans == t.plans and out.steps == t.steps


def test_noise_rates_are_close_to_p_and_added_tools_come_from_the_vocabulary():
    rng = np.random.default_rng(0)
    plan = ["a.x"] * 20
    kept = added = n = 0
    for _ in range(300):
        out = E2.noisy_plans(trace_with_plan(plan), 0.4, rng, VOCAB).plans[0].tools
        kept += sum(t == "a.x" for t in out)
        added += sum(t in VOCAB for t in out)
        n += len(plan)
    assert kept / n == pytest.approx(0.6, abs=0.03)           # each entry dropped with p = 0.4
    assert added / (300 * 21) == pytest.approx(0.4, abs=0.03)  # one insertion per gap with p = 0.4


def test_noise_is_reproducible_per_seed_and_differs_between_seeds():
    t = trace_with_plan(["a.x", "b.y", "c.z", "a.x"])
    one = [E2.noisy_plans(t, 0.4, np.random.default_rng([3, 40]), VOCAB) for _ in range(2)]
    assert one[0].plans == one[1].plans
    other = E2.noisy_plans(t, 0.4, np.random.default_rng([4, 40]), VOCAB)
    outs = {E2.noisy_plans(t, 0.4, np.random.default_rng([s, 40]), VOCAB).plans for s in range(20)}
    assert len(outs) > 1 and other is not None


def test_noise_can_add_to_an_empty_plan():
    t = trace_with_plan([])
    sizes = {len(E2.noisy_plans(t, 1.0, np.random.default_rng(s), VOCAB).plans[0].tools)
             for s in range(5)}
    assert sizes == {1}                                        # the one gap is always filled at p = 1


# ---------- the run ----------

@pytest.fixture(scope="module")
def design():
    traces, split = make_corpus()
    return E1.design_from(traces, split, seeds=SEEDS, n_tasks=N_TASKS)


@pytest.fixture(scope="module")
def e2(design):
    return E2.run_design(design, workers=1)


@pytest.fixture(scope="module")
def e1(design):
    records, calls = E1.run_design(design, workers=1)
    return records, calls


def key(records):
    return {(r["workload"], r["policy"], r["seed"]): r for r in records}


def test_number_of_runs_and_the_headline_cell(e2):
    assert len(e2) == len(E2.variants()) * 3 * len(SEEDS)
    assert {(r["cold_ms"], r["keep_s"], r["side"]) for r in e2} == {(300.0, 300.0, "main")}


def test_variants_that_equal_the_reference_reproduce_it(e2):
    k = key(e2)
    for w in WORKLOADS:
        for s in SEEDS:
            ref = k[(w, "plan_score", s)]["hash"]
            assert k[(w, "A5 noise 0", s)]["hash"] == ref
            assert k[(w, "A6 k=3", s)]["hash"] == ref
            assert k[(w, "A7 c_ms=100", s)]["hash"] == ref
            assert k[(w, "A7 c_ms=0", s)]["hash"] == k[(w, "A4 c_ms=0", s)]["hash"]


def test_e2_replays_the_same_arrivals_and_runs_as_e1(e1, e2):
    k1, k2 = key(e1[0] if False else [r for r in e1[0] if (r["side"], r["cold_ms"], r["keep_s"],
                                                           r["variant"]) == ("main", 300.0, 300.0,
                                                                              "base")]), key(e2)
    for w in WORKLOADS:
        for s in SEEDS:
            assert k2[(w, "all_separate", s)]["arrivals_hash"] == k1[(w, "all_separate", s)][
                "arrivals_hash"]
            assert k2[(w, "plan_score", s)]["hash"] == k1[(w, "plan_score", s)]["hash"]
            assert k2[(w, "A8 merged x1", s)]["hash"] == k1[(w, "all_merged", s)]["hash"]


def test_every_variant_builds_the_policy_it_names(design):
    """The parameters reach the policy (A1 and A7 c_ms=200 can give the same runs as the reference
    on a tiny synthetic corpus, so the wiring is checked directly)."""
    from pwarm.policies.plan_score import PlanScoreParams
    base = PlanScoreParams()
    want = {"A1 plan only": {"a0": 1.0, "drift_decay": 1.0}, "A3 drift_decay=1": {"drift_decay": 1.0},
            "A4 c_ms=0": {"c_ms": 0.0}, "A6 k=1": {"k": 1}, "A6 k=2": {"k": 2},
            "A6 k=all": {"k": None}, "A7 c_ms=50": {"c_ms": 50.0}, "A7 c_ms=200": {"c_ms": 200.0}}
    by = {v.label: v for v in E2.variants()}
    for label, change in want.items():
        got = E2.make_policy(by[label], design, 300.0)
        assert got.params == PlanScoreParams(**{**base.__dict__, **change}), label
    assert E2.make_policy(by["plan_score"], design, 300.0).params == base
    assert E2.make_policy(by["A2 history_only"], design, 300.0).name == "history_only"
    assert E2.make_policy(by["A8 merged x2"], design, 300.0).name == "all_merged"


def test_the_ablations_that_must_change_the_runs_do(e2):
    k = key(e2)
    for lab in ("A2 history_only", "A4 c_ms=0", "A5 noise 0.4", "A6 k=1", "A8 merged x2"):
        assert any(k[(w, lab, s)]["hash"] != k[(w, "plan_score", s)]["hash"]
                   for w in WORKLOADS for s in SEEDS), lab


def test_a_longer_merged_cold_start_never_lowers_p95(e2):
    k = key(e2)
    for w in WORKLOADS:
        for s in SEEDS:
            x1, x2 = k[(w, "A8 merged x1", s)]["p95_ms"], k[(w, "A8 merged x2", s)]["p95_ms"]
            assert x2 >= x1


def test_two_worker_processes_give_the_same_results(design, e2):
    again = E2.run_design(design, workers=2)
    assert E1.results_hash(again) == E1.results_hash(e2)


# ---------- the report ----------

def write_runs(tmp_path, design, e1, e2):
    r1, c1 = e1
    E1.write_outputs(tmp_path / "e1", design, r1, c1, "synthetic", {})
    (tmp_path / "e2").mkdir()
    (tmp_path / "e2" / "results.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in e2) + "\n", encoding="utf-8")
    man = E1.manifest(design, e2, "synthetic", E2.pool_flags(design))
    (tmp_path / "e2" / "manifest.json").write_text(json.dumps(man), encoding="utf-8")


def test_report_has_sanity_checks_ablations_splits_and_the_post_hoc_tables(tmp_path, design, e1, e2):
    write_runs(tmp_path, design, e1, e2)
    e2r, man2 = R2.load_results(tmp_path / "e2")
    e1r, man1 = R2.load_results(tmp_path / "e1")
    _, _, calls = load_run(tmp_path / "e1")
    text = R2.render(e2r, man2, e1r, man1, calls)
    for part in ("Sanity checks", "Ablations of plan_score", "A8 merged x2", "A5 noise 0.4",
                 "Drift split and long-chain split", "drift traces", "long traces",
                 "EXPLORATORY, POST-HOC", "Table 1. Cost of keep_warm next to plan_all",
                 "Table 2. Why calls were not warm", "keep_warm / plan_all", "no win rule",
                 "SYNTHETIC RUN", "EMULATED", "guidance, not a rule"):
        assert part in text, part
    assert text.count("PASS") >= 4 and "FAIL" not in text
    assert "oracle" not in text.lower()
    assert "Not computed" in text


def test_post_hoc_tables_come_after_everything_pre_registered(tmp_path, design, e1, e2):
    write_runs(tmp_path, design, e1, e2)
    e2r, man2 = R2.load_results(tmp_path / "e2")
    e1r, man1 = R2.load_results(tmp_path / "e1")
    _, _, calls = load_run(tmp_path / "e1")
    text = R2.render(e2r, man2, e1r, man1, calls)
    assert text.index("EXPLORATORY, POST-HOC") > text.index("Drift split") > text.index("Ablations")


def test_report_writes_nothing_when_a_sanity_check_fails(tmp_path, design, e1, e2):
    bad = [dict(r) for r in e2]
    for r in bad:
        if r["policy"] == "plan_score":
            r["hash"] = "0" * 64                      # no longer reproduces E1
    write_runs(tmp_path, design, e1, bad)
    with pytest.raises(SystemExit, match="SANITY CHECK FAILED"):
        R2.main([str(tmp_path / "e2"), "--e1", str(tmp_path / "e1"), "--out",
                 str(tmp_path / "e2.md")])
    assert not (tmp_path / "e2.md").exists()


def test_subgroup_p95_uses_only_the_flagged_traces():
    calls = {("steady", "p"): {0: {"lat": np.array([1.0, 2.0, 100.0, 200.0]),
                                   "pool": np.array([0, 0, 1, 1], dtype=np.int16)}}}
    only0 = R2.subgroup_p95(calls, "steady", "p", np.array([True, False]))
    only1 = R2.subgroup_p95(calls, "steady", "p", np.array([False, True]))
    assert only0[0] == pytest.approx(np.percentile([1.0, 2.0], 95))
    assert only1[0] == pytest.approx(np.percentile([100.0, 200.0], 95))
    assert np.isnan(R2.subgroup_p95(calls, "steady", "p", np.array([False, False]))[0])


def test_paired_difference_skips_seeds_without_calls():
    d, lo, hi, n = R2.boot_diff(np.array([10.0, np.nan, 30.0]), np.array([5.0, 7.0, 20.0]))
    assert n == 2 and d == pytest.approx(7.5) and lo <= d <= hi


def test_pool_flags_follow_the_e0_definitions(design):
    flags = E2.pool_flags(design)
    n = len(design.sides["main"].replay)
    assert len(flags["pool_drift"]) == len(flags["pool_long"]) == len(flags["main_pool_clusters"]) == n
    for t, drift, long_ in zip(design.sides["main"].replay, flags["pool_drift"],
                               flags["pool_long"], strict=True):
        calls = [s.tool for s in t.steps if s.kind == "tool"]
        assert long_ == (len(calls) >= 4)
        planned = list(t.plans[0].tools)
        uncovered = False
        for c in calls:
            if c in planned:
                planned.remove(c)
            else:
                uncovered = True
        assert drift == uncovered


# ---------- the post-hoc cause classifier ----------

def test_parallel_calls_to_one_function_second_is_cold_because_of_the_first():
    """Both calls start together (cold 100): the first finds no instance, the second finds the first
    one busy and needs a second instance."""
    t = build("t", [llm("planner", 10), llm("actor", 10),
                    [("actor", "tool", 20, "a.x"), ("actor", "tool", 20, "a.x")], llm("actor", 10)])
    res = emulate([Arrival("t", t, 0.0)], single_fn(), NullPolicy(), CFG)
    assert [c.kind for c in res.calls] == ["cold", "cold"]
    assert X.classify(list(res.calls)) == {"cold_no_instance": 1, "cold_parallel": 1,
                                           "prewarm_wait": 0, "warm": 0}


def test_a_call_after_the_instance_expired_is_cold_with_no_instance():
    items = [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)]
    arrivals = [Arrival("t1", build("t1", items), 0.0), Arrival("t2", build("t2", items), 20_000.0)]
    res = emulate(arrivals, single_fn(), NullPolicy(), CFG)             # keep-alive 10 s
    assert X.classify(list(res.calls)) == {"cold_no_instance": 2, "cold_parallel": 0,
                                           "prewarm_wait": 0, "warm": 0}


def test_a_call_that_joins_a_starting_prewarm_is_counted_separately():
    """Plan ready at 10 ms starts the prewarm (ready at 110); the call is issued at 20 ms."""
    t = build("t", [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)])
    res = emulate([Arrival("t", t, 0.0)], single_fn(), PrewarmAtPlan("F"), CFG)
    assert [c.kind for c in res.calls] == ["prewarm_wait"]
    assert X.classify(list(res.calls))["prewarm_wait"] == 1


def test_a_second_call_within_keep_alive_is_warm():
    items = [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10), tool("a.x", 20),
             llm("actor", 10)]
    res = emulate([Arrival("t", build("t", items), 0.0)], single_fn(), NullPolicy(), CFG)
    assert X.classify(list(res.calls)) == {"cold_no_instance": 1, "cold_parallel": 0,
                                           "prewarm_wait": 0, "warm": 1}


def test_a_call_from_another_task_that_overlaps_counts_as_parallel():
    items = [llm("planner", 10), llm("actor", 10), tool("a.x", 20), llm("actor", 10)]
    arrivals = [Arrival("t1", build("t1", items), 0.0), Arrival("t2", build("t2", items), 50.0)]
    res = emulate(arrivals, single_fn(), NullPolicy(), CFG)             # t1's call is in flight at 70 ms
    got = X.classify(list(res.calls))
    assert got["cold_no_instance"] == 1 and got["cold_parallel"] == 1


def test_run_causes_counts_add_up_and_check_the_e1_hashes(design, e1):
    e1_hashes = {(r["policy"], r["seed"]): r["hash"] for r in e1[0]
                 if (r["side"], r["workload"], r["cold_ms"], r["keep_s"], r["variant"])
                 == ("main", "sparse", 300.0, 300.0, "base")}
    out = X.run_causes(design, e1_hashes)
    assert set(out["policies"]) == {"plan_all", "keep_warm"} and out["workload"] == "sparse"
    for p in out["policies"].values():
        m = p["mean"]
        assert m["cold_no_instance"] + m["cold_parallel"] + m["prewarm_wait"] + m["warm"] == \
               pytest.approx(m["calls"])
        assert sum(p["share"].values()) == pytest.approx(1.0)
    wrong = dict(e1_hashes)
    wrong[("plan_all", 0)] = "0" * 64
    with pytest.raises(RuntimeError, match="plan_all seed 0"):
        X.run_causes(design, wrong)


def test_the_cause_table_is_in_the_report_when_given(tmp_path, design, e1, e2):
    write_runs(tmp_path, design, e1, e2)
    e2r, man2 = R2.load_results(tmp_path / "e2")
    e1r, man1 = R2.load_results(tmp_path / "e1")
    _, _, calls = load_run(tmp_path / "e1")
    causes = X.run_causes(design)
    text = R2.render(e2r, man2, e1r, man1, calls, causes)
    assert "cold: a parallel call needed a second instance" in text and "Not computed" not in text


# ---------- guards ----------

def test_cli_refuses_a_non_empty_folder_and_checks_the_freeze_before_reading_traces(tmp_path,
                                                                                    monkeypatch):
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "x").write_text("x")
    with pytest.raises(SystemExit, match="not empty"):
        E2.main(["--synthetic", "--out", str(tmp_path / "full")])

    def refuse():
        raise RuntimeError("frozen inputs differ")

    def must_not_load(*a, **k):
        raise AssertionError("a real trace was loaded before the freeze check")

    monkeypatch.setattr(E1, "check_frozen_inputs", refuse)
    monkeypatch.setattr(E2, "load_traces", must_not_load)
    with pytest.raises(RuntimeError, match="frozen inputs differ"):
        E2.main(["--real", "--out", str(tmp_path / "real")])
    assert not (tmp_path / "real").exists()
