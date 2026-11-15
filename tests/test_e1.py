"""E1 runner, statistics and report. SYNTHETIC traces only: no real test trace is read here.

Statistics are checked on hand-made records whose answers are known (PREREG.md section 9 rules);
the runner is checked on a synthetic corpus with the real task ids and tool names.
"""
import json

import numpy as np
import pytest

from pwarm.analysis.e0 import cluster_of
from pwarm.experiments import e1_analysis as A
from pwarm.experiments import e1_run as R
from pwarm.experiments.e1_report import load_run, render
from pwarm.experiments.synthetic_corpus import make_corpus

# ---------- hand-made records ----------

WORKLOADS = ["steady", "sparse", "bursty"]


def rec(workload, policy, seed, p95, total=100.0, mcp=10.0, side="main", cold=300.0, keep=300.0,
        variant="base", n_calls=100, n_cold=50):
    return {"side": side, "workload": workload, "policy": policy, "cold_ms": cold, "keep_s": keep,
            "variant": variant, "seed": seed, "p95_ms": p95, "total_usd": total, "mcp_usd": mcp,
            "n_calls": n_calls, "n_cold_calls": n_cold}


def two_policies(a_p95, b_p95, a_total=100.0, base_total=100.0, seeds=range(5), workload="steady"):
    """A and B and the all_separate baseline, constant over seeds (a_p95 may be a list)."""
    out = []
    for i, s in enumerate(seeds):
        ap = a_p95[i] if isinstance(a_p95, list) else a_p95
        out += [rec(workload, "A", s, ap, total=a_total), rec(workload, "B", s, b_p95),
                rec(workload, "all_separate", s, 200.0, total=base_total)]
    return A.index_records(out)


def cmp(idx, workload="steady"):
    return A.compare(idx, "main", workload, 300.0, 300.0, "A", "B")


# ---------- win rule ----------

def test_clear_win_needs_ci_below_zero_5_percent_and_guardrail():
    c = cmp(two_policies(90.0, 100.0))
    assert c["mean_d"] == -10.0 and c["d_hi"] == -10.0
    assert c["rel_reduction"] == pytest.approx(0.10)
    assert c["total_ratio"] == 1.0 and c["guardrail_ok"] and c["win"] and c["status"] == "win"


def test_reduction_of_4_9_percent_is_not_a_win_and_5_percent_is():
    assert cmp(two_policies(95.1, 100.0))["status"] == "none"
    assert cmp(two_policies(95.0, 100.0))["status"] == "win"


def test_ci_that_includes_zero_is_not_a_win():
    noisy = [60.0, 140.0, 70.0, 130.0, 100.0]       # mean 100 = B, so d averages 0
    c = cmp(two_policies(noisy, 100.0))
    assert c["d_lo"] < 0 < c["d_hi"] and c["status"] == "none"


def test_guardrail_is_a_point_estimate_of_the_total_cost_ratio_at_most_1_10():
    ok = cmp(two_policies(90.0, 100.0, a_total=110.0))   # exactly 1.10
    bad = cmp(two_policies(90.0, 100.0, a_total=111.0))  # 1.11
    assert ok["guardrail_ok"] and ok["status"] == "win"
    assert not bad["guardrail_ok"] and bad["status"] == "win_but_guardrail" and not bad["win"]


def test_mcp_only_ratio_is_reported_beside_the_total():
    idx = two_policies(90.0, 100.0)
    for r in idx[("main", "steady", "A", 300.0, 300.0, "base")].values():
        r["mcp_usd"] = 25.0                               # baseline MCP cost is 10
    c = cmp(idx)
    assert c["mcp_ratio"] == pytest.approx(2.5) and c["total_ratio"] == 1.0 and c["guardrail_ok"]


def test_significant_loss_needs_ci_above_zero_and_5_percent():
    assert cmp(two_policies(106.0, 100.0))["status"] == "loss"
    assert cmp(two_policies(104.0, 100.0))["status"] == "none"


