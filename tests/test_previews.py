"""scripts/make_preview_figures.py: the previews show exactly the numbers of the E1-v2 report.

Checked twice, as for the LaTeX assets: on a synthetic run (always) and on the real run against the
committed `reports/e1_v2.md` (when both exist). The values are read back from the drawn matplotlib
objects (table cell texts, bar heights, the 5% line), so what is checked is what is on the image."""
import ast
import importlib.util
import sys
from pathlib import Path

import pytest

from test_paper_assets import md_table, synthetic  # noqa: F401  (fixture: a synthetic E1-v2 run)

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_preview_figures",
                                              ROOT / "scripts" / "make_preview_figures.py")
MPF = importlib.util.module_from_spec(spec)
sys.modules["make_preview_figures"] = MPF
spec.loader.exec_module(MPF)


def cells(fig) -> list[list[str]]:
    """Text of every cell of the figure's table, header row first."""
    table = fig.axes[0].tables[0]
    grid = table.get_celld()
    n_rows = max(r for r, _ in grid) + 1
    n_cols = max(c for _, c in grid) + 1
    return [[grid[(r, c)].get_text().get_text() for c in range(n_cols)] for r in range(n_rows)]


def check_against_report(figs: dict, report: str, workloads: list[str]) -> list[str]:
    bad = []
    # verdicts
    want = []
    for h, comp, per, verdict in md_table(report, "Verdicts"):
        parts = [p.split(": ")[1] for p in per.split(", ")]
        want.append([h, comp, *[p.replace(" (not counted)", " (not counted)") for p in parts], verdict])
    if cells(figs["tab_verdicts"])[1:] != want:
        bad.append("tab_verdicts")
    # p95 with cold share
    want = []
    for row in md_table(report, "p95 with cold-call share beside it"):
        out = [row[0].replace(" (descriptive only)", "")]
        for c in row[1:]:
            p95, cold = c.split("; cold ")
            out += [p95, cold]
        want.append(out)
    if cells(figs["tab_p95_cold"])[1:] != want:
        bad.append("tab_p95_cold")
    # cost (the policies the preview shows)
    shown = {r[1] for r in cells(figs["tab_cost"])[1:]}
    want = [r for r in md_table(report, "Cost of the extra instances") if r[1] in shown]
    if cells(figs["tab_cost"])[1:] != want:
        bad.append("tab_cost")
    # chart: one bar per policy and workload, equal to the report's cold-call share
    ax = figs["fig_cold_share"].axes[0]
    rows = md_table(report, "p95 with cold-call share beside it")
    bars = [p.get_height() for p in ax.patches]
    n = len(rows)
    for j, w in enumerate(workloads):
        for i, row in enumerate(rows):
            shown = f"{bars[j * n + i]:.1f}%"
            if shown != row[1 + j].split("; cold ")[1]:
                bad.append(f"chart {w} {row[0]}")
    return bad


@pytest.fixture(scope="module")
def figures(synthetic):  # noqa: F811
    _, records, man, report = synthetic
    data = MPF.preview_data(records, man)
    figs = MPF.build_figures(data)
    yield data, figs, report, man
    for f in figs.values():
        MPF.plt.close(f)


def test_every_previewed_number_equals_the_report_synthetic_run(figures):
    _, figs, report, man = figures
    assert set(figs) == {"tab_verdicts", "tab_p95_cold", "tab_cost", "fig_cold_share"}
    assert check_against_report(figs, report, man["workloads"]) == []


@pytest.mark.skipif(not ((ROOT / "runs" / "e1v2" / "results.jsonl").exists()
                         and (ROOT / "reports" / "e1_v2.md").exists()),
                    reason="the real E1-v2 run or its report is not on this machine")
def test_every_previewed_number_equals_the_committed_report_real_run():
    mpa = MPF.load_assets()
    records, man = mpa.load_run(ROOT / "runs" / "e1v2")
    report = (ROOT / "reports" / "e1_v2.md").read_text(encoding="utf-8")
    figs = MPF.build_figures(MPF.preview_data(records, man))
    try:
        assert man["mode"] == "real"
        assert check_against_report(figs, report, man["workloads"]) == []
        assert "SYNTHETIC" not in figs["tab_cost"].axes[0].get_title()
    finally:
        for f in figs.values():
            MPF.plt.close(f)


def test_the_check_can_fail_a_changed_cell_is_found(figures):
    _, figs, report, man = figures
    cell = figs["tab_p95_cold"].axes[0].tables[0].get_celld()[(1, 1)]
    old = cell.get_text().get_text()
    cell.get_text().set_text("999 [1, 2]")
    try:
        assert "tab_p95_cold" in check_against_report(figs, report, man["workloads"])
    finally:
        cell.get_text().set_text(old)


def test_the_five_percent_line_is_the_analysis_constant(figures):
    data, figs, _, _ = figures
    ax = figs["fig_cold_share"].axes[0]
    ys = [ln.get_ydata()[0] for ln in ax.lines]
    assert ys == [data["line"]] and data["line"] == MPF.load_assets().A.MIN_COLD_SHARE * 100


def test_a_synthetic_preview_says_so_on_the_image(figures):
    _, figs, _, _ = figures
    for fig in figs.values():
        assert "SYNTHETIC RUN" in fig.axes[0].get_title()


def test_the_script_has_no_data_numbers_only_layout_and_formatting_constants():
    tree = ast.parse((ROOT / "scripts" / "make_preview_figures.py").read_text(encoding="utf-8"))
    style_nodes = [n for n in ast.walk(tree) if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "STYLE" for t in n.targets)]
    inside = {id(c) for n in style_nodes for c in ast.walk(n)}
    numbers = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
               and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)
               and id(n) not in inside}
    # 0 and 1 index, 2 centres the bars and offsets the column, 100 is percent, 12 shortens the hash
    assert numbers <= {0, 1, 2, 12, 100}, numbers


def test_cli_writes_png_and_pdf_for_each_figure_and_refuses_a_synthetic_run(synthetic, tmp_path):  # noqa: F811
    folder, _, _, _ = synthetic
    with pytest.raises(SystemExit, match="synthetic"):
        MPF.main(["--run", str(folder), "--out", str(tmp_path / "p")])
    MPF.main(["--run", str(folder), "--out", str(tmp_path / "p"), "--allow-synthetic"])
    files = sorted(p.name for p in (tmp_path / "p").iterdir())
    assert files == [f"{n}.{e}" for n in ("fig_cold_share", "tab_cost", "tab_p95_cold", "tab_verdicts")
                     for e in ("pdf", "png")]
    for p in (tmp_path / "p").iterdir():
        head = p.read_bytes()[:8]
        assert head.startswith(b"%PDF") if p.suffix == ".pdf" else head.startswith(b"\x89PNG")
