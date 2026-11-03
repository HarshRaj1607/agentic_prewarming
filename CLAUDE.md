# CLAUDE.md

This repo is a student research project: plan-based prewarming for MCP tools on FaaS (emulated).

Before doing anything:
1. Read `PROJECT_BRIEF.md` (context and rules in section 10), `SPEC.md` (how to do each step), and `SPRINT.md` (what to do now).
2. Do only the top unfinished session card in `SPRINT.md`. Do not start the next card.
3. Run every "Done when" check for that step. If a check fails twice, stop and write a blocker in `SPRINT.md`.
4. Do not add features, policies or formulas that are not in `SPEC.md`. Put ideas in the `SPRINT.md` backlog.
5. Never invent numbers, citations or results. Label emulated results as emulated.
6. Secrets come from environment variables only (see `.env.example`). Never commit keys.
7. Before stopping, update `SPRINT.md` (status board, session log, handoff note) and tell the human what to commit.

## Working mode (agreed with Harsh)

Goal: finish a first version, even if imperfect. Build carefully, one card at a time. Harsh owns the work, so he makes the design decisions; you do the building.

1. At the start of each card, state your plan in plain words: the approach, any design choices with options and your recommendation, and what you will produce. Stop and wait for Harsh's go-ahead before writing code. Keep choices few and clear.
2. After approval, build, test and fix on your own. Do not ask about small details; pick the simple option and log it.
3. Log every non-trivial choice in `docs/decisions.md` (date, choice, reason, alternative considered).
4. Review points where Harsh must look before you continue: apps and tasks (SC-03); the Planner prompt (SC-04); emulator tests T1 to T8 and one trace walked through by hand (SC-05); the `plan_score` code (SC-06); `PREREG.md` (SC-07); the E0 and E1 reports. At these, show the thing and explain it simply, then wait.
5. Write simple, readable code. Short functions, clear names, comments that explain why. Harsh should be able to read it.
6. Check carefully: run the tests, show the output, and say plainly what you did not verify. Do not claim a check passed unless you ran it.

## Team mode

Three people work here. Harsh owns SC-04, E0, `plan_score`, `PREREG.md` and `SPRINT.md`. Nikhil owns the emulator and the baseline policies (`docs/team/NIKHIL.md`). Ishita owns task expansion, reading notes and the weekly status (`docs/team/ISHITA.md`). See `CONTRIBUTING.md` for the full rules.

- Everyone works on their own branch named `<name>/<topic>`, never directly on `main`, and opens a pull request for Harsh to review.
- If the git user is not Harsh, do not edit `SPRINT.md`. Write the handoff in `docs/team/<name>_log.md` instead.
- Do only the cards assigned to the person you are working with (this replaces "top unfinished card" in the list above when that person is not Harsh).