def test_a_policy_without_a_cost_never_passes_the_guardrail():
    """The oracle's cost is None. It is never in a comparison, and if it were it cannot win."""
    out = []
    for s in range(5):
        out += [rec("steady", "A", s, 50.0, total=None, mcp=None), rec("steady", "B", s, 100.0),
                rec("steady", "all_separate", s, 200.0)]
    c = cmp(A.index_records(out))
    assert c["guardrail_ok"] is False and c["total_ratio"] is None and c["status"] == "win_but_guardrail"


def test_non_inferior_means_upper_end_of_relative_difference_below_5_percent():
    c = cmp(two_policies(101.0, 100.0))      # 1% slower, no spread
    assert c["non_inferior"] and c["cheaper_or_equal"] and c["status"] == "none"
    assert not cmp(two_policies(106.0, 100.0))["non_inferior"]


def test_a_wide_ci_makes_a_slightly_slower_policy_not_non_inferior():
    noisy = [60.0, 140.0, 70.0, 130.0, 111.0]          # mean 102.2: slower, but very uncertain
    c = cmp(two_policies(noisy, 100.0))
    assert c["mean_d"] > 0 and not c["non_inferior"]


def test_cost_ratio_ci_brackets_the_point_estimate_and_is_a_point_when_costs_are_constant():
    c = cmp(two_policies(90.0, 100.0, a_total=105.0))
    assert c["total_lo"] == c["total_hi"] == c["total_ratio"] == pytest.approx(1.05)
    out = []
    for i, s in enumerate(range(6)):
        out += [rec("steady", "A", s, 90.0, total=100.0 + 10 * i), rec("steady", "B", s, 100.0),
                rec("steady", "all_separate", s, 200.0, total=100.0)]
    c = cmp(A.index_records(out))
    assert c["total_lo"] < c["total_ratio"] < c["total_hi"]


# ---------- verdicts ----------

POLICIES = ("all_separate", "plan_all", "all_merged", "plan_score", "history_only")


def design_records(p95, cold_share):
    """p95[workload][policy] and cold_share[workload]; costs equal, so the guardrail always holds."""
    out = []
    for w in WORKLOADS:
        for pol in POLICIES:
            for s in range(5):
                out.append(rec(w, pol, s, p95[w][pol], n_calls=1000,
                               n_cold=int(cold_share[w] * 1000) if pol == "all_separate" else 0))
    return A.index_records(out)


def p95s(plan_all=100.0, plan_score=100.0, all_merged=100.0, history_only=100.0):
    return {"all_separate": 200.0, "plan_all": plan_all, "plan_score": plan_score,
            "all_merged": all_merged, "history_only": history_only}


def test_cold_share_is_cold_calls_over_calls_for_all_separate():
    idx = design_records({w: p95s() for w in WORKLOADS}, {"steady": 0.065, "sparse": 0.5, "bursty": 0.15})
    assert A.cold_share(idx, "main", "steady") == pytest.approx(0.065)


def test_h1_supported_when_it_wins_in_two_of_three_counted_workloads():
    wins = {"steady": p95s(plan_all=100.0), "sparse": p95s(plan_all=100.0),
            "bursty": p95s(plan_all=190.0)}   # bursty: 5% of 200 is 10, 190 is exactly 5% less
    idx = design_records(wins, {w: 0.5 for w in WORKLOADS})
    v = A.verdicts(idx, "main", WORKLOADS)
    assert v["H1"]["status"] == "supported" and v["H1"]["n_supported"] == 3


def test_h1_not_supported_with_one_win_only():
    p = {"steady": p95s(plan_all=100.0), "sparse": p95s(plan_all=199.0),
         "bursty": p95s(plan_all=199.0)}
    v = A.verdicts(design_records(p, {w: 0.5 for w in WORKLOADS}), "main", WORKLOADS)
    assert v["H1"]["status"] == "not supported" and v["H1"]["n_supported"] == 1


