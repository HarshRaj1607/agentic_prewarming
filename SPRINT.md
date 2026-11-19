# SPRINT

Project: Plan-Based Prewarming for MCP Tools on FaaS. Read `PROJECT_BRIEF.md` and `SPEC.md` first.
This file is the working state. Update it at the end of every session. Last updated: 2026-11-19 (sixth entry).

## 1. How to run a session

1. Read the top unfinished card in section 3.
2. Check its dependencies and the blockers in section 5. If blocked, write that in the log and stop.
3. Do the step named on the card, using the definition in `SPEC.md`. Produce the listed outputs at the listed paths.
4. Run the "Done when" checks. A card is done only when all pass.
5. Update section 4 (status), section 7 (log) and, if needed, section 5, then stop.

Stop and ask the human when: a check fails twice; the LLM budget cap would be exceeded; a paper or page cannot be opened; any rule in `PROJECT_BRIEF.md` section 10 would be broken.

## 2. Current sprint

Sprint 1: 2026-11-02 to 2026-11-08 (moved from Oct 27 to Nov 2 on 2026-11-01). Goal: build everything and run E0, E1 and E2, so that tables and figures exist for the paper draft.

Exit criteria:
- S0 to S6 done; `reports/e0.md`, `reports/e1.md`, `reports/e2.md` exist.
- `PREREG.md` committed and tagged `prereg-v1` before E1 ran.

Next week (Nov 9 to 15): write the first version of the paper from the reports. Then compare it with venue standards, list what is missing or should change, and do fixing rounds.

Reality check: a week is tight alongside classes. If behind, cut scope in this order: tasks per app (20 instead of 30 traces), seeds (15 instead of 30), E2 ablations A6 and A7. Do not cut E0, the tests, or `PREREG.md`.

## 3. Session cards

Suggested schedule: Mon Nov 2 SC-01, SC-02; Tue 3 SC-03; Wed 4 SC-04 and start SC-05; Thu 5 finish SC-05, SC-06; Fri 6 SC-07 (freeze, then E1); Sat 7 SC-08 (E2); Sun 8 buffer and SC-09.

### SC-01. Send the plan to the mentor (Human, 30 min)
- Owner: Harsh.
- Do: send the proctor document and the title-and-abstract document. Ask the questions in the proctor document. Mentor feedback is welcome but does not block building.
- Done when: sent; any reply is noted in the log.

### SC-02. Repository, constants, FAME license (Agent, about 2 h)
- Owner: Harsh. Step: S0. Depends on: none.
- Done when: the S0 checks in `SPEC.md` pass.

### SC-03. Local MCP servers and apps (Agent, 1.5 to 2 h)
- Step: S1. Depends on: SC-02.
- Owner: Harsh.
- Done when: the S1 checks pass (`make mcp-smoke`, 5 servers, 12 tools, 3 apps with 5 tasks each).

### SC-03b. More tasks (Agent or human, about 1 h)
- Owner: Ishita. Branch: `ishita/tasks`. Step: S1 extension. Depends on: SC-03.
- Do: add about 3 tasks per app in `config/apps.yaml` (one long with 4 to 6 tool calls, one ambiguous, one failure-prone, for example a search that can come back empty). Harsh reads the new queries before the full corpus run. If this is not merged by then, Harsh asks the agent to add them.
- Done when: `make mcp-smoke` and `make lint && make test` pass, and Harsh has read the new queries.

### SC-04. Agent runner and trace corpus (Agent plus API spend, about 3 h)
- Owner: Harsh. Step: S2. Depends on: SC-03. Needs blocker B1 cleared (API key, model id, spend cap). B1 cleared 2026-11-04 (`.env` set up).
- Done when: the S2 checks pass (30 completed traces, 3 apps, 100 tool calls, spend within cap).

### SC-05. Emulator (Agent, about 3 h)
- Owner: Nikhil. Branch: `nikhil/emulator`. Step: S4. Depends on: SC-02. Can run in parallel with SC-03 and SC-04.
- NOTE for Nikhil (from Harsh, 2026-11-05): real traces contain simultaneous (parallel) tool calls (in the pilot, 26 of 118 tool calls overlap another call of the same task; see `data/DATA_CARD.md`). When the Actor asks for several independent tools in one turn, their tool steps overlap in time (same issue time, different end times). The emulator must handle several in-flight calls of one task at once (see SPEC T3 for two simultaneous calls) and must not assume one tool step at a time. Steps in a trace are sorted by start time, not by end time.
- Done when: the S4 checks pass (tests T1 to T8, speed target).

### SC-06. E0 report and policies (Agent, about 3 h)
- Owner: Harsh for E0 (S3) and `plan_score`; Nikhil for the baseline policies (S5; branch `nikhil/policies`, after the emulator is merged).
- Steps: S3 (depends on SC-04) and S5 (depends on SC-05 and SC-04).
- Done when: the S3 and S5 checks pass. Harsh reads `reports/e0.md` and notes any concern in the log.

### SC-07. Freeze and run E1 (Agent, 2 h plus compute)
- Owner: Harsh. Step: S6, first half. Depends on: SC-06.
- Do: write `PREREG.md`, Harsh checks it, commit, tag `prereg-v1`. Then run E1.
- Done when: `reports/e1.md` exists and passes the S6 checks.

### SC-08. Run E2 ablations (Agent, 1.5 h plus compute)
- Owner: Harsh. Step: S6, second half. Depends on: SC-07.
- Done when: `reports/e2.md` exists and passes the S6 checks.

### SC-09. Results summary (Agent, 1 h)
- Owner: Harsh (not specified in the team pack; assumed). Step: S7. Depends on: SC-08.
- Done when: the S7 checks pass. Hand the one-page results and figures to Harsh for the paper draft.

