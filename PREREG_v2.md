# PREREG_v2.md: pre-registration for the plan_width test on fresh tasks

**STATUS: FROZEN (2026-11-18). Tag `prereg-v2`.** Approved by Harsh. No E1-v2 result existed when this was frozen: no policy other than `all_separate` (baseline cold share only) had been run on the fresh traces. Any change after the tag goes in `docs/decisions.md` and is reported as post-hoc. The runner refuses a real fresh run if this file, `config/fresh_tasks.yaml`, the v1 frozen files, the policy code, the emulator, `e1_run.py` or `e1_analysis.py` changed since the tag (section 7).

Draft history: written 2026-11-15 (`plan_width`, H4 and H5, fresh tasks); Q1 to Q7 answered 2026-11-15; the fresh task list hashed and the fresh traces collected 2026-11-16 (baseline cold share and parallel share computed with no policy run); a descriptive SpecBox-style policy added 2026-11-18 (Q8) and made a closer stand-in in two variants after reading SpecBox and PASTE in full (Q9); three wording fixes (sections 5 and 9) and the per-task parallel share in the report added at the freeze.

Everything below is emulated: recorded agent traces replayed through the deterministic emulator with assumed constants. No number is a measured Lambda result. `PREREG.md` (tag `prereg-v1`) stays as it is: v1 is not redone and v1 results are not changed.

## 1. What this file fixes

Three new policies (`plan_width`, with two new hypotheses H4 and H5; `specbox_style_tool` and `specbox_style_server`, descriptive only), a replication of the three v1 hypotheses, the fresh tasks and how they are made, and how all of it is analysed. Everything not mentioned here is as in `PREREG.md`: the metric and its definition, the cost guardrail and its 1.10 margin, the win rule, the headline cell (cold start 300 ms, keep-alive 300 s), the grid, the three workloads and their values (`config/workloads.yaml`), 30 seeds, 200 tasks per replication, the constants (`config/constants.yaml`), the bootstrap procedures, the counted-workloads rule, the per-task table and the sensitivity table. After the tag, any change goes in `docs/decisions.md` and is reported as post-hoc.

## 2. Why this exists, and what was seen first (disclosure)

- **Where the idea comes from.** E1 (`reports/e1.md`) and the post-hoc tables in `reports/e2.md` showed that in the sparse workload about 21.5% of all calls (134 per replication of about 622) are cold under both `plan_all` and `keep_warm`, because a call to a function whose only instance is busy starts a second instance. `plan_all` prewarms one instance per function. That pattern was seen on the v1 **test** tasks, so the v1 test tasks cannot test the idea. This is why it is tested on fresh tasks.
- **What was estimated, on train tasks only.** `scripts/plan_width_train_estimate.py` (output in `reports/plan_width_train_estimate.txt`) replays the 12 v1 train tasks only (60 Haiku traces), emulated, headline cell, 30 seeds. The test-side traces were not used. Result in section 9. It is an estimate of size, not a result, and no verdict comes from it.
- **Also seen before this draft:** all of E1 and E2 (v1), including the post-hoc cost and cause tables. The v1 walk-throughs and E0 as listed in `PREREG.md` section 12.
- **What has been seen of the fresh traces** (section 11): trace counts, completion, the share of overlapping calls, and the baseline cold share of `all_separate`. No policy result of any other policy has been seen. The fresh tasks were written by Ishita, who was told the mix and the format, not the purpose (section 5), and reviewed by Harsh for format only.

## 3. The policy: `plan_width` (variant A)

