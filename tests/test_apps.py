"""config/apps.yaml must reference real tools and meet the S1 size requirements."""
from pathlib import Path

import yaml

from pwarm.mcp_local.smoke import SAMPLE_CALLS, SERVERS

ROOT = Path(__file__).resolve().parents[1]
APPS = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))["apps"]


def test_at_least_three_apps_with_three_tools_and_five_tasks():
    assert len(APPS) >= 3
    for name, app in APPS.items():
        assert len(app["tools"]) >= 3, name
        assert len(app["tasks"]) >= 5, name


def test_app_tools_exist():
    known = {f"{s}.{t}" for s, t in SAMPLE_CALLS}
    for name, app in APPS.items():
        for tool in app["tools"]:
            assert tool in known, f"{name}: unknown tool {tool}"


def test_task_ids_unique_and_servers_count():
    ids = [t["id"] for app in APPS.values() for t in app["tasks"]]
    assert len(ids) == len(set(ids))
    assert len(SERVERS) >= 5
    assert len(SAMPLE_CALLS) >= 12
