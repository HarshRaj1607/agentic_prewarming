### 2026-11-15, card IS-03, Ishita
- Done: Independently recomputed E0 set coverage and off-plan calls with `scripts/e0_check.py`, matching each tool call to the plan with the same Planner `iteration`.
- Checks run and results: Independent result was 485 of 492 covered calls (`0.986`) and 52 of 492 off-plan calls. The report states 0.986 coverage and 52 of 492 off-plan calls; the numbers match. `make lint` passed, and `make test` passed with 116 tests.
- Files changed: `scripts/e0_check.py`, `tests/test_e0_check.py`, `docs/team/ishita_log.md`.
- Surprises or problems: The report did not explicitly state the iteration rule for coverage, so Harsh confirmed matching each call to its same-iteration plan before implementation.
- Handoff: The independent E0 check is ready for review on branch `ishita/e0-check`.