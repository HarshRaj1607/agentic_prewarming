"""The prereg-v2 design of the E1 runner (`--synthetic-fresh`). SYNTHETIC traces only; the fresh
tasks do not exist yet and no real trace is read here."""
import json
from types import SimpleNamespace

import pytest

from pwarm.analysis.e0 import cluster_of
from pwarm.experiments import e1_analysis as A
from pwarm.experiments import e1_run as R
from pwarm.experiments import exploratory_causes as X
from pwarm.experiments.e1_report import load_run, render
from pwarm.experiments.synthetic_corpus import make_corpus, make_fresh_corpus
from pwarm.policies.registry import V2_POLICY_NAMES

SEEDS, N_TASKS, COLDS, KEEPS = range(2), 8, (100.0, 300.0), (300.0,)
WORKLOADS = ["steady", "sparse", "bursty"]


@pytest.fixture(scope="module")
def corpora():
    return make_corpus()[0], make_fresh_corpus()


@pytest.fixture(scope="module")
def design(corpora):
    v1, fresh = corpora
    return R.design_fresh(v1, fresh, seeds=SEEDS, n_tasks=N_TASKS, colds=COLDS, keeps=KEEPS)


@pytest.fixture(scope="module")
def run(design):
    return R.run_design(design, workers=1)


# ---------- the design ----------

def test_fresh_ids_never_collide_with_v1_ids(corpora):
    v1, fresh = corpora
    ids_v1 = {cluster_of(t.task_id) for t in v1}
    ids_fresh = {cluster_of(t.task_id) for t in fresh}
    assert len(ids_fresh) == 24 and ids_v1.isdisjoint(ids_fresh)
    assert "logs-9" in ids_fresh and "research-16" in ids_fresh
    assert not ({t.task_id for t in v1} & {t.task_id for t in fresh})


def test_fit_is_every_v1_task_and_replay_is_only_fresh_tasks(design, corpora):
    v1, fresh = corpora
    assert set(design.sides) == {"main", "sonnet"}          # no swapped side in v2
    main = design.sides["main"]
    assert {t.task_id for t in main.fit} == {t.task_id for t in v1 if "haiku" in t.model_id}
    assert {t.task_id for t in main.replay} == {t.task_id for t in fresh if "haiku" in t.model_id}
    assert {cluster_of(t.task_id) for t in main.fit}.isdisjoint(
        {cluster_of(t.task_id) for t in main.replay})
    sonnet = design.sides["sonnet"]
    assert all("sonnet" in t.model_id for t in sonnet.fit + sonnet.replay)
    assert len({cluster_of(t.task_id) for t in main.fit}) == 24


def test_the_design_has_eleven_policies_and_seven_sensitivity_policies(design):
    assert design.version == "v2" and design.policies == V2_POLICY_NAMES
    assert {"plan_width", "specbox_style_tool", "specbox_style_server"} <= set(design.policies)
    assert len(design.policies) == 11
    assert not {"specbox_style_tool", "specbox_style_server"} & set(design.sens_policies)
    assert set(design.sens_policies) == {"all_separate", "plan_all", "plan_score", "all_merged",
                                         "history_only", "plan_width", "keep_warm"}


def test_the_v1_design_is_untouched(corpora):
    traces, split = make_corpus()
    d1 = R.design_from(traces, split, seeds=range(1), n_tasks=5, colds=(300.0,), keeps=(300.0,))
    assert d1.version == "v1" and d1.sens_policies == R.SENS_POLICIES
    assert "plan_width" not in d1.policies and set(d1.sides) == {"main", "swapped", "sonnet"}


# ---------- the run ----------

def test_number_of_runs(run):
    records, _ = run
    cells = len(COLDS) * len(KEEPS)
    main = 11 * cells + 4 * 7
    expect = 3 * len(SEEDS) * (main + 11)             # main side + sonnet headline only
    assert len(records) == expect
    assert {r["side"] for r in records} == {"main", "sonnet"}
    assert {r["policy"] for r in records} >= {"plan_width", "keep_warm", "oracle"}


def test_policies_are_fitted_on_v1_traces_only(design, corpora):
    """Whatever the fresh traces contain, the fit set is the v1 corpus: the fresh task ids are not
    in it."""
    _, fresh = corpora
    fresh_ids = {cluster_of(t.task_id) for t in fresh}
    for side in design.sides.values():
        assert not ({cluster_of(t.task_id) for t in side.fit} & fresh_ids)


