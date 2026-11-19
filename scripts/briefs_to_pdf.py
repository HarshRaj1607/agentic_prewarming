"""Render brief files (Markdown) to simple PDFs with fpdf2, for readers who do not open Markdown.

    python scripts/briefs_to_pdf.py docs/briefs/BRIEF_introduction.md ... --out docs/briefs/pdf

Handles what the briefs use: headings, paragraphs, bullet and numbered lists, tables, bold, links and
horizontal rules. Inline code loses its backticks. Characters outside Latin-1 are replaced by plain
ones. Plain styling on purpose; the text is the point."""
import argparse
import re
from pathlib import Path

from fpdf import FPDF

REPLACE = {"–": "-", "—": "-", "−": "-", "≥": ">=", "≤": "<=", "×": "x",
           "→": "->", "←": "<-", "“": '"', "”": '"', "‘": "'", "’": "'",
           "…": "...", "•": "-", "≈": "~", " ": " "}


def clean(text: str) -> str:
    """Plain Latin-1 text: no backticks, links as 'text (url)', special characters replaced."""
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text).replace("`", "")
    for a, b in REPLACE.items():
        text = text.replace(a, b)
    return text.encode("latin-1", "replace").decode("latin-1")


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


class Brief(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", size=7)
        self.cell(0, 6, f"{self.title_line}  -  page {self.page_no()}", align="C")

    title_line = ""


def render(markdown: str, out_path: Path) -> int:
    """Write the PDF and return the number of pages."""
    pdf = Brief(format="Letter")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, margin=16)
    lines = markdown.split("\n")
    pdf.title_line = clean(lines[0].lstrip("# ").strip())[:90]
    pdf.add_page()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|$", lines[i]):
                    rows.append(split_row(lines[i]))
                i += 1
            pdf.set_font("Helvetica", size=7.5)
            with pdf.table(text_align="LEFT", first_row_as_headings=True,
                           line_height=3.8) as table:
                for r in rows:
                    row = table.row()
                    for c in r:
                        row.cell(clean(c).replace("**", ""))
            pdf.ln(2)
            continue
        i += 1
        stripped = line.strip()
        if not stripped:
            pdf.ln(2)
        elif stripped == "---":
            pdf.set_draw_color(160, 160, 160)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(3)
        elif stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            size = {1: 15, 2: 12, 3: 10.5}.get(level, 10)
            pdf.ln(2)
            pdf.set_font("Helvetica", style="B", size=size)
            pdf.multi_cell(0, size * 0.5, clean(stripped.lstrip("# ").strip()), new_x="LMARGIN",
                           new_y="NEXT")
            pdf.ln(1)
        else:
            pdf.set_font("Helvetica", size=9)
            body = clean(line.rstrip())
            indent = len(line) - len(line.lstrip())
            pdf.set_x(pdf.l_margin + (4 if indent else 0))
            if re.match(r"^\s*([-*]|\d+\.)\s", line):
                body = re.sub(r"^\s*[-*]\s", "- ", body)
            pdf.multi_cell(0, 4.4, body.strip(), markdown=True, new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(out_path))
    return pdf.page_no()


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("briefs", nargs="+")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for b in args.briefs:
        src = Path(b)
        pages = render(src.read_text(encoding="utf-8"), out / (src.stem + ".pdf"))
        print(f"wrote {out / (src.stem + '.pdf')} ({pages} pages)")


if __name__ == "__main__":
    main()
