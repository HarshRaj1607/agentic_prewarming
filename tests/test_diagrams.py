"""scripts/make_diagrams.py: sizes, no stray numbers, and only names that exist in SPEC.md and the code."""
import importlib.util
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from matplotlib.text import Text

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_diagrams", ROOT / "scripts" / "make_diagrams.py")
MD = importlib.util.module_from_spec(spec)
sys.modules["make_diagrams"] = MD
spec.loader.exec_module(MD)


@pytest.fixture(scope="module")
def figures():
    figs = {name: build() for name, build in MD.DIAGRAMS.items()}
    yield figs
    for f in figs.values():
        plt.close(f)


def texts(fig) -> list[str]:
    return [t.get_text() for t in fig.findobj(Text) if t.get_text().strip()]


def test_there_are_three_diagrams_with_the_right_widths_for_an_ieee_page(figures):
    assert list(figures) == ["system_overview", "timeline_policies", "emulator_pipeline"]
    widths = {n: f.get_size_inches()[0] for n, f in figures.items()}
    assert widths == {"system_overview": MD.DOUBLE, "timeline_policies": MD.DOUBLE,
                      "emulator_pipeline": MD.SINGLE}


def test_no_number_in_any_diagram_except_the_metric_name_p95_or_an_illustrative_value(figures):
    for name, fig in figures.items():
        for t in texts(fig):
            stripped = t.replace("p95", "")
            assert not re.search(r"\d", stripped) or "illustrative" in t, (name, t)


def test_the_timeline_marks_its_durations_as_illustrative(figures):
    assert any("illustrative" in t for t in texts(figures["timeline_policies"]))


def test_every_policy_and_event_name_drawn_exists_in_the_code(figures):
    corpus = (ROOT / "SPEC.md").read_text(encoding="utf-8") + "\n".join(
        p.read_text(encoding="utf-8") for p in (ROOT / "src" / "pwarm").rglob("*.py"))
    for name, fig in figures.items():
        for t in texts(fig):
            for token in re.findall(r"[A-Za-z]+_[A-Za-z_]+", t):
                assert token in corpus, (name, token)


def test_the_policies_in_the_timeline_are_registered_policies(figures):
    from pwarm.policies.registry import V2_POLICY_NAMES
    drawn = {tok for t in texts(figures["timeline_policies"])
             for tok in re.findall(r"\b(all_separate|plan_all|plan_width)\b", t)}
    assert drawn == {"all_separate", "plan_all", "plan_width"} <= set(V2_POLICY_NAMES)


def test_the_timeline_shows_what_the_engine_does_for_parallel_calls(figures):
    """Two calls to one function: with no prewarm both are cold; with one prewarm one is warm and one cold;
    with two prewarms both are warm. The labels per panel are counted."""
    fig = figures["timeline_policies"]
    per_panel = [[t.get_text() for t in ax.texts] for ax in fig.axes]
    counts = [(p.count("cold start"), p.count("warm call")) for p in per_panel]
    assert counts == [(2, 0), (1, 1), (0, 2)]


def test_the_system_overview_lists_the_five_functions_and_the_events(figures):
    t = " ".join(texts(figures["system_overview"]))
    for word in ("calc", "chart", "logs", "papers", "rag", "PLAN_READY", "LLM_START", "TOOL_CALL",
                 "TOOL_RETURN", "TICK", "Planner", "Actor", "Evaluator", "FaaS"):
        assert word in t, word


def test_the_pipeline_names_every_stage(figures):
    t = " ".join(texts(figures["emulator_pipeline"]))
    for word in ("traces", "Workload", "Emulator", "Policy", "Constants", "p95", "cold-call share",
                 "bootstrap", "sanity checks"):
        assert word in t, word


def test_cli_writes_pdf_and_png_for_each_diagram(tmp_path):
    MD.main(["--out", str(tmp_path / "d")])
    files = sorted(p.name for p in (tmp_path / "d").iterdir())
    assert files == [f"{n}.{e}" for n in ("emulator_pipeline", "system_overview", "timeline_policies")
                     for e in ("pdf", "png")]
    for p in (tmp_path / "d").iterdir():
        head = p.read_bytes()[:8]
        assert head.startswith(b"%PDF") if p.suffix == ".pdf" else head.startswith(b"\x89PNG")