def test_a_workload_below_5_percent_cold_share_does_not_count():
    """steady wins but has 4% cold share: it does not count, so one counted win of two is not enough
    for the rule 'at least 2 counted workloads'."""
    p = {"steady": p95s(plan_all=100.0), "sparse": p95s(plan_all=100.0),
         "bursty": p95s(plan_all=199.0)}
    cs = {"steady": 0.04, "sparse": 0.5, "bursty": 0.5}
    v = A.verdicts(design_records(p, cs), "main", WORKLOADS)
    assert v["counted"] == {"steady": False, "sparse": True, "bursty": True}
    assert v["H1"]["n_counted"] == 2 and v["H1"]["n_supported"] == 1
    assert v["H1"]["status"] == "not supported"


def test_fewer_than_two_counted_workloads_is_not_testable():
    cs = {"steady": 0.04, "sparse": 0.5, "bursty": 0.01}
    v = A.verdicts(design_records({w: p95s(plan_all=100.0) for w in WORKLOADS}, cs), "main",
                   WORKLOADS)
    assert v["H1"]["status"] == "not testable" and v["H3"]["status"] == "not testable"


def test_h3_needs_a_win_over_both_plan_all_and_history_only():
    good = {w: p95s(plan_all=150.0, history_only=150.0, plan_score=100.0) for w in WORKLOADS}
    only_one = {w: p95s(plan_all=150.0, history_only=100.0, plan_score=100.0) for w in WORKLOADS}
    cs = {w: 0.5 for w in WORKLOADS}
    assert A.verdicts(design_records(good, cs), "main", WORKLOADS)["H3"]["status"] == "supported"
    assert (A.verdicts(design_records(only_one, cs), "main", WORKLOADS)["H3"]["status"]
            == "not supported")


def test_h2_matches_when_non_inferior_and_not_costlier():
    p = {w: p95s(plan_score=101.0, all_merged=100.0) for w in WORKLOADS}   # 1% slower, same cost
    v = A.verdicts(design_records(p, {w: 0.5 for w in WORKLOADS}), "main", WORKLOADS)
    assert v["H2"]["status"] == "supported"
    worse = {w: p95s(plan_score=110.0, all_merged=100.0) for w in WORKLOADS}  # 10% slower
    v = A.verdicts(design_records(worse, {w: 0.5 for w in WORKLOADS}), "main", WORKLOADS)
    assert v["H2"]["status"] == "not supported"


def test_cold_share_of_exactly_5_percent_counts():
    cs = {"steady": 0.05, "sparse": 0.05, "bursty": 0.049}
    v = A.verdicts(design_records({w: p95s() for w in WORKLOADS}, cs), "main", WORKLOADS)
    assert v["counted"] == {"steady": True, "sparse": True, "bursty": False}


def test_h2_matches_needs_a_total_cost_no_higher_than_all_merged():
    idx = design_records({w: p95s(plan_score=101.0, all_merged=100.0) for w in WORKLOADS},
                         {w: 0.5 for w in WORKLOADS})

    def set_cost(policy, total):
        for key, runs in idx.items():
            if key[2] == policy:
                for r in runs.values():
                    r["total_usd"] = total

    set_cost("plan_score", 120.0)                       # costlier than all_merged (100)
    assert A.verdicts(idx, "main", WORKLOADS)["H2"]["status"] == "not supported"
    set_cost("all_merged", 130.0)                       # now cheaper than all_merged (above 1.10)
    assert A.verdicts(idx, "main", WORKLOADS)["H2"]["status"] == "supported"