- **Definition.** At `PLAN_READY`, for each function that has at least one planned call, prewarm as many instances as the plan has entries for that function (a tool planned twice counts twice). Functions are visited in order of first appearance in the plan. A function that is already warm or starting is skipped, as in `plan_all` (decision D6). Planned tools that are not in the layout are ignored. It acts at no other event. No parameters. All-separate layout.
- **Implementation.** `src/pwarm/policies/plan_width.py`. Repeating `Prewarm(f)` N times in one action list starts N instances, because the engine starts a new instance for every prewarm of a function that has no idle instance. **The emulator is not changed.**
- **v1 must be unchanged.** Adding the policy changed no v1 code path. Check done on 2026-11-15: the whole of E1 was run again on the real test traces with the code containing `plan_width`; the results hash is `70b4a6f70af0231bf262ea160e2574a7c09e4226391b6876dfb8b93650a68602`, identical to the stored E1 run (19,800 runs). `git diff prereg-v1 -- src/pwarm/emu` is empty. `tests/test_plan_width.py` also re-runs three E1 chunks and compares every run hash.
- **Known limits, stated in advance.**
  1. No top-up: a function with one idle instance is skipped even if two instances are needed (a prewarm of a function with an idle instance is only a ping, and the policy sees only sets of warm functions, not counts).
  2. The plan has no timing or turn structure. Calls that run one after another look the same as calls that run together, so some extra instances are never needed. On the train tasks, of the instances prewarmed beyond one per function, about half were not needed by any parallel call (variant A: 30 needed, 30 unused).
  3. With one planned entry per function, `plan_width` is exactly `plan_all`.
  4. The emulator assumption that one instance serves one call at a time (a parallel call to a busy function starts a new instance) is the premise of the policy. It is an emulator assumption, not a measurement (`PREREG.md` section 11).

## 3b. The policies: `specbox_style_tool` and `specbox_style_server` (descriptive only: no hypothesis, no comparison, no verdict)

Two SpecBox-inspired stand-ins for the cross-step part of SpecBox (Zhang et al., arXiv 2607.23933v2, section 3.2, Eqs. 3 to 7), built from a full reading of the paper (`docs/prior_work_notes.md`, which gives a page for every statement below). They are **not reproductions of SpecBox**, and no result may be described as SpecBox's. `src/pwarm/policies/specbox_style.py`. Layout all-separate.

