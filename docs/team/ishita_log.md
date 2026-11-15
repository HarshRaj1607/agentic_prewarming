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