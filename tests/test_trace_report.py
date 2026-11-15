import json

from scripts.trace_report import load_traces, render_report, summarize


def trace(task_id, model, app, completed, tools, plans=1):
    return {
        "task_id": task_id,
        "model_id": model,
        "app": app,
        "completed": completed,
        "plans": [{}] * plans,
        "steps": [{"kind": "tool"} for _ in range(tools)],
    }


def test_trace_report_counts_a_tiny_corpus(tmp_path):
    traces = [
        trace("a.r0", "model-a", "app-a", True, 1),
        trace("a.r1", "model-a", "app-a", False, 3, plans=2),
        trace("b.r0", "model-b", "app-b", True, 2),
    ]
    path = tmp_path / "tiny.jsonl"
    path.write_text("\n".join(json.dumps(item) for item in traces) + "\n", encoding="utf-8")

    loaded = load_traces(tmp_path)
    summary = summarize(loaded)

    assert summary["traces_per_model"] == {"model-a": 2, "model-b": 1}
    assert summary["traces_per_app"] == {"app-a": 2, "app-b": 1}
    assert summary["traces_per_task"] == {"a": 2, "b": 1}
    assert summary["failed"] == [
        ("a.r1", "not recorded in trace schema (completed=false)")
    ]
    assert summary["multi_plan"] == [("a.r1", 2)]
    assert summary["longest"] == [(3, "a.r1"), (2, "b.r0"), (1, "a.r0")]
    assert "Failure reason" in render_report(loaded)
