r"""Check that every number in a brief appears in a file the brief names.

    python scripts/check_brief_numbers.py docs/briefs/BRIEF_*.md

A brief names its sources as backticked file paths. For each number in the brief (7.0%, 15,390, 0.6 ...):
- LINE: it appears in a file named on the same line (the strong check);
- BRIEF: it appears in a file named elsewhere in the brief (weaker: right number, source named elsewhere);
- MISSING: it appears in none of them. A brief with a MISSING number fails.
Also fails when a named file does not exist. A number is waived with a trailing marker
`<!--n: reason-->` on its line; waivers are listed. Not counted as numbers: dates, section and page
references, list markers, identifiers such as H4, R1, E1, v2, p95, and digits inside file paths.
This checks that a number is present in the source file; it cannot check that it is the right number
for the sentence. Reading the brief against its sources is still needed."""
import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?%?")
PATH_EXT = r"(?:md|yaml|yml|json|jsonl|py|txt|bib|tex|csv|toml|pdf|png)"
PATH = re.compile(rf"`([\w./\-]+\.{PATH_EXT})`")
WAIVER = re.compile(r"<!--n:\s*(.*?)\s*-->")
STRIP = [re.compile(p) for p in (
    r"`[^`]*`",                                          # code spans (paths, identifiers)
    r"\b\d{4}-\d{2}-\d{2}\b",                            # dates
    r"(?i)\bsections?\s+[\d.]+(?:\s*(?:,|and|to)\s*[\d.]+)*",
    r"(?i)§\s*[\d.]+",
    r"(?i)[\d.]+\s*(?:pages?|pp?\.)\b",
    r"(?i)\b(?:pages?|pp?\.|figures?|tables?|fig\.|eq\.|section)\s+[\d.]+(?:\s*(?:,|and|to)\s*[\d.]+)*",
    r"^\s*\d+\.\s",                                      # numbered list markers
    r"^#+\s*\d+\.\s",                                    # numbered headings
)]


@dataclass
class Report:
    brief: str
    line: int = 0
    ok_line: int = 0
    ok_brief: list = field(default_factory=list)
    missing: list = field(default_factory=list)
    waived: list = field(default_factory=list)
    bad_files: list = field(default_factory=list)

    @property
    def total(self) -> int:
        return self.ok_line + len(self.ok_brief) + len(self.missing) + len(self.waived)


def normal(text: str) -> str:
    """File text with thousands separators removed, so 15,390 and 15390 are the same."""
    return re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)


def numbers_in(line: str) -> list[str]:
    for pat in STRIP:
        line = pat.sub(" ", line)
    # a comma after a number ("338, 358 and 345") is punctuation, not a thousands separator
    return [m.group(0).replace(",%", "%").rstrip(",") for m in NUMBER.finditer(line)]


def present(num: str, text: str) -> bool:
    core = normal(num).rstrip("%")
    return re.search(rf"(?<![\d.]){re.escape(core)}(?!\d)(?!\.\d)", text) is not None


def check_brief(path: Path, root: Path = ROOT) -> Report:
    rep = Report(path.name)
    lines = path.read_text(encoding="utf-8").split("\n")
    cache: dict[str, str | None] = {}

    def content(rel: str) -> str | None:
        if rel not in cache:
            f = root / rel
            cache[rel] = normal(f.read_text(encoding="utf-8", errors="replace")) if f.is_file() else None
        return cache[rel]

    all_files = sorted({m for ln in lines for m in PATH.findall(ln)})
    rep.bad_files = [f for f in all_files if content(f) is None]
    texts = [content(f) for f in all_files if content(f) is not None]
    for n, line in enumerate(lines, start=1):
        waiver = WAIVER.search(line)
        line_files = [content(f) for f in PATH.findall(line) if content(f) is not None]
        for num in numbers_in(WAIVER.sub("", line)):
            rep.line += 1
            if waiver:
                rep.waived.append((n, num, waiver.group(1)))
            elif any(present(num, t) for t in line_files):
                rep.ok_line += 1
            elif any(present(num, t) for t in texts):
                rep.ok_brief.append((n, num))
            else:
                rep.missing.append((n, num, line.strip()[:90]))
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("briefs", nargs="+")
    args = ap.parse_args(argv)
    failed = False
    for b in args.briefs:
        rep = check_brief(Path(b))
        print(f"{rep.brief}: {rep.total} numbers; {rep.ok_line} found in a file named on the same line, "
              f"{len(rep.ok_brief)} found in a file named elsewhere in the brief, "
              f"{len(rep.waived)} waived, {len(rep.missing)} MISSING; "
              f"{len(rep.bad_files)} named files not found")
        for f in rep.bad_files:
            print(f"    NAMED FILE NOT FOUND: {f}")
        for n, num, text in rep.missing:
            print(f"    MISSING line {n}: {num}   | {text}")
        for n, num, why in rep.waived:
            print(f"    WAIVED line {n}: {num} ({why})")
        failed |= bool(rep.missing or rep.bad_files)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
