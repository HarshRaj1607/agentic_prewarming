"""Train/test split by task (decision D5). Run `python -m pwarm.split` to write data/splits.json.

Split by task, never by trace: trace ids carry the repetition (`logs-1.r0`), and every repetition
of a task goes on the task's side. Per app, the sorted task ids are shuffled and the first half is
the training side. One generator (seed 0) is used for all apps, taken in name order.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPLIT_PATH = ROOT / "data" / "splits.json"
APPS_PATH = ROOT / "config" / "apps.yaml"


def app_task_ids(apps_cfg: dict) -> dict[str, list[str]]:
    """app -> its task ids, from config/apps.yaml."""
    return {app: [t["id"] for t in spec["tasks"]] for app, spec in apps_cfg["apps"].items()}


def make_split(tasks_by_app: dict[str, list[str]], seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    train, test = [], []
    for app in sorted(tasks_by_app):
        ids = sorted(tasks_by_app[app])
        shuffled = [str(i) for i in rng.permutation(ids)]
        half = len(ids) // 2
        train += shuffled[:half]
        test += shuffled[half:]
    return {"seed": seed, "train": sorted(train), "test": sorted(test)}


def write_split(split: dict, path: Path = SPLIT_PATH) -> None:
    # newline="\n" on every OS, so the file (and its hash) is the same everywhere
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(split, indent=2, sort_keys=True) + "\n")


def load_split(path: Path = SPLIT_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_sha256(path: Path = SPLIT_PATH) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_traces(traces, split: dict):
    """(train traces, test traces). A trace follows its task: `logs-1.r3` is task `logs-1`."""
    side = {t: "train" for t in split["train"]} | {t: "test" for t in split["test"]}
    train, test = [], []
    for tr in traces:
        task = tr.task_id.rsplit(".r", 1)[0]
        if task not in side:
            raise ValueError(f"trace {tr.task_id}: task {task} is not in the split")
        (train if side[task] == "train" else test).append(tr)
    return train, test


if __name__ == "__main__":
    cfg = yaml.safe_load(APPS_PATH.read_text(encoding="utf-8"))
    write_split(make_split(app_task_ids(cfg)))
    print(f"wrote {SPLIT_PATH}\nsha256 {file_sha256()}")
