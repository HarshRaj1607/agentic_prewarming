### 2026-11-11, card IS-02, Ishita
- Done: Added `scripts/trace_report.py` to summarize the main JSONL trace corpus by model, app, base task id, failed trace, Planner iteration count, and tool-call length. Added a focused tiny-corpus test.
- Checks run and results: The report matched the data card totals: 168 traces, 120/48 by model, 56 per app, 24 task ids with 7 traces each, 10 failed traces, and 23 traces with more than one Planner iteration. `make lint` passed and `make test` passed with 116 tests.
- Files changed: `scripts/trace_report.py`, `tests/test_trace_report.py`, `docs/team/ishita_log.md`.
- Surprises or problems: The trace schema has no failure-reason field, so failed rows explicitly report `not recorded in trace schema (completed=false)` rather than guessing a cause.
- Handoff: Run `python scripts/trace_report.py` from the repository root. IS-02 is ready for review on branch `ishita/trace-report`.