def test_all_policies_see_identical_arrivals_and_the_oracle_has_no_cost(run):
    seen: dict = {}
    for r in run[0]:
        seen.setdefault((r["side"], r["workload"], r["seed"]), set()).add(r["arrivals_hash"])
        assert (r["total_usd"] is None) == (r["policy"] == "oracle")
    assert all(len(v) == 1 for v in seen.values())


def test_plan_width_equals_plan_all_when_no_function_repeats_in_a_plan(run):
    """Sanity of the policy inside the runner: it never has fewer prewarms than plan_all."""
    by = {(r["side"], r["workload"], r["policy"], r["cold_ms"], r["variant"], r["seed"]): r
          for r in run[0]}
    for (side, w, pol, cold, var, seed), r in by.items():
        if pol == "plan_width":
            assert r["prewarms"] >= by[(side, w, "plan_all", cold, var, seed)]["prewarms"]


def test_a_rerun_and_two_workers_give_the_same_hashes(design, run):
    again, _ = R.run_design(design, workers=1)
    assert R.results_hash(again) == R.results_hash(run[0])
    parallel, _ = R.run_design(design, workers=2)
    assert R.results_hash(parallel) == R.results_hash(run[0])


def test_v1_policies_give_the_same_runs_in_the_v2_design_as_in_the_v1_design(corpora):
    """Same replay pool, same fit set, same seeds: adding plan_width changes no other policy."""
    v1, fresh = corpora
    d2 = R.design_fresh(v1, fresh, seeds=range(1), n_tasks=6, colds=(300.0,), keeps=(300.0,))
    import dataclasses
    d_old = dataclasses.replace(d2, policies=R.POLICY_NAMES, sens_policies=R.SENS_POLICIES,
                                version="v1")
    new, _ = R.run_chunk(("main", "sparse", 0), d2)
    old, _ = R.run_chunk(("main", "sparse", 0), d_old)
    new_hash = {(r["policy"], r["variant"]): r["hash"] for r in new}
    for r in old:
        assert new_hash[(r["policy"], r["variant"])] == r["hash"]


# ---------- the freeze check for v2 ----------

class FakeGit:
    """Replaces subprocess.run: one result per command, chosen by its arguments."""

    def __init__(self, tag_ok=True, changed=""):
        self.tag_ok, self.changed = tag_ok, changed

    def __call__(self, args, **kw):
        if "rev-parse" in args and any("prereg-v2" in a for a in args):
            return SimpleNamespace(returncode=0 if self.tag_ok else 1, stdout="abc123\n")
        if "diff" in args:
            return SimpleNamespace(returncode=0, stdout=self.changed)
        return SimpleNamespace(returncode=0, stdout="def456\n")


def set_ok_hashes(monkeypatch):
    monkeypatch.setattr(R, "file_sha256", lambda path: "a" * 64)
    monkeypatch.setattr(R, "fresh_traces_hash", lambda folder=None: "b" * 64)
    monkeypatch.setattr(R, "labelled_hash",
                        lambda text, label: "a" * 64 if "Task" in label else "b" * 64)
    monkeypatch.setattr(R, "check_frozen_inputs", lambda: {"prereg_commit": "v1"})


def test_freeze_check_v2_passes_when_everything_matches(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit())
    set_ok_hashes(monkeypatch)
    assert R.check_frozen_inputs_v2()["prereg_v2_commit"] == "abc123"


def test_freeze_check_v2_refuses_without_the_tag(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit(tag_ok=False))
    set_ok_hashes(monkeypatch)
    with pytest.raises(RuntimeError, match="prereg-v2 does not exist"):
        R.check_frozen_inputs_v2()


def test_freeze_check_v2_refuses_changed_frozen_files(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit(changed="PREREG_v2.md\n"))
    set_ok_hashes(monkeypatch)
    with pytest.raises(RuntimeError, match="changed since prereg-v2"):
        R.check_frozen_inputs_v2()