def test_cell_map_has_one_comparison_per_cell():
    out = []
    for c in (100.0, 300.0):
        for k in (60.0, 300.0):
            for s in range(5):
                for pol, p in (("A", 90.0), ("B", 100.0), ("all_separate", 200.0)):
                    out.append(rec("steady", pol, s, p, cold=c, keep=k))
    m = A.cell_map(A.index_records(out), "main", "steady", "A", "B", (100.0, 300.0), (60.0, 300.0))
    assert sorted(m) == [(100.0, 60.0), (100.0, 300.0), (300.0, 60.0), (300.0, 300.0)]
    assert all(x["status"] == "win" for x in m.values())


# ---------- task-level bootstrap ----------

def test_weighted_percentile_equals_percentile_of_the_repeated_sample():
    rng = np.random.default_rng(1)
    for _ in range(50):
        lat = np.sort(rng.uniform(0, 1000, size=int(rng.integers(1, 40))))
        w = rng.integers(0, 4, size=len(lat))
        if w.sum() == 0:
            continue
        got = A.weighted_p95(lat, np.cumsum(w))
        assert got == pytest.approx(np.percentile(np.repeat(lat, w), 95, method="linear"))


def test_resample_of_ones_gives_the_plain_p95():
    lat = np.array([5.0, 1.0, 9.0, 3.0, 7.0, 2.0])
    task = np.array([0, 1, 0, 1, 0, 1])
    got = A.resampled_p95(lat, task, np.array([[1, 1]]))
    assert got[0] == pytest.approx(np.percentile(lat, 95, method="linear"))


def test_resample_weights_repeat_a_tasks_calls():
    lat = np.array([1.0, 1.0, 100.0, 100.0])
    task = np.array([0, 0, 1, 1])
    # task 0 drawn 3 times, task 1 never: only latency 1 remains
    assert A.resampled_p95(lat, task, np.array([[3, 0]]))[0] == 1.0
    assert A.resampled_p95(lat, task, np.array([[0, 2]]))[0] == 100.0


def test_task_resamples_count_the_draws_and_are_reproducible():
    c = A.task_resamples(12, n_resamples=200)
    assert c.shape == (200, 12) and (c.sum(axis=1) == 12).all()
    assert (A.task_resamples(12, n_resamples=200) == c).all()


def test_task_bootstrap_of_identical_policies_is_zero_and_of_a_faster_one_is_negative():
    rng = np.random.default_rng(0)
    lat = rng.uniform(50, 500, size=600)
    task = np.tile(np.arange(12), 50)
    counts = A.task_resamples(12, n_resamples=500)
    same = A.task_bootstrap((lat, task), (lat, task), counts)
    assert same["d_lo"] == same["d_hi"] == 0.0 and not same["robust_win"]
    half = A.task_bootstrap((lat * 0.5, task), (lat, task), counts)
    assert half["d_hi"] < 0 and half["robust_win"]
    assert half["rel_lo"] == pytest.approx(0.5) and half["rel_hi"] == pytest.approx(0.5)


def test_task_bootstrap_is_wider_when_one_task_carries_the_difference():
    """A is faster only on task 0. Resamples that leave task 0 out show no gain, so the task-level
    CI reaches zero while the same pooled data would look clear-cut over seeds."""
    n = 12 * 40
    task = np.tile(np.arange(12), 40)
    base = np.full(n, 100.0)
    fast = np.where(task == 0, 10.0, 100.0)
    out = A.task_bootstrap((fast, task), (base, task), A.task_resamples(12, n_resamples=2000))
    assert out["d_hi"] == 0.0 and not out["robust_win"]


def test_per_task_p95_hand_case():
    lat = np.array([10.0, 20.0, 30.0, 100.0, 200.0])
    task = np.array([0, 0, 0, 1, 1])
    got = A.per_task_p95((lat, task), 3)
    assert got[0] == pytest.approx(np.percentile([10, 20, 30], 95))
    assert got[1] == pytest.approx(np.percentile([100, 200], 95))
    assert np.isnan(got[2])


# ---------- runner on the synthetic corpus ----------

SEEDS, N_TASKS, COLDS, KEEPS = range(2), 10, (100.0, 300.0), (300.0,)


