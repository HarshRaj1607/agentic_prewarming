# Ishita: spec from here on (checks, setup, references, paper plumbing)

Project: plan-based prewarming for MCP tools on FaaS (emulated). Repo: https://github.com/HarshRaj1607/agentic_prewarming
This file replaces the task-expansion and reading-notes cards in `docs/team/ISHITA.md`. The tasks were already expanded (24 tasks), and the paper reading is handled later by Harsh. Put this file in the repo as `docs/team/ISHITA_SPEC.md`.

Your cards are small, well-defined and have a clear "done when". None needs paper-reading expertise.

## Rules

- Branch `ishita/<topic>`, never `main`. One pull request per card. Harsh reviews and merges.
- Do not edit `SPRINT.md`. After each card, add a short entry to `docs/team/ishita_log.md`: what you did, what you did not check, anything odd.
- Never invent numbers, dates or citations. If you cannot find something, write TODO and say so.
- Stuck for more than an hour? Message Harsh. A clear question is a good result.
- No API key is needed for any card. Do not use LLM calls.

## Read first (15 min)

`README.md`, `CONTRIBUTING.md`, and the "Counts" table in `data/traces/main/DATA_CARD.md`.

## Cards

### IS-01. Fresh-clone test (about 1.5 h)
Branch `ishita/fresh-clone`.
- Do: on your own machine, clone the repo into an empty folder and follow `README.md` exactly as written. Run `make lint`, `make test` and `make mcp-smoke`. Write down every step that failed, was unclear or was missing.
- Output: fix `README.md` where it is wrong or unclear, and list anything you could not fix in the log.
- Done when: a person who has never seen the repo could set it up from the README alone, and `make test` passes on your machine.

### IS-02. Trace sanity report (about 2 h)
Branch `ishita/trace-report`.
- Do: write `scripts/trace_report.py` that reads `data/traces/main/*.jsonl` and prints: number of traces per model, per app and per task id; the 10 failed traces with their task ids and failure reasons; traces with more than one Planner iteration; the 5 longest tasks by tool-call count.
- Compare the totals with `data/traces/main/DATA_CARD.md`. If any number differs, report it to Harsh.
- Done when: the script runs from the repo root, its totals match the data card (or the differences are explained), and a test checks the counting on a tiny hand-made trace file.

### IS-03. Independent check of the E0 numbers (about 3 h)
Branch `ishita/e0-check`. Depends on: Harsh has pushed `reports/e0.md` to `main`.
- Do: without using Harsh's E0 code, write a short script that recomputes two things from the raw traces: set coverage (the share of executed tools that were in the plan) and the number of tool calls that exceed the planned count. Compare with `reports/e0.md`.
- Done when: your numbers match the report, or the difference is written down for Harsh with the trace ids that cause it.

### IS-04. Venue deadlines (about 1.5 h)
Branch `ishita/venues`.
- Do: find the submission dates for these and put them in `docs/venues.md` as a table, with the page link and the date you checked: ICPE 2027 (poster and emerging-research tracks), WoAIS 2027 at DEBS, HiPC 2027 Student Research Symposium, and any workshop on serverless or AI agents that fits the period Jan to Jun 2027. Columns: venue, track, paper length, deadline, link, date checked, notes.
- If a date is not published yet, write "not announced" and the page you checked. Do not guess.
- Done when: every row has a link and a checked date.

### IS-05. Reference list (about 2 h)
Branch `ishita/refs`.
- Do: create `paper/refs.bib` with one entry for each paper in the reference table in `docs/novelty_check.md` and in `PROJECT_BRIEF.md` section 5. Use the title, authors, venue, year and link as given on the publisher or arXiv page. You do not need to read the papers.
- Done when: every paper in those two tables has an entry, and entries you could not find are marked with `note = {TODO: not found}`.

### IS-06. Paper skeleton (about 2.5 h)
Branch `ishita/paper-skeleton`. Depends on: nothing, but do it after IS-01 to IS-05.
- Do: set up a LaTeX project in `paper/` with a standard two-column template (Harsh will confirm the venue template later), these empty sections: Abstract, Introduction, Background, Method, Experimental Setup, Results, Limitations, Related Work, Conclusion, plus `refs.bib` linked. Add `make paper` that builds the PDF.
- Done when: `make paper` produces a PDF on your machine with all section headings and no errors.

### IS-07. Figures and tables from reports (about 3 h each; later)
Blocked until E1 is run. Harsh will send the report files and a plotting template then.

## Weekly status

Every Friday, add to `docs/team/ishita_log.md` a 5-line status: done this week, in progress, blocked, next week, and anything Harsh should decide. Harsh uses it for the update to the mentor.

## Order

IS-01 and IS-04 first (they need nothing). Then IS-02, IS-05, IS-06. IS-03 when Harsh says E0 is on `main`. Rough target: IS-01, IS-02, IS-04 and IS-05 done in 2 to 3 working days.
