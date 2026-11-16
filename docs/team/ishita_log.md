### 2026-11-11, card IS-01, Ishita
- Done: Cloned the repository into a separate empty directory and followed the README. Added setup and validation instructions, including the GNU Make prerequisite and the Windows installation hint.
- Checks run and results: After installing GNU Make and running `make setup`, `make lint` passed, `make test` passed with 115 tests, and `make mcp-smoke` passed with 12/12 tools across 5 servers.
- Files changed: `README.md`, `docs/team/ishita_log.md`.
- Surprises or problems: The original README had no setup commands. `make` was not initially available on Windows; the clean clone could not run the required targets until GNU Make was installed. Setuptools emitted a deprecation warning for the `project.license` table during setup, but installation succeeded.
- Handoff: IS-01 is complete on branch `ishita/fresh-clone`. Harsh should review the README change before merge. No code behavior was changed.

### 2026-11-11, card IS-02, Ishita
- Done: Added `scripts/trace_report.py` to summarize the main JSONL trace corpus by model, app, base task id, failed trace, Planner iteration count, and tool-call length. Added a focused tiny-corpus test.
- Checks run and results: The report matched the data card totals: 168 traces, 120/48 by model, 56 per app, 24 task ids with 7 traces each, 10 failed traces, and 23 traces with more than one Planner iteration. `make lint` passed and `make test` passed with 116 tests.
- Files changed: `scripts/trace_report.py`, `tests/test_trace_report.py`, `docs/team/ishita_log.md`.
- Surprises or problems: The trace schema has no failure-reason field, so failed rows explicitly report `not recorded in trace schema (completed=false)` rather than guessing a cause.
- Handoff: Run `python scripts/trace_report.py` from the repository root. IS-02 is ready for review on branch `ishita/trace-report`.

### 2026-11-11, card IS-04, Ishita
- Done: Added `docs/venues.md` with official deadline and format information for ICPE 2027 Emerging Research and Posters/Demos, WoAIS at DEBS 2027, HiPC 2027 SRS, and the AAAI-27 workshop program as an additional AI-workshop candidate.
- Checks run and results: Verified the listed pages on 2026-11-11. Unpublished 2027 dates and page limits are marked `not announced`; no prior-year dates were copied into the 2027 rows.
- Files changed: `docs/venues.md`, `docs/team/ishita_log.md`.
- Surprises or problems: The HiPC official site still shows the 2026 edition, so its 2027 SRS deadline and length are not announced. The AAAI row is a program-level candidate, not a selected agent workshop; its individual requirements vary.
- Handoff: IS-04 is ready for review on branch `ishita/venues`.

### 2026-11-11, card IS-05, Ishita
- Done: Added `paper/refs.bib` with 16 unique entries covering the papers named in `docs/novelty_check.md` and PROJECT_BRIEF.md section 5, including the previously unresolved Xanadu and TPDS 2023 entries.
- Checks run and results: Verified titles, authors, venues/years, DOI or arXiv links against official publisher, DOI, or arXiv records where available. No unresolved entries required a TODO placeholder.
- Files changed: `paper/refs.bib`, `docs/team/ishita_log.md`.
- Surprises or problems: The PASTE paper is cited by its arXiv record as `Parallelizing Tool Execution and LLM Generation for Low-Latency Agent Serving`; the short name PASTE is not used as the title there.
- Handoff: IS-05 is ready for review on branch `ishita/refs`.

### 2026-11-11, card IS-06, Ishita
- Done: Added a generic two-column LaTeX paper skeleton with all requested section headings, linked `paper/refs.bib`, and added a `make paper` target.
- Checks run and results: Installed MiKTeX, ran `make paper` successfully, and generated a two-page `paper/main.pdf` containing all requested headings and the bibliography.
- Files changed: `paper/main.tex`, `Makefile`, `.gitignore`, `docs/team/ishita_log.md`.
- Surprises or problems: No LaTeX compiler was initially installed. MiKTeX emitted its update-check warning and normal underfull-box warnings, but `make paper` exited 0.
- Handoff: IS-06 is ready for build validation on branch `ishita/paper-skeleton`, based on `origin/ishita/refs`.

### 2026-11-15, card IS-03, Ishita
- Done: Independently recomputed E0 set coverage and off-plan calls with `scripts/e0_check.py`, matching each tool call to the plan with the same Planner `iteration`.
- Checks run and results: Independent result was 485 of 492 covered calls (`0.986`) and 52 of 492 off-plan calls. The report states 0.986 coverage and 52 of 492 off-plan calls; the numbers match. `make lint` passed, and `make test` passed with 116 tests.
- Files changed: `scripts/e0_check.py`, `tests/test_e0_check.py`, `docs/team/ishita_log.md`.
- Surprises or problems: The report did not explicitly state the iteration rule for coverage, so Harsh confirmed matching each call to its same-iteration plan before implementation.
- Handoff: The independent E0 check is ready for review on branch `ishita/e0-check`.