@pytest.fixture(scope="module")
def corpus():
    return make_corpus()


@pytest.fixture(scope="module")
def design(corpus):
    traces, split = corpus
    return R.design_from(traces, split, seeds=SEEDS, n_tasks=N_TASKS, colds=COLDS, keeps=KEEPS)


@pytest.fixture(scope="module")
def run(design):
    return R.run_design(design, workers=1)


def test_sides_fit_and_replay_on_different_tasks_and_swapped_exchanges_them(design):
    main, swapped, sonnet = design.sides["main"], design.sides["swapped"], design.sides["sonnet"]
    fit = {cluster_of(t.task_id) for t in main.fit}
    replay = {cluster_of(t.task_id) for t in main.replay}
    assert len(fit) == len(replay) == 12 and fit.isdisjoint(replay)
    assert {cluster_of(t.task_id) for t in swapped.fit} == replay
    assert {cluster_of(t.task_id) for t in swapped.replay} == fit
    assert all("haiku" in t.model_id for s in (main, swapped) for t in s.fit + s.replay)
    assert all("sonnet" in t.model_id for t in sonnet.fit + sonnet.replay)


def test_number_of_runs_matches_the_design(run):
    records, _ = run
    per_chunk_main = 8 * len(COLDS) * len(KEEPS) + 4 * len(R.SENS_POLICIES)
    expect = 3 * len(SEEDS) * (per_chunk_main + 8 * len(COLDS) * len(KEEPS) + 8)
    assert len(records) == expect
    assert {r["side"] for r in records} == {"main", "swapped", "sonnet"}
    assert {r["variant"] for r in records if r["side"] != "main"} == {"base"}
    assert {(r["cold_ms"], r["keep_s"]) for r in records if r["side"] == "sonnet"} == {R.HEADLINE}


def test_the_oracle_has_no_cost_and_everything_else_has_one(run):
    for r in run[0]:
        assert (r["total_usd"] is None) == (r["policy"] == "oracle")
        assert (r["mcp_usd"] is None) == (r["policy"] == "oracle")


def test_every_policy_replays_the_same_arrivals(run):
    """Paired design: for one (side, workload, seed) the number of calls is the same for all policies."""
    seen = {}
    for r in run[0]:
        seen.setdefault((r["side"], r["workload"], r["seed"]), set()).add(r["n_calls"])
    assert all(len(v) == 1 for v in seen.values())


def test_plan_score_does_nothing_at_a_100_ms_cold_start(run):
    """The known consequence stated in PREREG section 11, seen in the runner's output."""
    idx = A.index_records(run[0])
    for w in WORKLOADS:
        for s in SEEDS:
            ps = idx[("main", w, "plan_score", 100.0, 300.0, "base")][s]
            base = idx[("main", w, "all_separate", 100.0, 300.0, "base")][s]
            assert ps["prewarms"] == 0 and ps["p95_ms"] == base["p95_ms"]


def test_oracle_is_never_slower_than_all_separate(run):
    idx = A.index_records(run[0])
    for key, runs in idx.items():
        if key[2] == "oracle":
            base = idx[(*key[:2], "all_separate", *key[3:])]
            assert all(runs[s]["p95_ms"] <= base[s]["p95_ms"] for s in runs)


def test_a_rerun_gives_identical_hashes(design, run):
    again, _ = R.run_design(design, workers=1)
    assert R.results_hash(again) == R.results_hash(run[0])
    assert [r["hash"] for r in again] == [r["hash"] for r in run[0]]


def test_two_worker_processes_give_the_same_results_as_one(design, run):
    parallel, calls = R.run_design(design, workers=2)
    assert R.results_hash(parallel) == R.results_hash(run[0])
    assert sorted(calls) == sorted(run[1])


