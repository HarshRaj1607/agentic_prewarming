"""scripts/check_brief_numbers.py and scripts/briefs_to_pdf.py."""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


CB = load("check_brief_numbers")
PDF = load("briefs_to_pdf")


def make(tmp_path, brief: str, **files: str):
    for name, text in files.items():
        (tmp_path / name.replace("__", "/")).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name.replace("__", "/")).write_text(text, encoding="utf-8")
    b = tmp_path / "BRIEF.md"
    b.write_text(brief, encoding="utf-8")
    return CB.check_brief(b, root=tmp_path)


# ---------- the number checker ----------

def test_a_number_on_the_line_of_its_source_is_found_with_commas_and_percent(tmp_path):
    rep = make(tmp_path, "Runs: 15,390 and a share of 7.0% (`a.md`).\n",
               **{"a.md": "15390 runs, cold share 7.0%\n"})
    assert (rep.ok_line, rep.missing, rep.bad_files) == (2, [], [])


def test_a_number_not_in_any_named_file_is_missing(tmp_path):
    rep = make(tmp_path, "The value 99.9 is in `a.md`.\n", **{"a.md": "the value 12.5\n"})
    assert [m[1] for m in rep.missing] == ["99.9"]


def test_a_number_in_a_file_named_elsewhere_is_the_weaker_result(tmp_path):
    rep = make(tmp_path, "Source: `b.md`.\nA number 42 with no file here.\n", **{"b.md": "42\n"})
    assert rep.ok_brief == [(2, "42")] and rep.ok_line == 0 and rep.missing == []


def test_a_number_must_match_whole_not_as_part_of_a_longer_number(tmp_path):
    rep = make(tmp_path, "Value 5 in `a.md`.\n", **{"a.md": "the value 15 and 5.5 and 2005\n"})
    assert [m[1] for m in rep.missing] == ["5"]
    rep2 = make(tmp_path, "Value 5.5 in `a.md`.\n", **{"a.md": "55 and 5.5\n"})
    assert rep2.missing == []


def test_dates_sections_pages_list_markers_identifiers_and_paths_are_not_numbers(tmp_path):
    text = ("1. A list item for H4 and R1 and E1-v2 and p95 on 2026-11-19, see section 3 and sections 4 to 6, "
            "page budget 0.9 pages, in `data/traces/main/x1.md` and Table 2.\n")
    rep = make(tmp_path, text, **{"data__traces__main__x1.md": "text\n"})
    assert rep.total == 0 and rep.missing == []


def test_a_comma_after_a_number_is_punctuation_not_part_of_the_number(tmp_path):
    assert CB.numbers_in("p95 338, 358 and 15,390 ms, 7.0%, then 12.") == ["338", "358", "15,390", "7.0%", "12"]
    rep = make(tmp_path, "Values 338, 358 in `a.md`.\n", **{"a.md": "338 358\n"})
    assert rep.missing == []


def test_a_named_file_that_does_not_exist_is_reported(tmp_path):
    rep = make(tmp_path, "See `nowhere.md` for 3 things.\n")
    assert rep.bad_files == ["nowhere.md"]


def test_a_waiver_is_listed_and_not_counted_as_missing(tmp_path):
    rep = make(tmp_path, "About 12 pages shown <!--n: layout, not data-->\n7 here <!--n: layout-->\n")
    assert len(rep.waived) == 1 and rep.waived[0][1:] == ("7", "layout") and rep.missing == []


def test_the_cli_fails_on_a_missing_number_and_passes_on_a_clean_brief(tmp_path, capsys):
    (tmp_path / "a.md").write_text("3.14\n", encoding="utf-8")
    good, bad = tmp_path / "good.md", tmp_path / "bad.md"
    good.write_text("Pi is 3.14 (`a.md`).\n", encoding="utf-8")
    bad.write_text("Pi is 2.71 (`a.md`).\n", encoding="utf-8")
    # the CLI resolves files against the repository root, so point the module at the temp folder
    CB.ROOT, old = tmp_path, CB.ROOT
    try:
        orig = CB.check_brief
        CB.check_brief = lambda p, root=tmp_path: orig(p, root)
        assert CB.main([str(good)]) == 0
        assert CB.main([str(bad)]) == 1
    finally:
        CB.check_brief, CB.ROOT = orig, old
    assert "MISSING line 1: 2.71" in capsys.readouterr().out


# ---------- the PDF renderer ----------

def test_clean_makes_latin1_text_without_backticks():
    assert PDF.clean("`code` ≥ 5 — “quote” → [x](http://y)") == 'code >= 5 - "quote" -> x (http://y)'
    assert PDF.clean("中") == "?"


def test_a_brief_renders_to_a_pdf_with_headings_lists_and_a_table(tmp_path):
    md = ("# Title\n\nA paragraph with **bold** and `code` and a long enough sentence to wrap, "
          "and a symbol ≥ here.\n\n---\n\n## Section\n\n- item one\n- item two\n1. numbered\n\n"
          "| a | b |\n|---|---|\n| 1 | **2** |\n| 3 | 4 |\n\n### Sub\n\nEnd.\n")
    out = tmp_path / "t.pdf"
    pages = PDF.render(md, out)
    data = out.read_bytes()
    assert data.startswith(b"%PDF") and pages == 1 and data.count(b"/Type /Page\n") + data.count(
        b"/Type /Page ") >= 1


def test_a_long_brief_runs_over_several_pages(tmp_path):
    md = "# Long\n\n" + "\n\n".join(f"Paragraph {i} " + "word " * 120 for i in range(25))
    assert PDF.render(md, tmp_path / "l.pdf") > 1


def test_cli_writes_one_pdf_per_brief(tmp_path):
    a = tmp_path / "BRIEF_a.md"
    a.write_text("# A\n\ntext\n", encoding="utf-8")
    PDF.main([str(a), "--out", str(tmp_path / "pdf")])
    assert (tmp_path / "pdf" / "BRIEF_a.pdf").read_bytes().startswith(b"%PDF")


@pytest.mark.skipif(not (ROOT / "docs" / "briefs" / "BRIEF_setup_emulator.md").exists(),
                    reason="brief absent")
def test_the_real_setup_brief_renders(tmp_path):
    text = (ROOT / "docs" / "briefs" / "BRIEF_setup_emulator.md").read_text(encoding="utf-8")
    assert PDF.render(text, tmp_path / "s.pdf") >= 1
