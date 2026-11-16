from scripts.e0_check import trace_metrics


def test_coverage_and_off_plan_calls_match_by_iteration():
    trace = {
        "plans": [
            {"iteration": 0, "tools": ["papers.search", "papers.search"]},
            {"iteration": 1, "tools": ["papers.get"]},
        ],
        "steps": [
            {"iteration": 0, "kind": "tool", "tool": "papers.search"},
            {"iteration": 0, "kind": "tool", "tool": "papers.search"},
            {"iteration": 0, "kind": "tool", "tool": "papers.search"},
            {"iteration": 1, "kind": "tool", "tool": "papers.get"},
            {"iteration": 1, "kind": "tool", "tool": "papers.other"},
        ],
    }

    assert trace_metrics(trace) == (4, 5, 2)