def test_per_call_data_is_kept_for_the_main_headline_cell_only(design, run):
    _, calls = run
    assert len(calls) == 3 * 8 * len(SEEDS)
    pool = len(design.sides["main"].replay)
    for lat, idx in calls.values():
        assert len(lat) == len(idx) and idx.max(initial=0) < pool and (lat > 0).all()


def test_report_is_labelled_and_never_prints_an_oracle_cost(tmp_path, design, run):
    records, calls = run
    R.write_outputs(tmp_path / "e1", design, records, calls, "synthetic", {})
    recs, man, c = load_run(tmp_path / "e1")
    assert man["label"] == "EMULATED" and man["n_runs"] == len(records)
    assert json.loads((tmp_path / "e1" / "manifest.json").read_text())["results_hash"]
    text = render(recs, man, c)
    assert "EMULATED" in text and "SYNTHETIC RUN" in text and "guidance, not a rule" in text
    for heading in ("Verdicts", "Primary comparisons", "Map over the grid", "swapped", "sonnet",
                    "Sensitivity", "Per-task breakdown", "d [task CI]", "MCP cost ratio"):
        assert heading in text
    oracle_rows = [ln for ln in text.splitlines() if ln.startswith("| oracle")]
    assert len(oracle_rows) == 1 and "$" not in oracle_rows[0]  # only its p95 row, no cost
    assert all("$" not in ln for ln in text.splitlines() if "oracle" in ln)


def test_results_files_round_trip(tmp_path, design, run):
    records, calls = run
    R.write_outputs(tmp_path / "e1", design, records, calls, "synthetic", {})
    recs, _, c = load_run(tmp_path / "e1")
    assert recs == json.loads(json.dumps(records))
    some = next(iter(calls))
    assert (c[(some[0], some[1])][some[2]]["lat"] == calls[some][0]).all()


# ---------- guards ----------

def test_cli_needs_a_mode_and_refuses_a_non_empty_output_folder(tmp_path):
    with pytest.raises(SystemExit):
        R.main(["--out", str(tmp_path / "x")])
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "old.txt").write_text("old")
    with pytest.raises(SystemExit, match="not empty"):
        R.main(["--synthetic", "--out", str(tmp_path / "full")])


def test_real_mode_checks_the_frozen_inputs_before_it_reads_any_trace(tmp_path, monkeypatch):
    def refuse():
        raise RuntimeError("frozen inputs differ")

    def must_not_load(*a, **k):
        raise AssertionError("a real trace was loaded before the freeze check")

    monkeypatch.setattr(R, "check_frozen_inputs", refuse)
    monkeypatch.setattr(R, "load_traces", must_not_load)
    with pytest.raises(RuntimeError, match="frozen inputs differ"):
        R.main(["--real", "--out", str(tmp_path / "real")])
    assert not (tmp_path / "real").exists()


def test_freeze_check_fails_if_the_split_hash_differs(monkeypatch):
    monkeypatch.setattr(R, "file_sha256", lambda path: "0" * 64)
    with pytest.raises(RuntimeError):
        R.check_frozen_inputs()


def test_the_split_hash_is_read_from_prereg():
    text = "- ... its SHA-256 (of the file) is `" + "ab" * 32 + "` (written by x)."
    assert R.prereg_split_hash(text) == "ab" * 32
    with pytest.raises(ValueError):
        R.prereg_split_hash("no hash here")


# ---------- sanity checks at the top of the report ----------

def sanity_records():
    """Tiny hand-made records: oracle, plan_all and all_separate, two seeds, one cell."""
    out = []
    for s in range(2):
        for pol, p95 in (("oracle", 50.0), ("plan_all", 80.0), ("all_separate", 100.0)):
            r = rec("steady", pol, s, p95, n_calls=1000, n_cold=65 if pol == "all_separate" else 0)
            r["arrivals_hash"] = f"h{s}"
            out.append(r)
    return out