def test_freeze_check_v2_refuses_a_different_task_list_or_trace_files(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit())
    set_ok_hashes(monkeypatch)
    monkeypatch.setattr(R, "file_sha256", lambda path: "c" * 64)
    with pytest.raises(RuntimeError, match="fresh_tasks.yaml"):
        R.check_frozen_inputs_v2()
    set_ok_hashes(monkeypatch)
    monkeypatch.setattr(R, "fresh_traces_hash", lambda folder=None: "c" * 64)
    with pytest.raises(RuntimeError, match="traces/fresh"):
        R.check_frozen_inputs_v2()


def test_a_todo_in_prereg_v2_is_refused_not_ignored():
    text = "Task list SHA-256 (of the file): `TODO (filled when ...)`\n"
    with pytest.raises(ValueError, match="Task list SHA-256"):
        R.labelled_hash(text, "Task list SHA-256")
    assert R.labelled_hash(f"Task list SHA-256 x `{'ab' * 32}` y", "Task list SHA-256") == "ab" * 32


def test_the_trace_hash_depends_on_names_and_bytes_and_ignores_other_files(tmp_path):
    (tmp_path / "a.jsonl").write_text("one\n")
    (tmp_path / "b.jsonl").write_text("two\n")
    (tmp_path / "notes.txt").write_text("ignored")
    h = R.fresh_traces_hash(tmp_path)
    assert h == R.fresh_traces_hash(tmp_path)
    (tmp_path / "notes.txt").write_text("still ignored")
    assert R.fresh_traces_hash(tmp_path) == h
    (tmp_path / "b.jsonl").write_text("twO\n")
    assert R.fresh_traces_hash(tmp_path) != h
    with pytest.raises(RuntimeError):
        R.fresh_traces_hash(tmp_path / "nothing")


# ---------- the command line ----------

def test_real_fresh_checks_the_freeze_before_reading_any_trace(tmp_path, monkeypatch):
    def refuse():
        raise RuntimeError("no tag")

    def must_not_load(*a, **k):
        raise AssertionError("a trace was loaded before the freeze check")

    monkeypatch.setattr(R, "check_frozen_inputs_v2", refuse)
    monkeypatch.setattr(R, "load_traces", must_not_load)
    with pytest.raises(RuntimeError, match="no tag"):
        R.main(["--real-fresh", "--out", str(tmp_path / "out")])
    assert not (tmp_path / "out").exists()


def test_the_modes_are_exclusive_and_out_is_needed(tmp_path):
    with pytest.raises(SystemExit):
        R.main(["--real-fresh", "--synthetic-fresh", "--out", str(tmp_path / "x")])
    with pytest.raises(SystemExit, match="--out"):
        R.main(["--synthetic-fresh"])
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "x").write_text("x")
    with pytest.raises(SystemExit, match="not empty"):
        R.main(["--synthetic-fresh", "--out", str(tmp_path / "full")])


def test_hash_fresh_prints_the_hash_and_stops(tmp_path, monkeypatch, capsys):
    (tmp_path / "t.jsonl").write_text("x\n")
    monkeypatch.setattr(R, "FRESH_TRACES", tmp_path)
    monkeypatch.setattr(R, "fresh_traces_hash", lambda folder=tmp_path: R.hashlib.sha256(b"x").hexdigest())
    R.main(["--hash-fresh"])
    assert capsys.readouterr().out.strip() == R.hashlib.sha256(b"x").hexdigest()


def test_synthetic_fresh_end_to_end_writes_results_manifest_causes_and_a_v2_report(tmp_path,
                                                                                   monkeypatch):
    orig = R.design_fresh
    monkeypatch.setattr(R, "design_fresh", lambda *a, **k: orig(*a, colds=(300.0,), keeps=(300.0,),
                                                                **k))
    out = tmp_path / "e1v2"
    R.main(["--synthetic-fresh", "--out", str(out), "--seeds", "2", "--tasks", "8"])
    man = json.loads((out / "manifest.json").read_text())
    assert man["design"] == "v2" and man["mode"] == "synthetic" and man["label"] == "EMULATED"
    causes = json.loads((out / "causes.json").read_text())
    assert set(causes["workloads"]) == set(WORKLOADS)
    for per in causes["workloads"].values():
        assert set(per) == {"plan_width", "plan_all", "keep_warm"}
    records, man2, calls = load_run(out)
    text = render(records, man2, calls, "", causes)
    for part in ("E1-v2 report", "prereg-v2", "SYNTHETIC RUN", "H4", "H5", "R1", "R2", "R3",
                 "plan_width vs plan_all", "plan_width vs keep_warm", "p95 with cold-call share",
                 "within 2 points of 5%", "Cost of the extra instances", "Why calls were not warm",
                 "Sanity checks", "Per-task breakdown", "MCP cost ratio"):
        assert part in text, part
    assert "swapped" not in text.lower() and "FAIL" not in text
    assert text.count("PASS") >= 3
    assert [ln for ln in text.splitlines() if ln.startswith("| oracle")] and "$" not in text


