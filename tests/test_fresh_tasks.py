"""config/fresh_tasks.yaml (prereg-v2 section 5), checked with the real task loader of the agent."""
from pathlib import Path

import pytest
import yaml

from pwarm.agent.run import pick_tasks
from pwarm.split import app_task_ids

ROOT = Path(__file__).resolve().parents[1]
FRESH = yaml.safe_load((ROOT / "config" / "fresh_tasks.yaml").read_text(encoding="utf-8"))
V1 = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))


def test_there_are_24_unique_ids_8_per_app_numbered_9_to_16():
    ids = app_task_ids(FRESH)
    assert sorted(ids) == ["logs", "report", "research"]
    for app, task_ids in ids.items():
        assert task_ids == [f"{app}-{n}" for n in range(9, 17)], app
    flat = [i for ids_ in ids.values() for i in ids_]
    assert len(flat) == len(set(flat)) == 24


def test_no_id_and_no_query_collides_with_a_v1_task():
    v1_ids = {i for ids in app_task_ids(V1).values() for i in ids}
    fresh_ids = {i for ids in app_task_ids(FRESH).values() for i in ids}
    assert v1_ids.isdisjoint(fresh_ids)
    v1_q = {t["query"].strip().lower() for a in V1["apps"].values() for t in a["tasks"]}
    fresh_q = [t["query"].strip().lower() for a in FRESH["apps"].values() for t in a["tasks"]]
    assert len(fresh_q) == len(set(fresh_q)) and v1_q.isdisjoint(fresh_q)
    assert all(q for q in fresh_q)


def test_tools_per_app_match_apps_yaml_exactly():
    assert set(FRESH["apps"]) == set(V1["apps"])
    for app, spec in FRESH["apps"].items():
        assert spec["tools"] == V1["apps"][app]["tools"], app


def test_the_agents_own_loader_reads_the_file():
    apps = FRESH["apps"]
    tasks = pick_tasks(apps, "all")
    assert len(tasks) == 24
    assert {t[0] for t in tasks} == {i for ids in app_task_ids(FRESH).values() for i in ids}
    for task_id, app, query, tools in tasks:
        assert app in task_id and query and tools == V1["apps"][app]["tools"]
    assert [t[0] for t in pick_tasks(apps, "logs-9,report-9")] == ["logs-9", "report-9"]
    with pytest.raises(SystemExit):
        pick_tasks(apps, "logs-1")             # a v1 id is not in the fresh file


def test_the_file_has_lf_endings_so_its_hash_is_the_same_on_every_machine():
    assert b"\r" not in (ROOT / "config" / "fresh_tasks.yaml").read_bytes()


def test_the_run_command_takes_the_fresh_file():
    src = (ROOT / "src" / "pwarm" / "agent" / "run.py").read_text(encoding="utf-8")
    assert '"--apps-file"' in src and 'default="config/apps.yaml"' in src
    assert 'ROOT / args.apps_file' in src