def test_sanity_checks_pass_on_consistent_records():
    from pwarm.experiments.e1_report import sanity_checks
    checks = sanity_checks(sanity_records(), {"mode": "synthetic", "workloads": ["steady"]}, "")
    assert [c["ok"] for c in checks] == [True, True, True]


def test_sanity_check_fails_when_the_oracle_is_slower_than_another_policy():
    from pwarm.experiments.e1_report import sanity_checks
    recs = sanity_records()
    recs[0]["p95_ms"] = 90.0                          # oracle 90 > plan_all 80 in seed 0
    checks = sanity_checks(recs, {"mode": "synthetic", "workloads": ["steady"]}, "")
    assert [c["ok"] for c in checks] == [True, False, True]


def test_sanity_check_fails_when_arrivals_differ_between_policies():
    from pwarm.experiments.e1_report import sanity_checks
    recs = sanity_records()
    recs[1]["arrivals_hash"] = "other"
    checks = sanity_checks(recs, {"mode": "synthetic", "workloads": ["steady"]}, "")
    assert [c["ok"] for c in checks] == [True, True, False]


FROZEN_TABLE = """| Workload | keep-alive 60 s | 300 s (headline) | 900 s |
| steady | 35.4% | **6.5%** (4.7 to 8.3) | 2.3% |
"""


def test_cold_share_check_compares_with_the_frozen_table_in_real_mode():
    from pwarm.experiments.e1_report import sanity_checks
    recs = []
    for keep, share in ((60.0, 354), (300.0, 65), (900.0, 23)):
        for s in range(2):
            r = rec("steady", "all_separate", s, 100.0, keep=keep, n_calls=1000, n_cold=share)
            r["arrivals_hash"] = "h"
            recs.append(r)
    man = {"mode": "real", "workloads": ["steady"]}
    # mean 6.5, min 6.5, max 6.5 here, but the frozen row says 4.7 to 8.3: must fail on min and max
    checks = sanity_checks(recs, man, FROZEN_TABLE)
    assert checks[0]["ok"] is False and "min" in checks[0]["detail"] and "max" in checks[0]["detail"]
    ok_table = FROZEN_TABLE.replace("(4.7 to 8.3)", "(6.5 to 6.5)")
    assert sanity_checks(recs, man, ok_table)[0]["ok"] is True


def test_the_frozen_prereg_table_is_parsed():
    from pwarm.experiments.e1_report import PREREG_PATH, PREREG_ROW
    rows = {m[1]: m.groups()[1:] for m in PREREG_ROW.finditer(PREREG_PATH.read_text(encoding="utf-8"))}
    assert rows == {"steady": ("35.4", "6.5", "4.7", "8.3", "2.3"),
                    "sparse": ("70.9", "63.9", "57.8", "70.0", "49.6"),
                    "bursty": ("26.3", "15.1", "7.4", "23.2", "4.4")}


def test_report_cli_writes_nothing_when_a_check_fails(tmp_path, design, run):
    from pwarm.experiments import e1_report
    records, calls = run
    bad = [dict(r) for r in records]
    for r in bad:
        if r["policy"] == "oracle":
            r["p95_ms"] += 1e6
    R.write_outputs(tmp_path / "e1", design, bad, calls, "synthetic", {})
    with pytest.raises(SystemExit, match="SANITY CHECK FAILED"):
        e1_report.main([str(tmp_path / "e1"), "--out", str(tmp_path / "report.md")])
    assert not (tmp_path / "report.md").exists()


def test_every_run_record_carries_the_arrivals_hash_and_the_report_shows_the_checks(tmp_path,
                                                                                     design, run):
    records, calls = run
    assert all(len(r["arrivals_hash"]) == 64 for r in records)
    R.write_outputs(tmp_path / "e1", design, records, calls, "synthetic", {})
    recs, man, c = load_run(tmp_path / "e1")
    text = render(recs, man, c)
    assert text.index("Sanity checks") < text.index("Verdicts")
    assert text.count("PASS") >= 3 and "FAIL" not in text