### Ishita's cards IS-01 to IS-07 (replaces the old Reading notes card)
- Owner: Ishita. Defined in `docs/team/ISHITA_SPEC.md`: fresh-clone test, trace sanity report, independent check of the E0 numbers, venue deadlines, reference list, paper skeleton, figures later. No paper reading; Harsh handles that later. Independent of the cards above, except IS-03 (needs `reports/e0.md` on `main`, done) and IS-07 (needs E1).

## 4. Status board

| Step | Title | Status | Card | Owner |
| --- | --- | --- | --- | --- |
| S0 | Repository and constants | done | SC-02 | Harsh |
| S1 | Local MCP servers and apps | done (pending Harsh's review of apps and tasks) | SC-03 | Harsh |
| S1 | More tasks | done by the agent on 2026-11-05 (Harsh decided not to wait) | SC-03b | Ishita (done by agent) |
| S2 | Agent runner and trace corpus | done | SC-04 | Harsh |
| S3 | E0 report | done, merged to `main` on 2026-11-09 (`reports/e0.md`); Harsh read it: looks good | SC-06 | Harsh |
| S4 | Emulator | done, merged to `main` locally on 2026-11-06 without an external review (no pull request; Nikhil did not review it) | SC-05 | Nikhil's card, done by agent |
| S5 | Policies | todo. Baselines and split: Nikhil, cards NK-01 to NK-07 in `docs/team/NIKHIL_SPEC.md` (design decisions D1 to D5 in `docs/decisions.md`); `plan_score`: Harsh, plan awaiting his go. Emulator support for `all_merged` is on branch `harsh/merged-routing` | SC-06 | Nikhil (baselines), Harsh (`plan_score`) |
| S6 | Freeze, then run E1 and E2 | todo | SC-07, SC-08 | Harsh |
| S7 | Results summary | todo | SC-09 | Harsh |
| n/a | Section briefs, previews and diagrams for the paper | merged (PR #12); roles and a provisional 6-page budget added 2026-11-19 on `harsh/briefs-roles`, awaiting Harsh's review | `docs/briefs/README.md` | Harsh (briefs), Ma'am (Methodology, Literature Survey), Ishita (Introduction, citation checks), Nikhil (diagram restyle, if he responds) |
| n/a | IS-01 to IS-07 (checks, setup, references, paper plumbing) | todo | `docs/team/ISHITA_SPEC.md` | Ishita |

Status values: todo, in progress, done, blocked.

## 5. Blockers and open questions

| Id | Item | Owner | Blocks | Status |
| --- | --- | --- | --- | --- |
| B1 | LLM API key and a cheap model id, set as environment variables; confirm the spend cap. Cleared 2026-11-04: `.env` has key, `claude-haiku-5-5`, cap 10 USD (changed from the 5 USD default) | Harsh | SC-04 | cleared |
| B2 | Mentor feedback on the plan (optional for building) | Harsh, mentor | nothing | open |
| B3 | FAME repository license and whether it ships usable tools or traces. SC-02: repo URL returned 404, could not verify; SC-03 must not rely on FAME tools | Agent at SC-02 | SC-03 | open (could not verify) |
| B4 | Venue deadlines (ICPE, WoAIS) | Agent, before December | submission plan | open |
| B5 | Mentor's name, authorship expectations, which venue counts | Harsh | paper planning | open |

AWS credits are not needed and are not tracked as a blocker.

## 6. Backlog (after the experiments; do not start before the first draft exists)

- Positioning against prior work: full reads of SpecBox, PASTE, Xanadu, Lin 2023, ORION, WiseFuse, Provuse; proper search log; decide what can and cannot be claimed. Start from `docs/novelty_check.md`.
- Check "From Plan to Action: How Well Do Agents Follow the Plan?" (arXiv 2604.12147); its page did not load.
- Compare the draft against target-venue standards; list what is missing or should change.
- Extra ideas, formulas and policy variants (for example a fancier drift model, fusion plus prewarming together).
- Set-based drift rule for `plan_score` (added 2026-11-09): SPEC counts a repeat of a planned tool beyond its planned count as drift (multiset rule). E0 shows repeats are most of the drift (set coverage 0.986, multiset 0.894), so test a variant where only a tool absent from the plan counts as drift. Post-hoc variant only, after E1 and E2; not in `PREREG.md`.
- App-aware history (added 2026-11-09): the shared Markov model (`src/pwarm/policies/markov.py`) is one table over all 12 tools and mixes the three apps, which share `calc` and `chart` tools. Condition the history on the task's app. Affects `plan_score` and `history_only` alike; not in SPEC, so only after the first results.
- Cost test at the smallest cold start (added 2026-11-09): `p` is at most 1, so with `c_ms = 100` nothing is prewarmed at a 100 ms cold start (`plan_score` then equals `all_separate`). SPEC is kept as written for E1; the consequence is logged in `docs/decisions.md`. Consider a cost threshold that scales with the cold start, as a labelled post-hoc variant.
- What distinguishes the gaining tasks (added 2026-11-19): in the E1-v2 post-hoc table (`reports/e1_v2_post_hoc.md`) a few tasks carry almost all of the `plan_width` gain, their parallel shares are mixed (27% to 67%) and several tasks with a similar share do not change. The cause is not identified. A question for later, not an experiment of this paper; the fresh tasks were used once, so any test of an answer needs new tasks or a labelled post-hoc analysis.
- Optional real-Lambda validation if credits ever appear.
- 2-page HiPC 2027 SRS version, workshop version, arXiv.

## 7. Session log (append only, newest last)

Entry format:

```
### YYYY-MM-DD, card SC-xx, who (human or agent name)
- Done: ...
- Checks run and results: ...
- Files changed: ...
- Surprises or problems: ...
- Handoff: what the next session needs to know
```

### 2026-10-23, planning, Claude with Harsh
- Done: direction chosen (plan-based prewarming); metric chosen (p95 tool-call latency, cost as guardrail); venues surveyed; proctor document and the three project files written.
- Surprises or problems: the later FAME version already covers async execution. LLM spend is most of the cost in FAME, so cost is a guardrail, not the objective.

### 2026-10-26, simplification, Claude with Harsh
- Done: an abstract-level search found SpecBox (Aug 2026), which already warms MCP tool sandboxes during LLM generation. Decision: keep the plan-based idea, make no novelty claim yet, cite SpecBox as closest work, postpone positioning until after the first draft. Simplified all three files: 8 policies (added `history_only` and `plan_score`, dropped `coinvoke_group`, JIT variant and others), 3 experiments (E0, E1, E2), 8 steps, no human gates except a `PREREG.md` freeze. Background notes in `docs/novelty_check.md`.
- Checks run and results: no code or experiments yet.
- Handoff: start with SC-01 and SC-02 on Tue Oct 27. Clear B1 (API key, model, cap) before SC-04.

### 2026-11-01, re-plan, Claude with Harsh
- Done: the Oct 27 to Nov 2 sprint did not start, so Sprint 1 moved to Nov 2 to Nov 8 and the first draft to Nov 9 to 15. Prepared the starter folder (these three files, `CLAUDE.md`, `.gitignore`, `.env.example`, `docs/novelty_check.md`). Decided to build in the Claude Code CLI on Harsh's laptop, one card per session.
- Checks run and results: none; no code yet.
- Handoff: start with SC-01 (human) and SC-02 on Mon Nov 2. Clear B1 (API key, model id, spend cap) before SC-04.

### 2026-11-01, card SC-02, agent (Claude)
- Done: git repo initialised (commit of starter files); skeleton (`pyproject.toml`, `Makefile`, `LICENSE` MIT, CI file, `src/pwarm/*` packages, `tests/`); `config/constants.yaml`; `docs/decisions.md`; GNU Make installed via winget.
- Checks run and results: `make setup`, `make lint` ("All checks passed"), `make test` (7 passed) on the working copy. Clean-clone run: see the next line if added.
- Files changed: see commit.
- Surprises or problems: FAME repo URL gave 404, license "could not verify" (B3). No ap-south-1 price table found; used us-east-1. 1 ms billing granularity not confirmed on the page. SPEC tension about sweeping all assumption rows in E1 (see `docs/decisions.md`).
- Handoff: next card SC-03. Needs `make` on PATH (see decisions.md item 2).

Next card: SC-03
State: S0 done. Constants have assumption ranges; LLM price rows are gpt-4o-mini placeholders until B1.
Open risks: FAME tools unavailable (B3); sweep scope for non-grid assumptions undecided.
Needs from human: decide the sweep question; clear B1 before SC-04.
Do not forget: add GnuWin32 bin to PATH.

### 2026-11-02, card SC-03, agent (Claude)
- Done: 5 local MCP servers (12 tools), `config/apps.yaml` (3 apps, 5 tasks each), smoke runner, tests, decisions and license table in `docs/decisions.md`.
- Checks run and results: `make mcp-smoke` 12/12 tools ok; `make lint`, `make test` see below in the final run (10 tests).
- Files changed: `src/pwarm/mcp_local/**`, `config/apps.yaml`, `tests/test_apps.py`, `Makefile`, `pyproject.toml` (added `mcp` dependency), `docs/decisions.md`.
- Surprises or problems: `mcp` 2.x breaks FastMCP, pinned `<2`. Papers and logs are synthetic by design.
- Handoff: Review point: Harsh must read the apps and tasks (SC-03 review) before SC-04.

Next card: SC-04 (after Harsh reviews apps and tasks)
State: S1 done. Tasks are in `config/apps.yaml`.
Open risks: B1 (API key, model id, cap) still open and blocks SC-04.
Needs from human: review tasks; clear B1.
Do not forget: add GnuWin32 bin to PATH for `make`.

### 2026-11-04, team setup and SC-03 review, agent (Claude) with Harsh
- Done: Harsh reviewed the 15 tasks: keep them as a base. They are short (1 to 3 tool calls), so Ishita adds about 3 per app (SC-03b: one long, one ambiguous, one failure-prone); if not merged before the full corpus run, Harsh asks the agent to add them. Team pack added: `CONTRIBUTING.md`, `docs/team/NIKHIL.md`, `docs/team/ISHITA.md`, empty `nikhil_log.md` and `ishita_log.md`; "Team mode" section in `CLAUDE.md`; Owner column and cards SC-03b and Reading notes in this file. B1 cleared; spend cap is 10 USD (was 5).
- Checks run and results: none needed (docs only); `.env` checked for key present (not printed), model id, cap.
- Surprises or problems: `LLM_MODEL_ID` in `.env` has a leading space after `=`; the loader must strip it. Nikhil and Ishita are not yet added as GitHub contributors.
- Handoff: next is SC-04 plan for Harsh's go-ahead.

### 2026-11-04, card SC-04 (first half), agent (Claude)
- Done: runner in `src/pwarm/agent/` (Planner, Actor, Evaluator, MCP pool, budget ledger, `FakeLLM`), `schemas/trace.schema.json`, tests, CLI `python -m pwarm.agent.run`. Ran the 5 smoke tasks with `claude-haiku-5-5`; traces in `data/traces/claude-haiku-5-5__smoke.jsonl`.
- Checks run and results: `make lint` clean, `make test` 22 passed (including cap abort before the API is called, and cumulative cap). Smoke: 5 of 5 traces completed and validate against the schema. Spend so far 0.0047 USD (includes one smoke attempt that crashed on a bug and was re-run).
- Surprises or problems: bug with parallel tool-call ordering (fixed, decisions item 9). `.env` uses `LLM_API_KEY`, not the SDK's own variable name; handled.
- Handoff: waiting for Harsh to approve the cost projection and the three prompts (`src/pwarm/agent/prompts.py`, plus the user-message templates in `loop.py`). Not run: the full corpus. Not done: `data/DATA_CARD.md`, the 30-trace and 100-tool-call checks.

Next card: SC-04 (second half)
State: runner done; smoke done; full corpus not run.
Open risks: the smoke tasks were short and the plan matched the executed tools every time, so the corpus may show little drift until Ishita's harder tasks (SC-03b) exist.
Needs from human: approve cost and prompts; say whether to wait for SC-03b tasks before the full run.
Do not forget: the ledger `runs/spend_ledger.jsonl` is local to this machine.

### 2026-11-05, card SC-04 (second part: pilot), agent (Claude)
- Done: Harsh approved the cost and the prompts unchanged. Ran the pilot: 15 tasks x 3 repetitions on `claude-haiku-5-5` into `data/traces/pilot/` (labelled pilot, not for results). Wrote `data/DATA_CARD.md` for the pilot with a script (`python -m pwarm.agent.data_card`). Smoke traces moved to `data/traces/smoke/`. Added `--out-dir` to the runner. Logged in `docs/decisions.md` that the paper must state that the Actor treats the plan as guidance. Added the parallel-calls note for Nikhil to SC-05.
- Checks run and results (all from the data card): 45 traces, 44 completed, 1 failed (research-3.r2, rejected by the Evaluator after 2 iterations), 118 tool calls, 0 failed tool calls, 3 apps, 4 traces with a second Planner iteration, 26 overlapping (parallel) tool calls. Spend: pilot 0.0390 USD, ledger total 0.0437 USD (includes smoke) of the 10 USD cap. Lint and tests: see the next entry if rerun.
- Surprises or problems: none new. Note `data/DATA_CARD.md` currently describes the pilot only; the main corpus will need its own card.
- Handoff: main corpus (5 repetitions Haiku, 2 repetitions `claude-sonnet-5-5`, into `data/traces/main/`) runs after Ishita's SC-03b tasks are merged. Show Harsh the projected cost first.

Next card: SC-04 (main corpus)
State: pilot done; main corpus not run.
Open risks: SC-03b not merged; until then no harder tasks.
Needs from human: merge SC-03b (or ask the agent to add the tasks); approve the projected cost.
Do not forget: pilot traces are not for results.

### 2026-11-05, card SC-03b, agent (Claude), instead of Ishita
- Done: added 9 tasks (3 per app: long, ambiguous, failure-prone) to `config/apps.yaml`; now 8 tasks per app, 24 in total. Harsh approved the queries.
- Checks run and results: `make lint` clean, `make test` 22 passed, `make mcp-smoke` 12/12 tools ok. The new tasks have not been run through the agent yet.
- Surprises or problems: possible merge conflict with `ishita/tasks` if she has started.
- Handoff: next is the main corpus (5 repetitions Haiku, 2 repetitions `claude-sonnet-5-5`, into `data/traces/main/`). Projected cost shown to Harsh first; wait for approval.

Next card: SC-04 (main corpus)
State: tasks ready (24); main corpus not run.
Open risks: new long tasks may cost more than the pilot mean; Sonnet token counts may differ from Haiku.
Needs from human: approve projected cost; tell Ishita SC-03b is done.
Do not forget: pilot and smoke traces are not for results.

### 2026-11-05, card SC-04 (main corpus), agent (Claude)
- Done: pushed 5 commits to GitHub (`origin/main`). Ran the main corpus into `data/traces/main/`: 24 tasks, 120 Haiku traces and 48 Sonnet 5.5 traces. Wrote `data/DATA_CARD.md` (script-generated) for it; pilot card moved to `data/traces/pilot/`.
- Checks run and results: all 218 trace lines (main, pilot, smoke) validate against `schemas/trace.schema.json`, start times monotonic, every trace has a plan (script run). Main: 158 of 168 completed, 3 apps, 492 tool calls, 175 overlapping (parallel) tool calls, 10 failures counted in the data card. Spend within cap: 0.9751 USD ledger total of 10 USD. Cap abort covered by tests (22 passed; lint clean).
- Surprises or problems: logs-8 failed in all 5 Haiku repetitions (no tool returns WARN lines), as designed. Failure-prone report-8 made no tool calls in the run checked. The ledger `runs/spend_ledger.jsonl` is local to this machine.
- Handoff: S2 done. Next card by order: SC-05 emulator (Nikhil's card; Harsh has said we do not wait). SC-06 (E0, policies) needs SC-05.

Next card: SC-05
State: S2 done, corpus in `data/traces/main/` (pilot and smoke not for results).
Open risks: parallel tool calls in traces (175 of 492); the paper must state the Actor treats the plan as guidance.
Needs from human: say who does SC-05 (agent or Nikhil); approve the plan when stated.
Do not forget: label emulated results as emulated.

### 2026-11-05, card SC-05 (built, awaiting review), agent (Claude), instead of Nikhil
- Done: emulator in `src/pwarm/emu/` on branch `harsh/emulator`: engine, types, layouts helper, tiny synthetic generator; tests T1 to T8 plus 14 extra checks in `tests/test_emulator.py`, written before the code. SPEC.md: one TICK line and ablation A8. Constants range for the merged multiplier is [1.0, 1.5, 2.0]. Memory sizes per server logged as an assumption in `config/apps.yaml` and `docs/decisions.md`. Oracle cost is never reported.
- Checks run and results: tests failed before the code existed (import error), then all 22 emulator tests pass; full suite 44 passed, `make lint` clean. Replay of 1,000 synthetic tasks takes 0.22 s (target under 10 s). Same seed gives byte-identical output (T7). Mutation checks: breaking the keep-alive boundary, the billing of init time, and the recorded-gap rule each made a test fail. One real trace (report-3.r0, Haiku) walked through by hand: timings and costs match a hand calculation.
- Not verified: behaviour with the real policies (SC-06); that dilation matches how a real platform queues work; any comparison with a real Lambda. Tool execution times are local, not Lambda.
- Update 2026-11-06 (review requests): added a test for a merged function whose members have different memory sizes (bills the largest member's memory) and a test for a recorded gap after parallel calls. A mutation that waited for the last-listed instead of the slowest parallel call had survived; I first called it equivalent, which was wrong (it only looks equivalent when the gap is 0): it was a missing test, now closed and the mutant is caught. 46 tests pass, lint clean. `gh` is not installed, so the pull request is opened by hand from `https://github.com/HarshRaj1607/agentic_prewarming/pull/new/harsh/emulator`. Surprises or problems: spec gap for `keep_warm` (resolved with TICK). `remote_call_overhead_ms` is unused. Not merged to main yet.
- Handoff: Harsh reviews T1 to T8 and the walked trace; then merge `harsh/emulator`.

Next card: SC-06 (E0 report by Harsh/agent; baseline policies were Nikhil's; `plan_score` Harsh)
State: emulator built, not merged.
Open risks: emulator choices in `docs/decisions.md` (item list for 2026-11-05) change results; review them.
Needs from human: review SC-05; say who does baseline policies and E0.
Do not forget: label every emulated result as emulated.

### 2026-11-06, card SC-05 merged, agent (Claude) with Harsh
- Done: Harsh reviewed T1 to T8 and the hand-walked trace, asked for two extra tests (merged-function billing, gap after parallel calls; both added), then decided to merge `harsh/emulator` into `main` locally with no pull request. **SC-05 is done and was merged without an external review:** nobody besides Harsh and the agent has read the emulator code or its decision list; Nikhil has not reviewed it. Merge commit `fe25e21`.
- Checks run and results: on `main` after the merge, `make lint` clean and `make test` 46 passed.
- Surprises or problems: the remote `harsh/emulator` branch still exists (not deleted). The decision list in `docs/decisions.md` (2026-11-05) is the thing an external reviewer should read if one is wanted later.
- Handoff: next is E0 (S3) on the pilot corpus, then on main when Harsh says; baseline policies (SC-06, Nikhil's card) need the emulator, which is now on `main`.

Next card: SC-06 (E0 first)
State: S4 done (unreviewed externally); E0 in progress on branch `harsh/e0`.
Open risks: emulator rules are untested against any real platform; no external review.
Needs from human: say when to run E0 on the main corpus; decide who does the baseline policies.
Do not forget: label every emulated result as emulated.

### 2026-11-06, card SC-06 (E0 part), agent (Claude), branch `harsh/e0`
- Done: `python -m pwarm.analysis.e0` (plan adherence and lead times with task-level bootstrap CIs), `analysis/stats.py` (bootstrap), `load_traces` in `agent/trace.py`, tests. Ran it on the pilot: `reports/e0_pilot.md`, labelled PILOT, not for results. Decisions logged in `docs/decisions.md` (2026-11-06, E0): `lead_llm` added after seeing the pilot; set-membership coverage is the headline with SPEC thresholds unchanged, multiset coverage and recall alongside as the drift diagnostic.
- Checks run and results: `make lint` clean, `make test` 64 passed (13 new E0 tests, 5 for the bootstrap). Rerun of the pilot report gives an identical file hash. Mutation checks on the metrics: 3 of 4 broken versions caught at first; the fourth (first plan chosen as the last iteration) survived, was a missing test, and is now caught.
- Pilot readings (pilot only, not results): set coverage 1.000, multiset coverage 0.915, recall (set) 0.946, `lead_prev` share above 650 ms 0.000, `lead_llm` share above 650 ms 1.000.
- Not verified: anything on the main corpus; the lead-time reading on Sonnet traces.
- Handoff: run the same script on `data/traces/main/` when Harsh says, writing `reports/e0.md`; Harsh reads it and notes concerns here. Branch `harsh/e0` is committed locally, not pushed or merged.

Next card: SC-06 (E0 on main, then policies)
State: E0 script done, pilot only.
Open risks: `lead_llm` was added after seeing the pilot; the main run could reveal more.
Needs from human: the go to run E0 on main; who does the baseline policies.
Do not forget: label emulated results as emulated; E0 is not emulated, it is analysis of real traces.

### 2026-11-06, card SC-06 (E0 on the main corpus), agent (Claude), branch `harsh/e0`
- Done: ran `python -m pwarm.analysis.e0` on `data/traces/main/` (168 traces: 120 Haiku, 48 Sonnet 5.5; 24 tasks; 492 tool calls) into `reports/e0.md`. Rerun gives an identical file hash. Pilot report stays as `reports/e0_pilot.md` (not for results).
- Checks run and results (all from the report): coverage by set membership 0.986 [0.959, 1.000], which the SPEC guide reads as a strong signal (at least 0.80); multiset coverage 0.894 [0.815, 0.973], so 52 of 492 calls repeat a planned tool beyond the planned count or call an unplanned tool; recall (set) 0.881; first_tool_match 0.981. Drift sits in the research app (multiset coverage 0.810) and in two failure-prone tasks (logs-8 set coverage 0.615, research-8 0.920 set / 0.520 multiset). By model: Haiku multiset coverage 0.866, Sonnet 0.965; Sonnet recall is lower (0.855 vs 0.892). `lead_llm` share above the grid median (650 ms) is 1.000 (median 1,376 ms); above 1,000 ms 0.921; above 3,000 ms 0.014. Literal `lead_prev` is about 0 (share 0.000), `lead_llm` is the one used for the 50% test (decision logged).
- Not verified: the report was not hand-checked beyond the unit tests and the pilot spot check. The pooled numbers are dominated by Haiku (351 of 492 calls). report-8 made no calls, so it is outside the denominators (23 of 24 tasks).
- Handoff: Harsh reads `reports/e0.md` (SC-06 says he notes any concern here). Branch `harsh/e0` pushed, not merged into `main`.

Next card: SC-06 (policies, S5)
State: S3 done; S4 done and merged; S5 not started.
Open risks: `lead_llm` was added after seeing the pilot; coverage may be driven by Haiku.
Needs from human: read `reports/e0.md`; approve the policies plan; merge `harsh/e0` when ready.
Do not forget: E0 is analysis of real traces, not emulated; label emulated results as emulated.

### 2026-11-09, card SC-06 (`plan_score`, built, awaiting Harsh's review), agent (Claude), branch `harsh/plan-score`
- Done: merged `harsh/merged-routing` and `harsh/team-specs` into `main`; fixed the stale Reading notes row; recorded D6; wrote the shared Markov model (`src/pwarm/policies/markov.py`, merged to `main`, NK-05 now imports it); found and fixed a crash on traces with no tool calls (merged to `main` as `harsh/markov-fix`); wrote `plan_score` (`src/pwarm/policies/plan_score.py`) with 32 tests and mutation checks; walked two real traces through it (emulated, demo only). 83 tests on `main`; 115 on the branch; lint clean.
- Not verified: `config/policies.yaml` wiring (Nikhil's file does not exist yet); no run on the E1 split or workloads; the walk-through used a leave-one-task-out training set, not the E1 split; the cost-test consequence at 100 ms is shown on one trace only.
- Handoff: Harsh reviews the `plan_score` code and the walk-through (the SC-06 review point). Do not start `PREREG.md` until he says. Nikhil can use `markov.py` now (see NK-05).

### 2026-11-09, team re-plan and merged routing, agent (Claude), branches `harsh/merged-routing`, `harsh/team-specs`
- Done: merged `harsh/e0` into `main` and pushed (lint clean, 64 tests passed on `main`). Nikhil and Ishita now have spec files (`docs/team/NIKHIL_SPEC.md`, `docs/team/ISHITA_SPEC.md`, from Harsh's Downloads); the older `NIKHIL.md` and `ISHITA.md` are superseded by them. Baseline policies and the split are Nikhil's, so the agent did not write them. Emulator: optional `FunctionSpec.app`, per-app routing, optional `app` on `merged_function`, 9 new tests (73 pass, lint clean), one mutation check (routing every call to the first app) caught by 4 tests. SPEC 2.2 to 2.4 edited. Harsh's five decisions (and a sixth awaiting his confirmation, D6) are in `docs/decisions.md` and `docs/team/NIKHIL_SPEC.md`.
- Not verified: the emulator change was not run against real traces with an `all_merged` layout (the policy does not exist yet). The Nikhil and Ishita specs were not otherwise checked against the repo beyond the edits above.
- Handoff: Harsh merges `harsh/merged-routing` (Nikhil's NK-02 needs it) and `harsh/team-specs`, then tells Nikhil and Ishita. Next for the agent: `plan_score` plan, waiting for Harsh's go.

Next card: SC-06 (`plan_score`, Harsh's piece)
State: S3 done and merged; S4 done; S5 delegated except `plan_score`.
Open risks: D6 unconfirmed; `NIKHIL_SPEC.md` NK-08 is blocked until `PREREG.md`.
Needs from human: merge the two branches; confirm D6; go on the `plan_score` plan.
Do not forget: label emulated results as emulated; the paper says the Actor treats the plan as guidance and that `lead_llm` was added post-hoc.

### 2026-11-09, card SC-07 (first half: draft `PREREG.md`), agent (Claude), branch `harsh/prereg`
- Done: added three backlog items (set-based drift rule, app-aware history, cost test at the smallest cold start). Wrote `PREREG.md` as a DRAFT (not frozen, not tagged): metric, guardrail, H1 to H3, policy list and parameters, constants and grid, workloads, split rule, E1 design, win rule, E2 and exploratory analyses, disclosures. Section 13 lists eight open decisions (P1 to P8) with options and a recommendation. Harsh approved `plan_score` and is merging PR #1 (`harsh/plan-score`) on GitHub himself; nothing merged locally.
- Not verified: `config/workloads.yaml` does not exist; the workload values are proposals. The emulator speed (100 tasks in 0.05 s) is one local measurement with `all_separate`. It is not checked which tasks the split puts in the test set (the split does not exist yet).
- Handoff: Harsh answers P1 to P8 (or says "go on all recommendations"). Then: fill the SHA-256 of `data/splits.json` (needs Nikhil's NK-01), write `config/workloads.yaml`, remove the DRAFT banner, commit, tag `prereg-v1`. Do not tag before he says.

### 2026-11-10, card SC-07 (first half, `PREREG.md` draft updated), agent (Claude), branch `harsh/prereg`
- Done: P1 to P8 recorded as decided; guardrail text says the MCP-only cost ratio is reported beside total cost and that the total-cost guardrail is weak (Actor cost is 10 to 28 times MCP cost, emulated); task-level cluster bootstrap added to section 9; `config/workloads.yaml`, `src/pwarm/emu/workloads.py` (6 tests) and `scripts/cold_share.py` written; baseline cold share at the headline cell (emulated, `all_separate` only): steady 6.8%, sparse 63.5%, bursty 15.3%; new open decision P9 (steady is marginal).
- Not verified: cold share was computed on all 24 tasks, not the test split (it does not exist); the bootstrap is described, not implemented; the splits hash is still a TODO (waits for NK-01); the arrival values are assumptions.
- Handoff: Harsh answers P9. After NK-01 is merged: fill the hash, recompute the cold share on the test split, remove the DRAFT banner, commit. Do not tag `prereg-v1` until Harsh says so.

### 2026-11-15, cards NK-01 to NK-06 built by the agent for Nikhil, and `PREREG.md` hash filled, agent (Claude)
- Done: split (`data/splits.json`, `src/pwarm/split.py`), `config/policies.yaml`, the seven baseline policies plus `registry.py`, shared no-lookahead and determinism tests, on branches `nikhil/split`, `nikhil/policies-simple`, `-fusion`, `-keepwarm`, `-history`, `-tests` (merge in that order; 260 tests pass on the last; lint clean). `PREREG.md`: hash filled, split lists and lopsidedness disclosed, cold share recomputed on the test split, new open decision P10. Not merged, not frozen, not tagged.
- Not verified: no policy was run on the E1 workloads (no result exists); the walk-through of the new policies on one real trace is still to do; the bootstrap is not implemented; the NK-06 no-lookahead test uses one hand-built trace pair; `keep_warm` and `fusion_rule` behaviour on real traces was checked only for the layout.
- Handoff: Harsh answers P9 and P10, reviews and merges the `nikhil/*` PRs (Nikhil can review them too, and take NK-07 and NK-08). Do not tag `prereg-v1` until Harsh says so.

### 2026-11-15 (second), P9/P10 decided, `nikhil/*` and `harsh/prereg` merged into `main`, duplicate-id guard, agent (Claude)
- Done: P9 (b) and P10 (a + c) written into `PREREG.md` with the swapped-sides run; the six `nikhil/*` branches and `harsh/prereg` merged into `main` locally in the order given and pushed (`make` is not installed here, so lint and tests were run as the Makefile does: `ruff check src tests`, `pytest -q`; 261 passed); duplicate-id guard on branch `harsh/guards` (265 passed); walk-through of `fusion_rule`, `keep_warm`, `history_only` on train-side traces (see `docs/decisions.md`).
- Not verified: nothing run on test-split traces; the guard branch is not merged; the swapped-sides run and the bootstrap are described, not built.
- Handoff: Harsh reviews the walk-through and says freeze or not. After "freeze": remove the DRAFT banner, commit, tag `prereg-v1`, then build the E1 runner with the task-level bootstrap and test it on synthetic traces only.

### 2026-11-15 (third), card SC-07 (freeze), agent (Claude)
- Done: `PREREG.md` frozen and tagged `prereg-v1` (section 12 line added, banner removed). Next: E1 runner on synthetic traces only; E1 on the real test split waits for Harsh's go; E2 not started.

### 2026-11-15 (fourth), E1 runner (SC-07, second half), agent (Claude), branch `harsh/e1-runner`
- Done: runner, statistics, report and synthetic corpus built and tested on synthetic traces only (307 tests pass, lint clean). Timing measured on real train traces (discarded). Not merged.
- Not done: E1 on the real test traces (waits for Harsh's go); E2 not started; `make e1` target not wired; the bootstrap and report are only exercised on synthetic data.
- Handoff: Harsh reads the plan and run-time estimate in the chat, merges `harsh/e1-runner`, and says go.

### 2026-11-15 (fifth), card SC-07 (E1 run), agent (Claude)
- Done: E1 run on the real test traces under `prereg-v1`: 19,800 runs, sanity checks passed, `reports/e1.md` and `reports/e1_manifest.json` written. Verdicts by the frozen rules: H1 not supported, H2 supported, H3 not supported. E2 not started.
- Not done: E2 (SC-08), the results write-up (SC-09), `docs/limitations.md`. Nothing interpreted beyond the frozen rules.
- Handoff: Harsh reads `reports/e1.md` and decides on E2. Merge-conflict note: none open.

### 2026-11-15 (sixth), card SC-08 (E2), agent (Claude)
- Done: E2 run as frozen (1,890 runs, sanity checks passed), `reports/e2.md` and `reports/e2_manifest.json`; two labelled POST-HOC exploratory tables (keep_warm cost next to plan_all; causes of non-warm calls in sparse) with `reports/e2_causes.json`; logged in `docs/decisions.md`. Policies and emulator unchanged. 340 tests pass.
- Not done: results write-up (SC-09), `docs/limitations.md`, paper notes.
- Handoff: Harsh reads `reports/e2.md`.

### 2026-11-15 (seventh), v2 idea `plan_width` (agent, branch `harsh/plan-width`)
- Done: tests, policy, registry entry, mutation checks, v1 hashes re-verified (whole E1 re-run), train-only estimate, `PREREG_v2.md` draft. Not frozen, not tagged; no fresh task written, no fresh trace collected; E1-v2 runner not built.
- Handoff: Harsh answers Q1 to Q7 in `PREREG_v2.md`, then says when the task list is hashed.

### 2026-11-15 (eighth), v2 runner (agent, branch `harsh/e1-fresh`)
- Done: Harsh's answers Q1 to Q7 and the review-rule addition written into `PREREG_v2.md`; `e1_run` fresh design, v2 analysis and report, cause breakdown, freeze check for v2, all tested on synthetic traces only (390 tests pass, lint clean). Not frozen, not tagged; no fresh task or trace.
- Handoff: Ishita writes `config/fresh_tasks.yaml`; Harsh reviews format and clarity only and says when the list is hashed. Then: collect traces (one run), compute the baseline table with no policy run, fill the TODOs, freeze.

### 2026-11-17, v2 data collection (agent, branch `harsh/fresh-collect`)
- Done: fresh task list validated and hashed; 168 fresh traces collected; baseline cold share and parallel share computed with no policy run; `PREREG_v2.md` fill-ins written; v2 freeze check tested once with a throwaway tag in a scratch clone (tag and clone deleted). Not frozen, not tagged; E1-v2 not run.
- Handoff: Harsh reads `PREREG_v2.md` and says freeze. Then: remove the DRAFT banner, commit, tag `prereg-v2` (only on his word), run `e1_run --real-fresh`.

### 2026-11-18, `specbox_style` (agent, branch `harsh/specbox`)
- Done: tests, policy, registry entry, mutation check, `PREREG_v2.md` section 3b and counts (10 policies, 14,220 runs), freeze check extended (policy list and code), report rows (descriptive), decisions logged. Not frozen, not tagged.
- Flag: with the v1 fit sets `specbox_style` is expected to do nothing (no state reaches P >= 0.6). Stated in the prereg; threshold unchanged.
- Handoff: Harsh reads `PREREG_v2.md` and says freeze.

### 2026-11-18 (third), SpecBox stand-ins (agent, branch `harsh/specbox-v2`)
- Done: `specbox_style_tool` and `specbox_style_server` (tests first, 55 tests, mutation check 26 of 27, one equivalent survivor), `PREREG_v2.md` section 3b rewritten with every difference from SpecBox, policy count 11, runs 15,390, decision logged. Not frozen, not tagged.
- Handoff: Harsh reads `PREREG_v2.md` and says freeze.

### 2026-11-18 (fourth), freeze of `PREREG_v2.md` (agent)
- Done: three wording fixes, per-task parallel share in the report, DRAFT banner removed, committed, tagged `prereg-v2`, pushed. Next: `e1_run --real-fresh` once, report with the sanity checks at the top.

Next card: SC-07 (finalise `PREREG.md`, then the E1 runner)
State: draft written; E1 runner not started (NK-08 is blocked until the tag).
Open risks: the split and `config/policies.yaml` depend on Nikhil's NK-01; verdict rule P2 and headline cell P3 decide what counts as support.
Needs from human: decisions P1 to P8; merge PR #1.
Do not forget: do not tag `prereg-v1` without his go; everything in E1 is emulated.

### 2026-11-19 (fifth), section briefs, previews and diagrams (agent, branch `harsh/briefs`)
- Done: nine briefs (Abstract, Introduction, Background, Related Work, Approach, Setup and Emulator corrected, Results, Discussion, Conclusion) and `docs/briefs/README.md` (CCGrid 2027 rules, page budgets, index); CCGrid 2027 row in `docs/venues.md`; previews of the four paper assets (`paper/generated/preview/`); three diagrams (`paper/generated/diagrams/`, rough drafts); PDF copies of the three briefs for Ma'am (`docs/briefs/pdf/`); number checker, preview, diagram and PDF scripts with tests; backlog item "what distinguishes the gaining tasks". Choices in `docs/decisions.md` (2026-11-19, fourth).
- Checks run: full test suite 512 passed; ruff on `src`, `tests` and the new scripts clean; number checker on all nine briefs: 0 missing numbers, 0 named files not found.
- Not verified: the checker shows a number is in a named file, not that it is the right number for its sentence; the LaTeX assets were not compiled; prior-work statements beyond `docs/prior_work_notes.md` and `paper/refs.bib` are marked for Ishita; FAME's roles are from `PROJECT_BRIEF.md`; the Results brief's reading of how H2 and R2 reach SUPPORTED was not re-derived from the analysis code.
- Handoff: Harsh reads the diagrams and the briefs.

### 2026-11-19 (sixth), briefs updated for the new split and a second page budget (agent, branch `harsh/briefs-roles`)
- Done (docs only, no number changed): README rewritten (venue open, first draft 2026-11-26, two budget tables with the 6-page one marked provisional, Ma'am's headings mapped to the briefs, new owners, writing rules, assets to keep in 6 pages); owner and page-budget header lines of all nine briefs updated; "state of Ma'am's draft" notes in the Related Work and Background briefs, checked against her draft; three wording fixes in the Results brief (key facts 1, 3, 8); the three PDF copies regenerated; decisions logged.
- Checks run: number checker on all nine briefs: 0 missing numbers, 0 named files not found (waivers listed: abstract word count and the years in the two notes); full test suite 512 passed (258 s); ruff clean on `src`, `tests` and the two brief scripts.
- Not verified: Harsh's new facts (6-page limit, headings, 2020 to 2026, 2026-11-26) are as reported; whether references count in the 6 pages, anonymity and A4 or letter are unknown; her claims about Htet, Verma, Conveyor, MCP-Zero and others were not checked against the papers; FAME's earlier title in v1 was not checked; the Word template was not opened.
- Handoff: Harsh reviews, commits and opens the PR. Ishita adds the missing references to `paper/refs.bib`.
- Follow-ups the same day (Harsh): 6-page asset list now keeps the timeline diagram and the cold-share figure, system overview optional; "Nikhil restyles them if he responds" in the Approach and Setup briefs; missing-references note says nine (original Fusionize added). Checker rerun on the four changed briefs: 0 missing, 0 files not found. Committed and pushed on `harsh/briefs-roles`; no PR opened.

## 8. Handoff note template (end of every session)

```
Next card: SC-xx
State: what is done, what is half done
Open risks: ...
Needs from human: ...
Do not forget: ...
```