- **Rule (both).** The policy acts **only at `TOOL_CALL`**, while the current tool is running, to prefetch for the next step. **Nothing is predicted for the first step.** The model is first-order Markov with Laplace add-one (**alpha = 1**), **fitted offline** on the fit traces only. For the current state it takes every other state (**the current state is excluded**), keeps those with probability **P >= 0.6** (tau), and prewarms the top **B = 1** of them, unless its function is already warm or starting. The plan is ignored.
- **`specbox_style_tool`: states are tools.** The function of the predicted tool is prewarmed.
- **`specbox_style_server`: states are MCP servers** (SpecBox's "sandbox types"). When a server is predicted, **every function of that server** is prewarmed.
- **Why two.** The paper says a state is "a sandbox type or a typed tool-state tuple" (p. 6) and does not say which one its experiments use (**not found**). Both are reported. **The choice between them is not made by looking at results**; neither is the "main" one, and no text may call one of them better on the strength of these runs.
- **Parameters.** alpha = 1 (p. 6, Eq. 4), tau = 0.6 with "at least" (p. 7, Eq. 6), B = 1 (p. 7, Eq. 7), taken from the paper and verified there; not tuned. The paper's cost threshold **lambda = 5** (p. 7) is **not used**: its unit is **not found** in the paper, so it cannot be set without inventing a number.
- **Every difference from SpecBox, listed** (the points of `docs/prior_work_notes.md` section 4, with their status after this change: timing, first step and current-state exclusion are now matched to the paper, granularity is covered by running both variants, and what remains different is stated):
  1. *Timing* (matched): the paper prefetches during the current tool's execution for the next step (pp. 6 and 7); both variants act at `TOOL_CALL`, the nearest emulated moment. Not at `PLAN_READY`, `LLM_START` or any other event.
  2. *First step* (matched): the paper has no Markov prediction for it (p. 10); neither have these. The paper's keyword and semantic routers that cover the first step are not modelled (below).
  3. *Current-state exclusion* (matched): candidates are `V \ {current}` (Eq. 5, p. 6). The exclusion is of the state, not of its function: with tool states, a different tool of the same server can be predicted, and its function (busy serving the current call) then gets a second instance.
  4. *State granularity* (not settled by the paper): two variants, as above.
  5. *Offline fit* (still different): the paper updates the transition counts online after every completed invocation (p. 6); these are fitted offline on the v1 fit traces (all 24 v1 tasks, per model) and not updated during a replay.
  6. *Budget unit* (still different): the paper's B is per step; here it is per tool call (a step with several parallel calls decides once per call, so up to one prefetch per call).
  7. *Not modelled* (still different): the keyword router and the semantic router that read streamed LLM tokens, union assembly of the two (pp. 4 and 5), the semantic result cache that skips repeated invocations (pp. 6 and 7) and the out-of-band data path (p. 7); and the cold-start threshold lambda (above). A recorded trace has no streamed tokens.
- **Known consequence, stated in advance.** Computed on the v1 fit traces only (the Haiku fit set is all v1 Haiku traces, the Sonnet fit set all v1 Sonnet traces; no fresh trace used):
  - *tool states:* no state has a non-self top-1 probability of 0.6; the largest is 0.593 (`logs.parse_log` to `logs.count_by_level`). `specbox_style_tool` is therefore expected to prewarm nothing on either fit set and to behave like `all_separate`.
  - *server states:* on the Haiku fit set two transitions reach 0.6: `chart` to `calc` (0.800) and `rag` to `papers` (0.680); on the Sonnet fit set none does (largest 0.500, `chart` to `calc`). So `specbox_style_server` is expected to act after `chart` and `rag` calls in the main (Haiku) runs and to do nothing in the Sonnet runs.
  - These are facts about the fit data and the 0.6 threshold. The threshold is not changed, and the expectation above is written before any fresh run.
- **Reporting.** Both run in every cell. The report shows them only in the descriptive tables (p95 with cold-call share, cost, prewarms), labelled descriptive. They appear in no paired comparison, no win rule, no guardrail check, no verdict and no cause table. `tests/test_specbox_style.py` (55 tests; mutation check: 26 of 27 mutants caught; the survivor is equivalent, it removes the name tie-break, which the sorted vocabulary already gives).
- **What changed since the first draft of this section.** The first draft had a single `specbox_style` that acted at `PLAN_READY` and every Actor `LLM_START` with the start token, over tool states, without excluding the current state; its parameters were recorded as "taken as stated by Harsh, not verified". The paper has now been read in full: alpha, tau, B and the "at least" are verified; lambda's unit is not found.

## 4. Hypotheses

Same win rule, guardrail, headline cell and counted-workloads rule as `PREREG.md` sections 3, 7 and 9, applied to the fresh tasks.

- **H4.** `plan_width` beats `plan_all` at the headline cell, in at least 2 counted workloads.
- **H5.** `plan_width` beats `keep_warm` at the headline cell, in at least 2 counted workloads.
- **R1 to R3 (replication of v1 H1 to H3, same rules, on fresh tasks).** R1: `plan_all` vs `all_separate`. R2: `plan_score` vs `all_merged` (win, or non-inferior and no costlier, as in v1). R3: `plan_score` beats both `plan_all` and `history_only`. They are reported with the same verdict wording as v1, labelled replication. They do not enter H4 or H5.
- "Beats" is the v1 win rule: the CI of the paired seed difference of p95 is entirely below zero, the relative reduction is at least 5%, and the first-named policy passes the cost guardrail (mean total cost at most 1.10 times `all_separate`'s in the same cell). For H4 and H5 the first-named policy is `plan_width`. The MCP-only cost ratio is always reported beside the total.
- A workload counts only if the baseline cold share of `all_separate` at the headline cell, computed on the fresh traces (mean over the 30 seeds), is at least 5%. A hypothesis is "supported" if it holds in at least 2 counted workloads, and "not testable" if fewer than 2 workloads count.
- `specbox_style_tool` and `specbox_style_server` have no hypothesis and are in none of the comparisons below.
- **Six comparisons per workload (H4, H5, R1, R2, R3 twice), three workloads, no multiplicity correction;** the 5% effect threshold is the practical guard, as in v1.

## 5. Fresh tasks (used once)

- **What.** 24 new tasks, 8 per app (logs, report, research), in `config/fresh_tasks.yaml`, same schema as `config/apps.yaml` and same tools. Ids continue the v1 numbering: `logs-9` to `logs-16`, `report-9` to `report-16`, `research-9` to `research-16`, so no trace id collides with a v1 id (the duplicate-id guard would refuse a mixed pool).
- **Mix, as in v1.** Per app: 3 tasks needing one or two calls, 3 chained tasks (2 to 3 calls), 1 long chain (at least 4 calls), 1 vague or out-of-scope request. All data the task needs is bundled or in the query.
- **Who and how.** Written by Ishita from a written brief (the mix above and the v1 task header). Ishita was told the mix and the format, not the purpose. PREREG_v2 and `plan_width` were on unmerged branches while she wrote. Harsh reviews the tasks **for format and clarity only, never to change how parallel they are**; the agent does not write, edit or filter them. Tasks are not chosen, edited or filtered for how many parallel calls they cause or for any effect on a policy. The list is frozen and hashed before any trace is collected. Task list SHA-256 (of `config/fresh_tasks.yaml` as committed, LF endings): `6d62bf50fd7e8280deffccddbb6a304c6c77d62ae8e88818b8c3cc837616e332` (merged as PR #10 on 2026-11-16, validated with the agent's task loader: 24 unique ids `logs-9` to `logs-16` and so on, none in v1, tools per app identical to `config/apps.yaml`; `tests/test_fresh_tasks.py`). Hashed 2026-11-16, before any trace was collected.
- **Traces.** Same agent code, prompts, models (`claude-haiku-5-5`, 5 repetitions; `claude-sonnet-5-5`, 2 repetitions) and local MCP servers as the v1 main corpus; the git commit used and the SHA-256 of every trace file are recorded at the freeze. Trace files SHA-256 (of the sorted list of `name:sha256` lines of `data/traces/fresh/*.jsonl`, each file taken with LF line endings, as printed by `python -m pwarm.experiments.e1_run --hash-fresh`): `ca3a14c6606c787f7b3616c37b00db52b1b8158dcbeb875ff3200e8023627c4b`. Agent code commit (the commit whose working tree collected the traces; the only agent change since v1 is the `--apps-file` option of `pwarm.agent.run`, which picks the task file): `ad2a26f650f9812f537e50ac83d75dbfa00f3e60`. One collection run. A trace that failed because of the infrastructure (network or API error, not agent behaviour) may be repeated once for the same task and repetition, and every such case is disclosed. Failed, incomplete and no-call traces are kept, as in v1 (P7).
- **Used once.** The fresh tasks are used for exactly this test. No policy, parameter, constant, workload, grid cell or rule is changed after any result on them is seen. If a bug is found, it is reported before it is fixed, any rerun is logged in `docs/decisions.md` as post-hoc and labelled, and the first run stays in the record. After this test the fresh tasks are ordinary data, no longer held out for any later idea.
- **Cost.** Collection cost $1.07 (Haiku $0.148, Sonnet $0.919); the spend ledger total is $2.04 against the $10 cap. The spend ledger and abort rule of the v1 collection applied.

## 6. Data and fit

- **Replay set:** the fresh Haiku traces (24 tasks, 120 traces), all of them (no split).
- **Fit set:** the v1 Haiku traces of all 24 v1 tasks (`data/traces/main`, 120 traces; train and test of v1 together). `history_only`, `plan_score` and `fusion_rule` are fitted on these only. Nothing is fitted on fresh traces and nothing is tuned.
- **Secondary (P4 as in v1):** the headline cell on the fresh Sonnet traces (48), fitted on the v1 Sonnet traces. No verdict.
- **No swapped-sides run in v2:** it would use the fresh tasks a second time as the fit set (see open decision Q3).

## 7. Design

- **Policies (11):** `all_separate`, `all_merged`, `fusion_rule`, `keep_warm`, `history_only`, `plan_all`, `plan_score`, `oracle`, `plan_width`, `specbox_style_tool`, `specbox_style_server`
  (the eight v1 policies, then the three new ones), built by `build_policy` with `config/policies.yaml`. `plan_width` and the two `specbox_style` variants have no entry there: `plan_width` has no parameter and the variants' constants are in their code and in section 3b. `oracle` stays a latency bound with no cost reported.
- **Runs:** 3 workloads x 11 policies x 4 cold starts x 3 keep-alives x 30 seeds = 11,880 runs; the Sonnet headline cell, 3 x 11 x 30 = 990; the sensitivity cell (warm overhead 5 and 20 ms, ping 1 and 10 ms, one change at a time, 7 policies, the `specbox_style` variants not among them) = 2,520; 15,390 runs in all. A rerun gives identical hashes. Every number is labelled emulated.
- **Runner:** `e1_run --real-fresh` (design `v2`: fit = v1 Haiku traces, replay = fresh traces; sides `main` and `sonnet` only, no swapped side), tested on synthetic traces only (`--synthetic-fresh`) and committed before the freeze. Its freeze check refuses to run unless the tag `prereg-v2` exists; `PREREG_v2.md`, `config/fresh_tasks.yaml`, the v1 frozen files, **and (new in v2) the policy code (`src/pwarm/policies`), the emulator (`src/pwarm/emu`), `e1_run.py` and `e1_analysis.py`** are unchanged since that tag; the policy list on the `**Policies (N):**` line above is exactly the registry's list; and the task-list hash and the trace-files hash recorded in this file equal the files on disk. The run also computes the cause breakdown of section 8 and checks each replayed run hash against the run's own.
- **Order of work:** (1) Harsh approves this draft; (2) the task list is written, reviewed, hashed; (3) traces are collected; (4) with no policy run on them, the baseline cold share of `all_separate` and the share of parallel calls are computed and written into this file (as v1 did for the test split); (5) this file is frozen and tagged `prereg-v2`; (6) the runner is run once; (7) the report is written with the sanity checks of v1 at the top (cold share equal to the frozen table, oracle p95 at most every other policy's in every run, identical arrivals for every policy).

## 8. Reporting (descriptive additions)

- **Cold-call share beside p95.** For every policy at the headline cell: p95 (mean over seeds, 95% CI) and the share of calls that are cold (mean over seeds), both emulated. The share is descriptive and enters no verdict.
- **p95 is threshold-sensitive near 5% cold share.** p95 can only move if more than 5% of the calls are cold. Once a policy leaves 5% or fewer calls cold, p95 falls to the level of a warm call, and a small difference in cold share (for instance 4.5% against 5.5%) can produce a large difference in p95. A p95 result for a policy whose cold share is within 2 points of 5% is therefore read together with its cold share, and the report says so wherever it applies. This is a property of the metric, not of any policy.
- **Causes of non-warm calls (descriptive).** For `plan_width`, `plan_all` and `keep_warm` in each workload at the headline cell: calls per replication that were cold because no instance existed, cold because a parallel call needed a second instance, waited for a late prewarm, or warm, derived from each run's call records as in `reports/e2.md` table 2. No verdict.
- **`specbox_style_tool` and `specbox_style_server` (descriptive).** p95 with cold-call share, cost ratios and prewarms per replication, in the same tables as the other policies, marked as descriptive and shown side by side. No paired difference, no status, no ranking of the two variants.
- **Cost of the extra instances.** MCP cost ratios (total and MCP only), prewarms per replication and cold starts per replication for `plan_width`, `plan_all` and `keep_warm`.
- **Also as in v1:** the task-level cluster bootstrap beside the seed CIs (12 -> 24 tasks), the per-task table for H4 and H5 (now with each task's parallel share beside the difference), the map over the 36 cells, the sensitivity table, and the secondary Sonnet table.

## 9. Stated in advance, so they are not read as surprises

- **Expected size, from train tasks only** (`reports/plan_width_train_estimate.txt`; emulated; headline cell; fit and replay on the 12 train tasks; means per replication of 200 tasks):

  | workload | policy | p95 (ms) | cold-call share | cold, parallel | prewarms | MCP cost (uUSD) |
  | --- | --- | --- | --- | --- | --- | --- |
  | steady | `plan_all` | 116 | 4.5% | 24.8 | 8.8 | 242.7 |
  | steady | `plan_width` | 78 | 3.9% | 21.6 | 13.0 | 245.8 |
  | steady | `keep_warm` | 112 | 4.5% | 24.8 | 87.2 | 254.6 |
  | sparse | `plan_all` | 345 | 16.6% | 91.6 | 254.4 | 811.8 |
  | sparse | `plan_width` | 58 | 2.8% | 15.2 | 389.3 | 945.8 |
  | sparse | `keep_warm` | 345 | 16.5% | 91.6 | 2,545.5 | 944.4 |
  | bursty | `plan_all` | 310 | 6.9% | 38.0 | 42.0 | 327.2 |
  | bursty | `plan_width` | 85 | 3.9% | 21.5 | 63.9 | 343.1 |
  | bursty | `keep_warm` | 311 | 6.9% | 38.5 | 121.0 | 286.7 |

  On train tasks the share of cold calls under `plan_width` stays below 5% in all three workloads, which is why p95 falls so far. Total cost moves by under 2% (Actor cost dominates). These are train-task numbers; the train tasks are easier (fewer long chains, five no-call traces) than the v1 test tasks, so the fresh tasks may behave differently. No result is promised.
- **Cost:** most of the extra MCP cost is unneeded instances (about 59 per replication in sparse on train). Converting a parallel cold start into a prewarm costs nothing extra, because a cold start bills its init time anyway.
- **Steady and bursty:** gains are expected to be small, because most of their remaining parallel colds happen at functions that are already warm (the no-top-up limit).
- **Threshold risk:** if the fresh tasks give `plan_width` a cold share near 5%, the p95 result is fragile in either direction (section 8).
- **Fewer parallel calls:** if the fresh traces have few parallel calls, `plan_width` and `plan_all` will not differ and H4 will not be supported. In the v1 corpus 175 of 492 tool calls overlap another call of the same task.
- **The fresh tasks are more parallel than v1, which favours `plan_width`.** 271 of 587 tool calls (46.2%) of the fresh traces overlap another call of the same task, against 175 of 492 (35.6%) in v1 (section 11). A win on these tasks may therefore overstate the effect on tasks with fewer parallel calls. To make this visible, the report shows, for every task, the per-task effect beside the task's own parallel share (tool calls that start while another tool call of the same trace is running, over all tool calls of the task's replay traces; `overlapping_calls` in `e1_run.py`, recorded in the run manifest). The per-task table stays descriptive and enters no verdict.
- **`specbox_style_tool` is expected to do nothing; `specbox_style_server` is expected to act only in the Haiku runs, after `chart` and `rag` calls** (section 3b). If the tool variant's runs equal `all_separate`'s, that is the threshold working as defined, not a bug.
- **Carried over from `PREREG.md` section 11:** `keep_warm`'s idle cost after the last task is not counted; two concurrent calls to a cold function each pay a cold start; at a 100 ms cold start `plan_score` never prewarms; `fusion_rule` and `history_only` are simplified stand-ins. The Actor treats the plan as guidance, not a rule.

## 10. Decisions (answered by Harsh 2026-11-15: Q1 a, Q2 a, Q3 a, Q4 a, Q5 a, Q6 a, Q7 a; Q8 and Q9 added 2026-11-18)

| Id | Question | Options | Recommendation |
| --- | --- | --- | --- |
| Q1 | How many fresh tasks | (a) 24 (8 per app, as v1); (b) 12 (4 per app) | (a). Same size as v1, so the 30-seed design and the task-level bootstrap have the same footing; the cost is a few dollars either way |
| Q2 | Who writes the tasks | (a) Ishita, from the written brief, Harsh reviews; (b) Harsh; (c) the agent | (a) or (b). The agent has seen all v1 results including the parallel-call table and should not write the tasks. v1 tasks were written by the agent before any result existed |
| Q3 | A swapped-sides run (fit on fresh, replay v1 tasks) | (a) none; (b) include | (a). It would use the fresh tasks as a fit set as well, against "used once" |
| Q4 | Sonnet secondary run | (a) include, headline cell, no verdict; (b) skip | (a). Same cost scale; v1 had it |
| Q5 | Order of collection and freeze | (a) hash tasks, collect traces, compute baseline cold share with no policy run, freeze, then run; (b) freeze before collecting | (a), as v1 did for the test split: the counted-workloads rule can be checked at the freeze, and no policy result is seen before it |
| Q6 | Headline cell | (a) unchanged, cold 300 ms, keep-alive 300 s; (b) other | (a). Changing it after seeing v1 results would be choosing the cell |
| Q7 | Variant | (a) A (planned entries per function); (b) B (distinct planned tools) | (a). Same emulated results on train, shorter rule; B covered 27 of 30 needed extra instances against A's 30 |

Q8 (2026-11-18, Harsh): add a SpecBox-style policy as descriptive only, parameters from the SpecBox paper (not tuned), skipping lambda and the keyword/streaming component. Decided.

Q9 (2026-11-18, Harsh, after `docs/prior_work_notes.md`): make it a closer stand-in: act at `TOOL_CALL`, no first-step prediction, current state excluded, offline fit on the v1 traces, and two variants, `specbox_style_tool` (states are tools) and `specbox_style_server` (states are MCP servers, all functions of the predicted server prewarmed), both descriptive, with no choice between them from results. Decided; recorded in section 3b and `docs/decisions.md`.

## 11. Baseline on the fresh traces (filled after collection, before the freeze, with no policy run)

Baseline cold share of `all_separate` at the headline cell, cold start 300 ms, keep-alive 300 s, mean over 30 seeds, emulated (same table form as `PREREG.md` section 7; the report's first sanity check compares the run with it):

| Workload | keep-alive 60 s | 300 s (headline) | 900 s |
| --- | --- | --- | --- |
| steady | 32.5% | **7.0%** (5.5 to 10.6) | 2.8% |
| sparse | 60.7% | **55.7%** (50.5 to 62.9) | 44.6% |
| bursty | 24.3% | **14.2%** (9.5 to 20.0) | 4.7% |

Share of tool calls that overlap another call of the same task (`scripts/parallel_share.py`, counts only): fresh 271 of 587 (46.2%; Haiku 205 of 438, 46.8%; Sonnet 66 of 149, 44.3%); v1 corpus 175 of 492 (35.6%; Haiku 120 of 351, 34.2%).

Collected 2026-11-16 (traces) in one run each, Haiku x5 then Sonnet x2, one task at a time: 168 traces (120 Haiku, 48 Sonnet), none lost, none repeated, no infrastructure failure in the logs. Haiku: 16 incomplete traces (v1: 8), 5 with no tool call, 438 tool calls, 49 traces with at least 4 tool calls; Sonnet: 9 incomplete, 4 with no tool call, 149 tool calls. All kept (P7). The incomplete traces end at the Evaluator or the iteration limit, as in v1 (agent behaviour, not infrastructure). Trace cost $1.07 (ledger total $2.04). Baseline numbers come from `python scripts/cold_share.py haiku fresh` (`reports/cold_share_fresh.txt`), `all_separate` only; no other policy has been run on the fresh traces. All three workloads are at least 5%, so all three count under the rule of section 4.

## 12. The freeze

Frozen on 2026-11-18 at Harsh's word. The task list (hashed 2026-11-16), the fresh traces (hashed after collection), the baseline cold share and the share of parallel calls were fixed before the freeze with no policy run on the fresh traces. The v2 freeze check was tested once with a throwaway tag in a scratch copy (`docs/decisions.md`). After the tag: `e1_run --real-fresh`, run once.