def test_the_v1_report_is_unchanged_by_the_v2_additions(run, design):
    """A v1-design manifest renders the v1 sections only."""
    traces, split = make_corpus()
    d1 = R.design_from(traces, split, seeds=range(2), n_tasks=6, colds=(300.0,), keeps=(300.0,))
    records, calls = R.run_design(d1, 1)
    man = R.manifest(d1, records, "synthetic", {})
    text = render(records, man, {k: {"lat": v[0], "pool": v[1]} for k, v in {}.items()} or
                  _calls(calls))
    assert "E1 report" in text and "E1-v2" not in text and "plan_width" not in text
    assert "H1" in text and "H4" not in text


def _calls(calls):
    out: dict = {}
    for (w, p, s), (lat, pool) in calls.items():
        out.setdefault((w, p), {}).setdefault(s, {})["lat"] = lat
        out[(w, p)][s]["pool"] = pool
    return out


# ---------- statistics for the new hypotheses ----------

def rec(workload, policy, seed, p95, total=100.0, mcp=10.0, n_cold=50):
    return {"side": "main", "workload": workload, "policy": policy, "cold_ms": 300.0,
            "keep_s": 300.0, "variant": "base", "seed": seed, "p95_ms": p95, "total_usd": total,
            "mcp_usd": mcp, "n_calls": 1000, "n_cold_calls": n_cold}


def v2_idx(width, plan_all=200.0, keep=200.0, cold_share_ok=True):
    out = []
    for w in WORKLOADS:
        for s in range(5):
            for pol, p in (("plan_width", width[w]), ("plan_all", plan_all), ("keep_warm", keep),
                           ("all_separate", 300.0), ("all_merged", 250.0),
                           ("plan_score", 200.0), ("history_only", 250.0)):
                out.append(rec(w, pol, s, p, n_cold=(50 if cold_share_ok else 10)
                               if pol == "all_separate" else 0))
    return A.index_records(out)


def test_h4_and_h5_are_supported_when_plan_width_wins_in_two_counted_workloads():
    idx = v2_idx({"steady": 100.0, "sparse": 100.0, "bursty": 199.0})
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert set(v) >= {"H4", "H5", "R1", "R2", "R3"}
    assert v["H4"]["status"] == "supported" and v["H4"]["n_supported"] == 2
    assert v["H5"]["status"] == "supported"
    assert v["R1"]["per_workload"]["steady"]["comparisons"][0]["a"] == "plan_all"


def test_h5_is_not_supported_when_plan_width_only_ties_keep_warm():
    idx = v2_idx({w: 200.0 for w in WORKLOADS})
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert v["H4"]["status"] == "not supported" and v["H5"]["status"] == "not supported"


def test_h4_is_not_testable_when_fewer_than_two_workloads_count():
    idx = v2_idx({w: 100.0 for w in WORKLOADS}, cold_share_ok=False)
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert v["H4"]["status"] == "not testable" and v["R3"]["status"] == "not testable"


def test_h4_needs_the_cost_guardrail():
    idx = v2_idx({w: 100.0 for w in WORKLOADS})
    for runs in (idx[("main", w, "plan_width", 300.0, 300.0, "base")] for w in WORKLOADS):
        for r in runs.values():
            r["total_usd"] = 120.0                        # 1.20 of all_separate's total
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert v["H4"]["status"] == "not supported"


def test_v1_hypotheses_default_is_unchanged():
    idx = v2_idx({w: 100.0 for w in WORKLOADS})
    v = A.verdicts(idx, "main", WORKLOADS)
    assert set(v) >= {"H1", "H2", "H3"} and "H4" not in v
    assert A.PRIMARY_V2[:4] == A.PRIMARY and A.PRIMARY_V2[4:] == (("plan_width", "plan_all"),
                                                                  ("plan_width", "keep_warm"))


