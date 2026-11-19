"""scripts/post_hoc_width_tasks.py: parsing the per-task tables and the concentration numbers."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("post_hoc", ROOT / "scripts" / "post_hoc_width_tasks.py")
PH = importlib.util.module_from_spec(spec)
sys.modules["post_hoc"] = PH
spec.loader.exec_module(PH)

TABLE = """## Primary comparisons at the headline cell (main side)

### plan_width vs plan_all, steady

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| ignored | 0% | 1 | 1 | 0 |

## Per-task breakdown (headline cell, calls pooled over seeds, p95 in ms)

### plan_all vs all_separate, steady

| task | parallel share | p95 plan_all | p95 all_separate | difference |
|---|---|---|---|---|
| t1 | 0% | 10 | 500 | -490 |

### plan_width vs plan_all, steady

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| a | 50% | 54 | 350 | -296 |
| b | 40% | 54 | 331 | -277 |
| c | 0% | 30 | 30 | 0 |
| d | 20% | 336 | 338 | -2 |
| e | n/a | nan | nan | nan |
| f | 10% | 400 | 340 | 60 |
| g | 10% | 1,000 | 949 | 51 |
| h | 10% | 300 | 349 | -49 |

### plan_width vs plan_all, sparse

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| a | 0% | 10 | 10 | 0 |

### plan_width vs plan_all, bursty

| task | parallel share | p95 plan_width | p95 plan_all | difference |
|---|---|---|---|---|
| a | 0% | 10 | 10 | 0 |
"""


def test_only_the_plan_width_vs_plan_all_tables_of_the_per_task_section_are_read():
    t = PH.parse_tables(TABLE)
    assert set(t) == {"steady", "sparse", "bursty"}
    assert [r["task"] for r in t["steady"]] == ["a", "b", "c", "d", "f", "g", "h"]   # nan row left out
    assert t["steady"][5] == {"task": "g", "share": "10%", "a": 1000, "b": 949, "diff": 51}


def test_counts_and_share_by_hand():
    """Differences: -296, -277, 0, -2, +60, +51, -49. At least 50 in absolute value: a, b, f, g.
    Better: a, b (2); worse: f, g (2). Total gain = 296 + 277 + 2 - 60 - 51 + 49 = 513.
    Gain carried by the big four = 296 + 277 - 60 - 51 = 462. Share = 462 / 513."""
    s = PH.summarise(PH.parse_tables(TABLE)["steady"])
    assert s["n_tasks"] == 7 and [r["task"] for r in s["big"]] == ["a", "b", "f", "g"]
    assert (s["n_better"], s["n_worse"]) == (2, 2)
    assert s["total_gain"] == 513 and s["big_gain"] == 462
    assert s["share"] == pytest.approx(462 / 513)


def test_exactly_50_counts_and_49_does_not():
    rows = [{"task": "x", "share": "0%", "a": 0, "b": 50, "diff": -50},
            {"task": "y", "share": "0%", "a": 0, "b": 49, "diff": -49}]
    assert [r["task"] for r in PH.summarise(rows)["big"]] == ["x"]


def test_share_is_not_available_when_the_total_gain_is_not_positive():
    rows = [{"task": "x", "share": "0%", "a": 60, "b": 0, "diff": 60}]
    assert PH.summarise(rows)["share"] is None


def test_the_output_is_labelled_post_hoc_and_has_no_verdict_word():
    text = PH.render(PH.parse_tables(TABLE), "reports/e1_v2.md")
    assert "POST-HOC" in text.split("\n")[0] and "no verdict" in text
    assert "SUPPORTED" not in text and "NOT SUPPORTED" not in text
    assert "| steady | 7 | 4 | 2 / 2 |" in text


def test_a_report_without_the_table_is_refused(tmp_path):
    p = tmp_path / "r.md"
    p.write_text("# nothing here\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="no per-task table"):
        PH.main([str(p), "--out", str(tmp_path / "o.md")])


@pytest.mark.skipif(not (ROOT / "reports" / "e1_v2.md").exists(), reason="E1-v2 report absent")
def test_the_real_report_gives_three_workloads_with_tasks():
    t = PH.parse_tables((ROOT / "reports" / "e1_v2.md").read_text(encoding="utf-8"))
    assert all(len(t[w]) == 23 for w in PH.WORKLOADS)       # 24 tasks, report-16 has no calls
