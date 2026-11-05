"""Trace records (SPEC 2.1) and schema validation. Times are ms from task start."""
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import jsonschema

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schemas" / "trace.schema.json"


@dataclass(frozen=True)
class Plan:
    iteration: int
    t_ready_ms: float
    tools: tuple[str, ...]


@dataclass(frozen=True)
class Step:
    iteration: int
    role: str   # planner | actor | evaluator
    kind: str   # llm | tool
    t_start_ms: float
    t_end_ms: float
    tool: str | None
    ok: bool


@dataclass(frozen=True)
class TaskTrace:
    task_id: str
    app: str
    query: str
    model_id: str
    seed: int
    plans: tuple[Plan, ...]
    steps: tuple[Step, ...]
    completed: bool
    llm_tokens_in: int
    llm_tokens_out: int
    llm_cost_usd: float


def to_json_line(trace: TaskTrace) -> str:
    return json.dumps(asdict(trace), sort_keys=True)


def validate(obj: dict) -> None:
    """Raises jsonschema.ValidationError, or ValueError if timestamps go backwards."""
    jsonschema.validate(obj, json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))
    for s in obj["steps"]:
        if s["t_end_ms"] < s["t_start_ms"]:
            raise ValueError(f"step ends before it starts: {s}")
    starts = [s["t_start_ms"] for s in obj["steps"]]
    if starts != sorted(starts):
        raise ValueError("step start times are not monotonic")
    if not obj["plans"]:
        raise ValueError("trace has no plan")


def load_traces(path: str | Path) -> list[TaskTrace]:
    """Read every *.jsonl file in a folder (or one file) back into TaskTrace objects."""
    p = Path(path)
    files = sorted(p.glob("*.jsonl")) if p.is_dir() else [p]
    out = []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            d = json.loads(line)
            out.append(TaskTrace(
                d["task_id"], d["app"], d["query"], d["model_id"], d["seed"],
                tuple(Plan(x["iteration"], x["t_ready_ms"], tuple(x["tools"])) for x in d["plans"]),
                tuple(Step(**s) for s in d["steps"]), d["completed"], d["llm_tokens_in"],
                d["llm_tokens_out"], d["llm_cost_usd"]))
    return out
