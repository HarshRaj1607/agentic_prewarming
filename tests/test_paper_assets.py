r"""scripts/make_paper_assets.py: every number in the generated LaTeX equals the E1-v2 report.

The check is run twice: on a synthetic E1-v2 run (always) and on the real run `runs/e1v2` against the
committed `reports/e1_v2.md` (when both exist). Nothing here is typed by hand: the expected values are
read from the report text."""
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from pwarm.experiments import e1_run as R
from pwarm.experiments.e1_report import load_run, render
from pwarm.experiments.synthetic_corpus import make_corpus, make_fresh_corpus

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("make_paper_assets",
                                              ROOT / "scripts" / "make_paper_assets.py")
MPA = importlib.util.module_from_spec(spec)
sys.modules["make_paper_assets"] = MPA
spec.loader.exec_module(MPA)


# ---------- parsing the report and the LaTeX ----------

def md_table(report: str, heading: str) -> list[list[str]]:
    """Rows (cells as text) of the first markdown table after a '## heading' line."""
    lines = report.split("\n")
    start = next(i for i, ln in enumerate(lines) if ln.startswith("## " + heading))
    rows = []
    for ln in lines[start + 1:]:
        if ln.startswith("## ") or (rows and not ln.startswith("|")):
            break
        if ln.startswith("|") and not ln.startswith("|---"):
            rows.append([c.strip() for c in ln.strip().strip("|").split("|")])
    return rows[1:]  # without the header


def unescape(cell: str) -> str:
    return re.sub(r"\\([&%$#_{}])", r"\1", cell).strip()


def tex_table(text: str) -> list[list[str]]:
    body = text.split("\\midrule")[1].split("\\bottomrule")[0]
    return [[unescape(c) for c in ln.removesuffix("\\\\").split(" & ")]
            for ln in body.strip().split("\n")]


def tex_figure(text: str) -> dict[str, dict[int, str]]:
    """{legend name: {x index: value text}} of the bar series."""
    series, names = re.findall(r"\\addplot coordinates \{(.*?)\};", text), re.findall(
        r"\\addlegendentry\{(\w+)\}", text)
    return {n: {int(i): v for i, v in re.findall(r"\((\d+),([\d.]+)\)", s)}
            for n, s in zip(names, series, strict=False)}


# ---------- the comparison with the report ----------

def mismatches(assets: dict[str, str], report: str, workloads: list[str]) -> list[str]:
    bad = []
    # verdict table
    want = []
    for h, comp, per, verdict in md_table(report, "Verdicts"):
        cells = [f"{'yes' if ans == 'yes' else 'no'}{note}" for _, ans, note in
                 re.findall(r"(\w+): (yes|no)( \(not counted\))?", per)]
        want.append([h, comp, *cells, verdict])
    if tex_table(assets["tab_verdicts.tex"]) != want:
        bad.append("tab_verdicts")
    # p95 with cold share
    want = []
    for row in md_table(report, "p95 with cold-call share beside it"):
        cells = [row[0].replace(" (descriptive only)", "")]
        for c in row[1:]:
            p95, cold = c.split("; cold ")
            cells += [p95, cold]
        want.append(cells)
    got = tex_table(assets["tab_p95_cold.tex"])
    if got != want:
        bad.append("tab_p95_cold")
    # cost table: the report's rows for the policies the paper table shows
    want = [r for r in md_table(report, "Cost of the extra instances") if r[1] in MPA.COST_POLICIES]
    if tex_table(assets["tab_cost.tex"]) != want:
        bad.append("tab_cost")
    # figure values are the cold shares of the p95 table
    fig = tex_figure(assets["fig_cold_share.tex"])
    rows = md_table(report, "p95 with cold-call share beside it")
    for j, w in enumerate(workloads):
        for i, row in enumerate(rows):
            if fig[w][i] + "%" != row[1 + j].split("; cold ")[1]:
                bad.append(f"fig {w} {row[0]}")
    return bad


# ---------- fixtures: a synthetic E1-v2 run ----------

@pytest.fixture(scope="module")
def synthetic(tmp_path_factory):
    v1, _ = make_corpus()
    design = R.design_fresh(v1, make_fresh_corpus(), seeds=range(2), n_tasks=8, colds=(300.0,),
                            keeps=(300.0,))
    records, calls = R.run_design(design, workers=1)
    folder = tmp_path_factory.mktemp("e1v2")
    R.write_outputs(folder, design, records, calls, "synthetic", {})
    recs, man, c = load_run(folder)
    return folder, recs, man, render(recs, man, c)


def test_every_number_in_the_generated_tables_equals_the_report_synthetic_run(synthetic):
    _, records, man, report = synthetic
    assets = MPA.build_assets(records, man)
    assert set(assets) == {"tab_verdicts.tex", "tab_p95_cold.tex", "tab_cost.tex", "fig_cold_share.tex"}
    assert mismatches(assets, report, man["workloads"]) == []


@pytest.mark.skipif(not ((ROOT / "runs" / "e1v2" / "results.jsonl").exists()
                         and (ROOT / "reports" / "e1_v2.md").exists()),
                    reason="the real E1-v2 run or its report is not on this machine")