# ---------- the cause breakdown for v2 ----------

def test_causes_v2_adds_up_and_checks_every_replay_hash(design, run):
    records, _ = run
    out = X.run_causes_v2(design, records)
    assert set(out["workloads"]) == set(WORKLOADS)
    for per in out["workloads"].values():
        for p in per.values():
            m = p["mean"]
            assert (m["cold_no_instance"] + m["cold_parallel"] + m["prewarm_wait"] + m["warm"]
                    == pytest.approx(m["calls"]))
    bad = [dict(r) for r in records]
    for r in bad:
        if r["policy"] == "plan_width" and r["workload"] == "sparse" and r["seed"] == 1:
            r["hash"] = "0" * 64
    with pytest.raises(RuntimeError, match="plan_width seed 1"):
        X.run_causes_v2(design, bad)


def test_the_trace_hash_depends_on_file_names_too(tmp_path):
    (tmp_path / "a.jsonl").write_text("one\n")
    h = R.fresh_traces_hash(tmp_path)
    (tmp_path / "a.jsonl").rename(tmp_path / "z.jsonl")
    assert R.fresh_traces_hash(tmp_path) != h


def test_h4_compares_with_plan_all_and_h5_with_keep_warm_not_the_other_way_round():
    # plan_width 150: beats keep_warm (300) but not plan_all (100)
    idx = v2_idx({w: 150.0 for w in WORKLOADS}, plan_all=100.0, keep=300.0)
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert v["H5"]["status"] == "supported" and v["H4"]["status"] == "not supported"
    # the other way round
    idx = v2_idx({w: 150.0 for w in WORKLOADS}, plan_all=300.0, keep=100.0)
    v = A.verdicts(idx, "main", WORKLOADS, A.HYPOTHESES_V2)
    assert v["H4"]["status"] == "supported" and v["H5"]["status"] == "not supported"


def test_the_trace_hash_is_the_same_with_crlf_or_lf_line_endings(tmp_path):
    lf, crlf = tmp_path / "lf", tmp_path / "crlf"
    lf.mkdir()
    crlf.mkdir()
    (lf / "a.jsonl").write_bytes(b"one\ntwo\n")
    (crlf / "a.jsonl").write_bytes(b"one\r\ntwo\r\n")
    assert R.fresh_traces_hash(lf) == R.fresh_traces_hash(crlf)


# ---------- the policy list and the frozen code in the freeze check ----------

def test_the_policy_list_in_prereg_v2_is_parsed_and_must_match_the_registry():
    line = ("- **Policies (3):** `all_separate`, `plan_width`, `specbox_style_tool`. More text without "
            "other names.")
    assert R.declared_policies("x\n" + line + "\ny") == (
        "all_separate", "plan_width", "specbox_style_tool")
    with pytest.raises(ValueError, match="says 4"):
        R.declared_policies("- **Policies (4):** `a`, `b`")
    with pytest.raises(ValueError, match="no '"):
        R.declared_policies("nothing here")


def test_prereg_v2_names_exactly_the_registry_policies():
    text = (R.ROOT / "PREREG_v2.md").read_text(encoding="utf-8")
    assert R.declared_policies(text) == V2_POLICY_NAMES and len(V2_POLICY_NAMES) == 11


def test_the_freeze_check_refuses_a_policy_list_that_differs_from_the_registry(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit())
    set_ok_hashes(monkeypatch)
    monkeypatch.setattr(R, "declared_policies", lambda text: V2_POLICY_NAMES[:-1])
    with pytest.raises(RuntimeError, match="policy list"):
        R.check_frozen_inputs_v2()


def test_v2_freezes_the_policy_and_emulator_code_and_the_runner():
    for path in ("src/pwarm/policies", "src/pwarm/emu", "src/pwarm/experiments/e1_run.py",
                 "src/pwarm/experiments/e1_analysis.py", "PREREG_v2.md", "config/fresh_tasks.yaml",
                 "config/policies.yaml", "PREREG.md"):
        assert path in R.V2_FROZEN_FILES, path


