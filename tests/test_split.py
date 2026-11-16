"""NK-01: the train/test split (decision D5) and config/policies.yaml."""
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from pwarm.agent.trace import load_traces
from pwarm.analysis.e0 import cluster_of
from pwarm.split import (
    app_task_ids,
    file_sha256,
    load_split,
    make_split,
    split_traces,
    write_split,
)

ROOT = Path(__file__).resolve().parents[1]
APPS = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
TASKS = app_task_ids(APPS)


def test_app_task_ids_reads_the_three_apps():
    assert sorted(TASKS) == ["logs", "report", "research"]
    assert TASKS["logs"] == [f"logs-{i}" for i in range(1, 9)]


def test_split_has_no_task_on_both_sides_and_loses_none():
    s = make_split(TASKS)
    all_ids = sorted(i for ids in TASKS.values() for i in ids)
    assert set(s["train"]).isdisjoint(s["test"])
    assert sorted(s["train"] + s["test"]) == all_ids
    assert len(s["train"]) == len(s["test"]) == 12


def test_each_app_is_split_four_and_four():
    s = make_split(TASKS)
    for app, ids in TASKS.items():
        assert len([i for i in ids if i in s["train"]]) == 4, app
        assert len([i for i in ids if i in s["test"]]) == 4, app


def test_lists_are_sorted_and_seed_is_recorded():
    s = make_split(TASKS)
    assert s["seed"] == 0
    assert s["train"] == sorted(s["train"]) and s["test"] == sorted(s["test"])


def test_rule_is_one_generator_over_apps_in_name_order():
    """Hand check of D5 for one app: the first 4 of the shuffled sorted ids are the train side.
    One generator is used for all apps, apps in name order (logs, report, research), so the
    first app's shuffle is exactly default_rng(0).permutation."""
    ids = TASKS["logs"]
    expected_train = sorted(np.random.default_rng(0).permutation(ids)[:4])
    s = make_split(TASKS)
    assert [i for i in ids if i in s["train"]] == expected_train


def test_same_seed_same_split_and_other_seed_differs():
    assert make_split(TASKS) == make_split(TASKS)
    assert make_split(TASKS, seed=1) != make_split(TASKS, seed=0)


def test_odd_number_of_tasks_still_splits_without_loss():
    s = make_split({"a": ["a-1", "a-2", "a-3"]})
    assert len(s["train"]) == 1 and len(s["test"]) == 2
    assert sorted(s["train"] + s["test"]) == ["a-1", "a-2", "a-3"]


def test_write_is_byte_identical_on_rerun(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    write_split(make_split(TASKS), a)
    write_split(make_split(TASKS), b)
    assert a.read_bytes() == b.read_bytes()
    assert b"\r" not in a.read_bytes()  # LF only, so the hash is the same on every machine
    assert file_sha256(a) == file_sha256(b)
    assert load_split(a) == make_split(TASKS)


def test_committed_file_matches_a_fresh_split():
    """data/splits.json is the one file everybody uses; it must be what the rule gives."""
    committed = json.loads((ROOT / "data" / "splits.json").read_text(encoding="utf-8"))
    assert committed == make_split(TASKS)
    raw = (ROOT / "data" / "splits.json").read_bytes()
    assert b"\r" not in raw


def test_traces_follow_their_task_never_split_across_sides():
    """Trace ids carry the repetition (logs-1.r0). On the real corpus, every repetition of a task
    must be on the task's side, and nothing is dropped."""
    split = load_split(ROOT / "data" / "splits.json")
    traces = load_traces(ROOT / "data" / "traces" / "main")
    train, test = split_traces(traces, split)
    assert len(train) + len(test) == len(traces)
    train_tasks = {cluster_of(t.task_id) for t in train}
    test_tasks = {cluster_of(t.task_id) for t in test}
    assert train_tasks.isdisjoint(test_tasks)
    assert train_tasks == set(split["train"]) and test_tasks == set(split["test"])
    assert all(".r" in t.task_id for t in traces)  # the repetition suffix exists in this corpus


def test_split_traces_on_hand_built_ids():
    class T:  # only the id matters here
        def __init__(self, task_id):
            self.task_id = task_id

    split = {"seed": 0, "train": ["logs-1"], "test": ["logs-2"]}
    train, test = split_traces([T("logs-1.r0"), T("logs-1.r4"), T("logs-2.r0")], split)
    assert [t.task_id for t in train] == ["logs-1.r0", "logs-1.r4"]
    assert [t.task_id for t in test] == ["logs-2.r0"]


def test_trace_of_an_unknown_task_is_an_error_not_silently_dropped():
    class T:
        task_id = "other-1.r0"

    with pytest.raises(ValueError, match="other-1"):
        split_traces([T()], {"seed": 0, "train": ["logs-1"], "test": ["logs-2"]})


def test_policies_yaml_has_the_agreed_values():
    p = yaml.safe_load((ROOT / "config" / "policies.yaml").read_text(encoding="utf-8"))
    assert p["keep_warm"] == {"tau_fraction": 0.8}
    assert p["history_only"] == {"smoothing": 1}
    assert p["fusion_rule"] == {"min_share": 0.5}
    assert p["plan_score"] == {"k": 3, "a0": 0.8, "drift_decay": 0.5, "a_min": 0.2, "c_ms": 100}