def test_every_number_in_the_generated_tables_equals_the_committed_report_real_run():
    records, man = MPA.load_run(ROOT / "runs" / "e1v2")
    report = (ROOT / "reports" / "e1_v2.md").read_text(encoding="utf-8")
    assets = MPA.build_assets(records, man)
    assert man["mode"] == "real" and man["design"] == "v2"
    assert mismatches(assets, report, man["workloads"]) == []
    assert "REAL RUN" in assets["tab_cost.tex"] and "SYNTHETIC" not in assets["tab_cost.tex"]


def test_the_comparison_can_fail_a_changed_number_is_found(synthetic):
    """The equality check is not vacuous: change one run's p95 and the p95 table no longer matches."""
    _, records, man, report = synthetic
    changed = [dict(r) for r in records]
    for r in changed:
        if (r["side"], r["policy"], r["cold_ms"], r["keep_s"], r["variant"]) == (
                "main", "plan_all", 300.0, 300.0, "base"):
            r["p95_ms"] += 1000.0
    assert "tab_p95_cold" in mismatches(MPA.build_assets(changed, man), report, man["workloads"])


def test_a_changed_cold_share_is_found_in_the_figure(synthetic):
    _, records, man, report = synthetic
    changed = [dict(r) for r in records]
    for r in changed:
        if r["policy"] == "plan_width" and r["workload"] == "steady":
            r["n_cold_calls"] = r["n_calls"]
    bad = mismatches(MPA.build_assets(changed, man), report, man["workloads"])
    assert any(b.startswith("fig steady plan_width") for b in bad)


def test_a_changed_verdict_is_found(synthetic):
    _, records, man, report = synthetic
    changed = [dict(r) for r in records]
    for r in changed:
        if r["policy"] == "plan_width" and r["cold_ms"] == 300.0:
            r["p95_ms"] = 1.0
    assert "tab_verdicts" in mismatches(MPA.build_assets(changed, man), report, man["workloads"])


# ---------- no hand-typed numbers ----------

def test_the_script_contains_no_numeric_literal_other_than_layout_and_formatting_constants():
    tree = ast.parse((ROOT / "scripts" / "make_paper_assets.py").read_text(encoding="utf-8"))
    numbers = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
               and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)}
    # 0 and 1 index and count; 2 is the column offset; 100 and 1e6 convert to percent and micro-USD;
    # 0.5 shifts the 5% line past the first and last bar. The 5% itself is A.MIN_COLD_SHARE.
    assert numbers <= {0, 1, 2, 100, 1e6, 0.5}, numbers


def test_the_five_percent_line_comes_from_the_analysis_constant(synthetic):
    _, records, man, _ = synthetic
    fig = MPA.build_assets(records, man)["fig_cold_share.tex"]
    value = f"{MPA.A.MIN_COLD_SHARE * 100:.1f}"
    assert f"(-0.5,{value})" in fig and "5\\% line" in fig


# ---------- LaTeX hygiene ----------

def test_the_latex_is_balanced_escaped_and_has_one_cell_per_header(synthetic):
    _, records, man, _ = synthetic
    for name, text in MPA.build_assets(records, man).items():
        body = "\n".join(ln for ln in text.split("\n") if not ln.startswith("%"))
        for env in ("table*", "tabular", "figure*", "tikzpicture", "axis"):
            assert body.count("\\begin{" + env + "}") == body.count("\\end{" + env + "}"), (name, env)
        assert body.count("{") == body.count("}"), name
        assert not re.search(r"(?<!\\)%", body), name          # every percent sign is escaped
        if name.startswith("tab_"):
            rows = [ln for ln in body.split("\n") if ln.endswith("\\\\")]
            assert len({ln.count(" & ") for ln in rows}) == 1, name
            assert not re.search(r"(?<!\\)_", "\n".join(rows)), name


def test_the_files_say_where_they_come_from_and_label_a_synthetic_run(synthetic):
    _, records, man, _ = synthetic
    for text in MPA.build_assets(records, man).values():
        assert text.startswith("% Generated by scripts/make_paper_assets.py")
        assert man["results_hash"] in text.split("\n")[1] and "emulated" in text.split("\n")[1]
        assert "SYNTHETIC RUN" in text


# ---------- the command line ----------

def test_cli_refuses_a_synthetic_run_unless_allowed_and_then_writes_four_files(synthetic, tmp_path):
    folder, _, _, _ = synthetic
    with pytest.raises(SystemExit, match="synthetic"):
        MPA.main(["--run", str(folder), "--out", str(tmp_path / "a")])
    assert not (tmp_path / "a").exists()
    MPA.main(["--run", str(folder), "--out", str(tmp_path / "a"), "--allow-synthetic"])
    assert sorted(p.name for p in (tmp_path / "a").iterdir()) == [
        "fig_cold_share.tex", "tab_cost.tex", "tab_p95_cold.tex", "tab_verdicts.tex"]


def test_cli_refuses_a_run_that_is_not_the_v2_design(synthetic, tmp_path):
    folder, _, _, _ = synthetic
    other = tmp_path / "v1"
    other.mkdir()
    (other / "results.jsonl").write_bytes((folder / "results.jsonl").read_bytes())
    man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    man["design"] = "v1"
    (other / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
    with pytest.raises(SystemExit, match="not an E1-v2 run"):
        MPA.main(["--run", str(other), "--out", str(tmp_path / "b"), "--allow-synthetic"])


def test_tex_escapes_the_characters_latex_treats_as_special():
    assert MPA.tex("a_b 5% & $x$ #1 {y}") == r"a\_b 5\% \& \$x\$ \#1 \{y\}"