def test_a_changed_policy_file_stops_a_real_fresh_run(monkeypatch):
    monkeypatch.setattr(R.subprocess, "run", FakeGit(changed="src/pwarm/policies/specbox_style.py"))
    set_ok_hashes(monkeypatch)
    with pytest.raises(RuntimeError, match="specbox_style.py"):
        R.check_frozen_inputs_v2()


# ---------- per-task parallel share beside the per-task effect (PREREG_v2 section 9) ----------

def test_overlapping_calls_hand_case():
    """A [0, 10), B [5, 15), C [20, 30): B starts while A runs (counted); A and C do not."""
    from pwarm.agent.trace import Step, TaskTrace
    steps = (Step(0, "actor", "tool", 0.0, 10.0, "a.x", True), Step(0, "actor", "tool", 5.0, 15.0, "b.y", True),
             Step(0, "actor", "tool", 20.0, 30.0, "c.w", True), Step(0, "actor", "llm", 0.0, 40.0, None, True))
    t = TaskTrace("t", "app", "q", "m", 0, (), steps, True, 0, 0, 0.0)
    assert R.overlapping_calls(t) == (1, 3)
    same = (Step(0, "actor", "tool", 0.0, 10.0, "a.x", True), Step(0, "actor", "tool", 0.0, 10.0, "b.y", True))
    assert R.overlapping_calls(TaskTrace("s", "app", "q", "m", 0, (), same, True, 0, 0, 0.0)) == (2, 2)
    touch = (Step(0, "actor", "tool", 0.0, 10.0, "a.x", True), Step(0, "actor", "tool", 10.0, 20.0, "b.y", True))
    assert R.overlapping_calls(TaskTrace("u", "app", "q", "m", 0, (), touch, True, 0, 0, 0.0)) == (0, 2)
    assert R.overlapping_calls(TaskTrace("e", "app", "q", "m", 0, (), (), True, 0, 0, 0.0)) == (0, 0)


def test_overlap_count_agrees_with_the_data_card_definition_on_the_v1_corpus():
    import json
    from dataclasses import asdict

    from pwarm.agent.data_card import overlapping_tool_calls
    from pwarm.agent.trace import load_traces
    corpus = load_traces(R.ROOT / "data" / "traces" / "main")
    mine = sum(R.overlapping_calls(t)[0] for t in corpus)
    card = sum(overlapping_tool_calls(json.loads(json.dumps(asdict(t)))) for t in corpus)
    assert mine == card == 175
    assert sum(R.overlapping_calls(t)[1] for t in corpus) == 492


def test_the_manifest_carries_the_pool_parallel_counts(design):
    par = R.pool_parallel(design)
    assert len(par) == len(design.sides["main"].replay)
    assert all(0 <= o <= n for o, n in par)


def test_the_per_task_tables_show_each_tasks_parallel_share(tmp_path, design, run):
    records, calls = run
    R.write_outputs(tmp_path / "e1", design, records, calls, "synthetic", {})
    recs, man, c = load_run(tmp_path / "e1")
    text = render(recs, man, c)
    section = text.split("## Per-task breakdown")[1]
    assert "parallel share" in section and "beside the difference in p95" in section
    man["main_pool_parallel"] = [[1, 4] for _ in man["main_pool_parallel"]]   # every task: 1 of 4 = 25%
    text = render(recs, man, c)
    section = text.split("## Per-task breakdown")[1]
    # the share of one task, computed by hand from the manifest
    task = man["main_pool_clusters"][0]
    idx = [i for i, t in enumerate(man["main_pool_clusters"]) if t == task]
    n = sum(man["main_pool_parallel"][i][1] for i in idx)
    o = sum(man["main_pool_parallel"][i][0] for i in idx)
    want = "n/a" if n == 0 else f"{o / n * 100:.0f}%"
    rows = [ln for ln in section.splitlines() if ln.startswith(f"| {task} |")]
    assert rows and all(ln.split("|")[2].strip() == want for ln in rows)


def test_a_manifest_without_the_counts_gives_the_old_per_task_table(tmp_path, design, run):
    records, calls = run
    R.write_outputs(tmp_path / "e1", design, records, calls, "synthetic", {})
    recs, man, c = load_run(tmp_path / "e1")
    man.pop("main_pool_parallel")
    assert "parallel share" not in render(recs, man, c)
