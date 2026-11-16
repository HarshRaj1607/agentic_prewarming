# Decisions log

Format: date, choice, reason, alternative considered. Post-hoc changes (after seeing results) are marked POST-HOC.

## 2026-11-01, SC-02 (S0)

1. **License: MIT.** Reason: SPEC default, simple. Alternative: Apache-2.0 (patent grant, longer).
2. **GNU Make installed with winget (GnuWin32.Make 3.81)** so the spec's `make` targets work on Windows. It lands in `C:\Program Files (x86)\GnuWin32\bin`, which is not on PATH by default; add it to PATH or run `export PATH="$PATH:/c/Program Files (x86)/GnuWin32/bin"` in Git Bash. Alternative: a PowerShell task runner (deviates from SPEC).
3. **Makefile later targets are stubs** (`mcp-smoke e0 e1 e2 reproduce` print "not implemented yet") until their cards.
4. **Pricing region: us-east-1.** The AWS pricing page only showed US East prices; no ap-south-1 table was found. FAME ran in ap-south-1, so absolute dollars may differ. Rankings are the claim, not dollars.
5. **LLM price rows use gpt-4o-mini** (0.15 / 0.60 USD per 1M tokens, standard tier, accessed 2026-11-01) as a reference row only, because FAME used that model. Replace when B1 picks the real model (SC-04).
6. **Cold-start, keep-alive and the other timing constants are assumptions** with ranges. No source was found in this session. They are marked `swept: true`.
7. **Constants test also requires `range` for every assumption row** (so "swept" has a grid to refer to).

## Resolved 2026-11-02: sweep scope (SPEC tension)

Harsh decided option (a): in E1 the four non-grid assumption rows (`merged_cold_start_multiplier`, `warm_overhead_ms`, `remote_call_overhead_ms`, `ping_handler_ms`) are fixed at a mid value; they are swept in a separate sensitivity table. E1's main grid stays cold start x keep-alive. To be written into `PREREG.md` at SC-07. The original question follows.

### Original question

SPEC S0 says every `assumption` row is swept in E1, but SPEC section 3 defines the E1 grid as only cold start (4 values) x keep-alive (3 values). Five more assumption rows have ranges: `merged_cold_start_multiplier`, `warm_overhead_ms`, `remote_call_overhead_ms`, `ping_handler_ms` (and the grid ones). I have not decided how E1 sweeps them. Options: (a) fix them at a mid value in E1 and sweep them in a separate sensitivity table; (b) add them to the E1 grid (grid explodes). Decide before SC-07 / `PREREG.md`.

## FAME repository license

**Could not verify.** `https://github.com/dream-lab/FAME` returned HTTP 404 on 2026-11-01. A web search found no FAME repository, and the dream-lab organisation page showed only 10 of 37 repositories (none named FAME). The repo may be private, renamed or not yet released. Blocker B3 stays open: tools and traces from FAME cannot be assumed. SC-03 must use other open-source MCP servers.

## Unverified items

- `lambda_billing_granularity_ms = 1` was not confirmed on the fetched pricing page (marked TODO in the constants note).
- Mumbai (ap-south-1) prices were not found.

## 2026-11-02, SC-03 (S1)

1. **Servers are our own small FastMCP servers** (calc, logs, papers, rag, chart; 12 tools), MIT like the repo, no keys needed. Reason: FAME's repo is unavailable (404, see B3), and local servers are offline and deterministic. Alternative: third-party servers. I tried the PyPI `mcp-server-time` (MIT) but it needs `mcp>=2.3` while the FastMCP API used here is v1, so I dropped it. The only third-party code used is the MCP Python SDK (`mcp`, MIT), pinned `>=1.2,<2` (installed 1.30.0).
2. **Papers and logs are synthetic.** `papers.json` is 8 abstracts written for this project (not real papers, no real authors); `sample.log` is a deterministic 120-line log (no randomness). Reason: reproducibility, and no invented citations. The "arXiv search" slot is a local search over these.
3. **Tool servers read bundled data from the package**, the chart server writes SVG to `runs/charts/` (git-ignored). Chart output is SVG text, not PNG, to avoid a plotting dependency.
4. **Apps:** research (4 tools), logs (5 tools), report (4 tools); 5 tasks each, written by the agent, for Harsh to review. Tools are shared across apps (calc, chart).
5. **Smoke test** (`make mcp-smoke`) starts each server over stdio, calls every listed tool once with a fixed sample, and fails if any call errors, a tool has no sample, or fewer than 12 tools exist. Latencies it prints are local, not Lambda.

### Server licenses and keys

| Server | Tools | Source | License | Key needed |
| --- | --- | --- | --- | --- |
| calc | 3 | this repo | MIT | no |
| logs | 3 | this repo | MIT | no |
| papers | 2 | this repo | MIT | no |
| rag | 2 | this repo | MIT | no |
| chart | 2 | this repo | MIT | no |
| MCP Python SDK (library) | n/a | PyPI `mcp` 1.30.0 | MIT (per package metadata) | no |

## 2026-11-04, SC-04 (S2) build and smoke run

1. **Thinking and effort:** `thinking` is left unset and `effort: low` is sent on every call, so one code path works for Haiku 5.5 and Sonnet 5.5 (Sonnet rejects `thinking: disabled`; both reject non-default sampling). Consequence: the LLM cannot be seeded, so `seed` in a trace is the repetition index. Alternative: per-model thinking settings (fragile).
2. **Spend cap:** cumulative ledger in `runs/spend_ledger.jsonl` (git-ignored, so it is per machine, not shared with teammates). Before each call: spent + worst case (input estimate at 3 chars per token, plus `max_tokens` at the output price) must be within the cap, else `BudgetExceeded` is raised before the API is called. Prompts over an estimated 90,000 tokens are refused (Haiku 5.5 prices rise above 100,000). Cap is 10 USD (from `.env`). Alternative: per-run cap only.
3. **Loop:** Planner (JSON `tools_to_use`) -> Actor (native tool use, plan given as guidance, at most 8 LLM turns, parallel tool calls run concurrently) -> Evaluator (JSON `{ok, feedback}`); on rejection back to the Planner, at most 2 iterations (FAME used 3). `completed` = the last Evaluator verdict was ok. Actor out of turns or an API error = failed run, kept and marked. A run that fails before any plan exists is not saved (printed as NOT SAVED).
4. **Unreadable Evaluator verdict is accepted** (treated as ok), to avoid paying for a redo. Not counted separately yet.
5. **Each app's Actor and Planner only see that app's tools** (from `config/apps.yaml`). Tool results are cut at 4,000 characters.
6. **Names:** the LLM sees `server__tool` (the API forbids dots); traces store `server.tool` as in `apps.yaml`.
7. **Own `.env` loader** (strips spaces and quotes; real environment variables win). The key is read from `LLM_API_KEY`, falling back to `ANTHROPIC_API_KEY`.
8. **Prices** are per model in `constants.yaml`, checked on the live pricing page on 2026-11-04 (Haiku 5.5 0.10 / 0.50, Sonnet 5.5 2 / 10 USD per 1M tokens). The earlier gpt-4o-mini placeholder rows are removed.
9. **Bug found and fixed in the smoke run:** parallel tool calls were recorded in finish order, which broke monotonic start times. Steps are now sorted by start time when a trace is frozen (test added).

## 2026-11-05, SC-04 approvals and corpus plan

1. **Approved by Harsh:** the cost estimate and the Planner, Actor and Evaluator prompts, unchanged (`src/pwarm/agent/prompts.py`).
2. **PAPER MUST STATE: the Actor treats the plan as guidance, not a rule.** The Actor prompt says "Treat it as a good starting guess, not a rule". So plan adherence (coverage, recall, drift) measured in E0 describes this prompt design, and would differ if the Actor were told to follow the plan strictly. The paper must state this wherever plan adherence results appear.
3. **Corpus plan:** the current 15 tasks run on Haiku with 3 repetitions go to `data/traces/pilot/`. The pilot is for checking the pipeline and prompts, not for results. The main corpus (after Ishita's tasks, SC-03b, are merged) goes to `data/traces/main/`: 5 repetitions on `claude-haiku-5-5` and 2 on `claude-sonnet-5-5`, same tasks. Cost is shown to Harsh before that run.
4. **Smoke traces moved** to `data/traces/smoke/` so `data/traces/` holds only labelled subfolders. Smoke traces are not for results either.
5. **Runner option added:** `--out-dir` chooses the trace folder.

## 2026-11-05, SC-03b done by the agent

Harsh decided not to wait for Ishita and asked the agent to add the extra tasks. 9 tasks added to `config/apps.yaml`, 3 per app (now 8 per app, 24 total): `research-6/7/8`, `logs-6/7/8`, `report-6/7/8`. Per app: one long (4 to 6 expected tool calls), one ambiguous, one failure-prone (empty search; no tool for WARN lines; unit conversion across families). The ambiguous and failure-prone tasks are meant to induce drift from the plan, but nothing guarantees they do; E0 will measure it. No tools changed. Harsh read the queries before approving. If Ishita has already started `ishita/tasks`, her branch will conflict with this change in `config/apps.yaml`; Harsh to tell her.

## 2026-11-05, main corpus (SC-04 done)

Main corpus run into `data/traces/main/`: 24 tasks, 5 repetitions on `claude-haiku-5-5` (120 traces) and 2 on `claude-sonnet-5-5` (48 traces), same prompts and settings. Data card for it: `data/DATA_CARD.md` (copy in `data/traces/main/`); pilot card moved to `data/traces/pilot/DATA_CARD.md`. Spend for the corpus 0.9314 USD (Haiku 0.1173, Sonnet 0.8141); ledger total 0.9751 USD of the 10 USD cap. Projection before the run was about 0.94 USD (mean-based), so it held. 10 of 168 traces failed (kept and marked); logs-8 (no tool returns WARN lines) failed in all 5 Haiku repetitions. No tool call failed; the failure-prone report-8 produced no tool calls in the run checked, so those tasks test the Actor and Evaluator more than tool errors.

## 2026-11-05, SC-05 (S4) emulator, branch `harsh/emulator`

Harsh approved the four result-affecting rules below and three edits.

1. **Prewarm** (`Prewarm(function_id)`): if the function has an idle, unexpired instance it is a ping (refreshes keep-alive; billed request fee + `ping_handler_ms`, occupies no time). Otherwise it starts an instance (billed request fee + cold start + `ping_handler_ms`; ready after the cold start). A real call that claims an instance a prewarm is still starting waits the remaining time (kind `prewarm_wait`) and is not billed the init again. `prewarm_count` counts every prewarm action; `cold_start_count` counts only instances started by a real call. A prewarm never queues behind another starting instance: if a policy asks twice, two instances start.
2. **TICK events** (spec gap): a policy may set `tick_ms`; the emulator sends `TICK` (empty task id) every `tick_ms` ms from the first arrival until the last task finishes. One line added to SPEC.md section 2.3 (and `TICK` in the event kinds).
3. **Oracle** (`uses_future = True`): every call is served as warm (no cold start, no instance), billed as a warm call. **Its cost is never reported:** `mcp_cost_usd`, `actor_cost_usd` and `total_cost_usd` are `None` in its result.
4. **Actor cost and memory sizes:** the Actor is billed at 512 MB over each iteration's Actor span (first Actor step start to last Actor step end, so LLM waits and tool waits both count) plus one request fee per iteration. **ASSUMPTION (not measured, no source): server memory sizes** calc 128, chart 200, logs 400, papers 400, rag 512 MB (the four sizes FAME used, assigned by the agent); kept in `config/apps.yaml` under `server_memory_mb`. A merged function gets the largest member's memory. Not swept in E1 (not in SPEC); state it in the paper.
5. **A8 added to SPEC section 3** (merged cold-start multiplier 1.0, 1.5, 2.0 on `all_merged`); `constants.yaml` range for `merged_cold_start_multiplier` is now [1.0, 1.5, 2.0]; `PROJECT_BRIEF.md` says eight ablations.

Rules I chose where the spec is silent:
- Latency of a call = wait (cold start, or remaining prewarm time) + `warm_overhead_ms` + recorded exec time. T1 uses overhead 0, giving 150 ms.
- An instance is usable while `now < idle_since + keep_alive` (the boundary instant is expired).
- A call takes the idle instance that became idle last; else the unclaimed starting instance that is ready first; else starts a new one. No queue and no concurrency cap.
- Timelines dilate: a step starts at the latest emulated end of the steps that had ended before it in the recording, plus the recorded gap. Parallel tool calls: the next step waits for the slowest.
- Policies are told about a `TOOL_CALL` after the call is served (cannot warm the instance that call needs). `PLAN_READY` fires at the end of the Planner step. Events at the same instant run in creation order.
- Events carry `role`, `iteration` and `tool` (the plan_score and history policies need them). `EmuView` is a snapshot of names and numbers only; `plan` and `called` are for the event's own task.
- Non-grid assumptions in `EmuConfig.from_constants` take the midpoint of their range (warm overhead 12.5 ms, ping handler 5.5 ms); merged multiplier defaults to SPEC's 1.0. These are not frozen yet: `PREREG.md` will freeze them.
- `remote_call_overhead_ms` is **not used**: in our traces the Actor calls each tool directly, so there are no tool-to-tool calls. Put in `docs/limitations.md` at S7.
- Billing rounds up to whole milliseconds. Init time of a cold start is billed (constants: `lambda_init_billing`).
- Only a tiny synthetic trace and arrival generator exists (`emu/synthetic.py`), for tests and the speed check. E1 workloads (`workloads.yaml`) are SC-07.

- 2026-11-06, review follow-up: `emu/layouts.py` gained `merged_function(fid, tools, server_memory_mb)` (memory = largest member server's, SPEC 2.4); two tests added (merged-function billing, gap after parallel calls). The mutation that survived was a real test gap, not an equivalent change.

## 2026-11-06, E0 (S3) design, built on the pilot

1. **`lead_llm` was ADDED AFTER SEEING THE PILOT DATA (post-hoc to the SPEC definition).** SPEC 2.5 defines `lead_prev` as the call time minus the end of the previous step, and the reading guide applies a 50% test to it. On the pilot (118 calls, labelled not for results) `lead_prev` is about 0 ms for every call (median 0.2 ms, p90 0.5 ms; share above 650 ms is 0.000), because the Actor issues a tool call the instant its LLM call returns, so the previous step ends right before the call. A prewarm cannot use that window; the window a policy has is the Actor LLM call that precedes the tool call (a prewarm at the Actor's `LLM_START`, as `plan_score` does) or the time since the plan was ready. Applying the 50% test to the literal `lead_prev` would give a 0% share and the verdict "prewarming cannot hide most cold starts", which would be misleading for plan-based prewarming. So `lead_llm` (call time minus the start of the Actor LLM step that issued the call) was added. The report shows all three lead times (`lead_plan`, literal `lead_prev`, `lead_llm`), applies the 50% test to `lead_llm`, and says why. Harsh approved this on 2026-11-06 after seeing the pilot numbers. It was not decided before the data was seen; the paper must say so.
2. **Headline reading and drift diagnostic.** The headline reading uses coverage by set membership (SPEC's wording: the tool was in the plan before the call) with the SPEC thresholds unchanged (0.80 and 0.60). Multiset coverage (each planned entry can cover one call, the rule `plan_score` uses for drift) and recall (set and multiset) are reported alongside as the drift diagnostic. Reason: set membership cannot see repeated or extra calls to a planned tool (on the pilot, set coverage is 1.000 while multiset coverage is 0.915, and research-3 made 23 calls against short plans).
3. **Bootstrap unit is the task** (resample task ids, repetitions stay together; 10,000 resamples, percentile 95% interval, seed 0). Per-trace resampling would look more precise than it is because repetitions of one query are correlated. Medians and percentiles of lead times are pooled over calls without an interval.
4. **Matching is by tool name within the call's own Planner iteration.** All traces are included (completed or not); the report shows how many completed. `first_tool_match` compares the task's first executed call with the first tool of its first plan; tasks with no calls or an empty first plan are left out of its denominator.
5. **The pilot report is `reports/e0_pilot.md`** (labelled pilot, not for results). The real `reports/e0.md` is produced by the same script on `data/traces/main/` when Harsh says. Test-quality note: a mutation of the first-plan choice survived the first test set (a missing test, not an equivalent change); a test was added and the mutant is now caught.

## 2026-11-09, baseline policies handed to Nikhil; five design decisions

SC-06 step S5 (baseline policies and the split) is Nikhil's (cards NK-01 to NK-07 in `docs/team/NIKHIL_SPEC.md`); the agent does not write them. `plan_score` stays Harsh's. Harsh approved five decisions where `SPEC.md` is silent or conflicts. They are written into `docs/team/NIKHIL_SPEC.md` as D1 to D5:

1. **`all_merged` with shared tools: duplicate per app.** SPEC says every tool is in exactly one function, but `calc` and `chart` tools are in both the logs and report apps. Each app gets its own merged function; a call is routed by its task's app. Done in the emulator on branch `harsh/merged-routing`: optional `FunctionSpec.app`, per-app routing, optional `app` on `merged_function`, and SPEC 2.2 to 2.4 edited. Alternative considered: partition the tools, which would merge logs and report into one function and give `all_merged` two functions instead of three. Not chosen because it distorts the FAME consolidated layout.
2. **`fusion_rule`: a pair is fused if at least half of the training traces that call either tool call both**, then transitive closure; a fused group's memory is the largest member's. SPEC's wording ("half of training tasks") cannot fire across apps. A deviation from Fusionize; the paper must say so.
3. **`keep_warm`: `tau_s = 0.8 * keep_alive_s`**, the fraction kept in `config/policies.yaml`. Alternative: an absolute `tau_s` grid, which adds a dimension to E1.
4. **`history_only`: first-order Markov, Laplace smoothing, top-1 prediction, acting at `PLAN_READY` and every Actor `LLM_START`** (the same moments as `plan_score`, so the comparison is fair).
5. **Split by task id, seed 0, stratified by app, 4 train and 4 test tasks per app.** A task's repetitions never straddle the two sides. Alternative: split by trace, which leaks a task's query into both sides.

Added by the agent, awaiting Harsh's confirmation (D6): `plan_all` and `history_only` skip a function that already has a warm or starting instance, the rule SPEC gives `plan_score`, so the three plan/history policies differ in what they predict, not in how they act.

- 2026-11-09, D6 approved by Harsh: `plan_all` and `history_only` skip a function that already has a warm or starting instance (the rule SPEC gives `plan_score`), and `plan_all` prewarms each function at most once per `PLAN_READY`. No longer awaiting confirmation.

- 2026-11-09, Markov model shared: Harsh chose option A. `src/pwarm/policies/markov.py` (branch `harsh/markov`) holds the one first-order Markov model (Laplace add-one smoothing over the full tool vocabulary, START token for the first call, failed calls counted, ties to the smaller tool name), used by `plan_score` (`hist(f)`) and by Nikhil's `history_only` (NK-05, which imports it), so ablation A2 and `plan_score` smooth identically. Alternative: Nikhil writes his own, which risks two definitions.

## 2026-11-09, `plan_score` (SC-06, Harsh's piece), branch `harsh/plan-score`

1. **Implemented exactly as SPEC 2.4** (`src/pwarm/policies/plan_score.py`). Per-task state (`a`, `remaining`) is kept by the policy from the events it receives, keyed by task id, because tasks overlap in time. A new `PLAN_READY` (a re-plan in a later iteration) resets `a = a0` and `remaining` to the new plan, as SPEC says. It acts at `PLAN_READY` and at every Actor `LLM_START`, visits functions in sorted order, and skips a function with a warm or starting instance. The history part is fitted inside `layout(tools, train)`, so it can only see the training traces it is given. Parameters are a dataclass (`PlanScoreParams`, SPEC defaults); wiring to `config/policies.yaml` waits until Nikhil's NK-01 creates that file (avoids a merge conflict on it).
2. **Ablations need no extra code, only parameters:** A1 plan only is `a0 = 1, drift_decay = 1`; A3 is `drift_decay = 1`; A4 is `c_ms = 0`; A6 is `k` in {1, 2, 3, None}; A7 is `c_ms`. A5 (plan noise) changes the plan in the experiment runner, not the policy.
3. **KNOWN CONSEQUENCE of the cost test, kept exactly as SPEC says (Harsh's instruction).** `p` is at most 1, so `p * cold_start_ms > c_ms` with `c_ms = 100` can never hold at a cold start of 100 ms: at the smallest grid value `plan_score` never prewarms and behaves like `all_separate`. At 300 ms and above it acts. This will show in E1 as no gain at 100 ms; the paper must explain it (it is the cost test working as defined, not a bug). Checked on a real trace (research-1.r0, emulated): zero prewarms at 100 ms, two at 1000 ms.
4. **Bug found on real data, fixed:** `MarkovModel.fit` crashed on a trace with no tool calls (report-8 has none). The unit tests had no empty trace. Fixed on `main` as `harsh/markov-fix` before Nikhil used it; a test now covers it.
5. **Trace ids carry the repetition (`logs-1.r0`).** Added to `NIKHIL_SPEC.md` D5: split on the part before `.r` (`cluster_of`).
6. **Mutation checks on `plan_score.py`** (20 mutants): all caught except one equivalent mutant (`self.tasks = None or {}`, identical value). Five survived the first test set and were missing tests (multi-tool function with `any` versus `all`, `max` versus `min` for history, sorted output order, an event before any plan); tests added, all now caught.
7. **What the walk-through showed (emulated, demo training set = every other task, not the E1 split):** on research-1.r0 at cold start 1000 ms the plan prewarms papers and rag at plan-ready and both calls are warm (24 ms) instead of one cold call (1024 ms); the price is two prewarms (MCP cost 0.0000159 against 0.0000071 USD). On logs-8.r1 the first call is a drift (empty first plan), so nothing helps and two history prewarms (calc, chart) are wasted: same latency as `all_separate`, higher cost. Both are single traces, not results.

## 2026-11-10, `PREREG.md` draft: P1 to P8 answered, workloads, baseline cold share (SC-07, first half), branch `harsh/prereg`

1. **P1 to P8 approved as recommended**, with three additions by Harsh: (a) guardrail on total cost, MCP-only ratio always reported beside it, and the paper says the total-cost guardrail is weak because Actor cost dominates (emulated, Haiku, headline cell, seeds 0 to 4: Actor cost is 28, 10 and 22 times MCP cost in steady, sparse and bursty; the one-off script is not in the repo); (b) a baseline cold-share check before the freeze; (c) a task-level cluster bootstrap next to the seed-based CIs.
2. **Workload generator and config written now** (`src/pwarm/emu/workloads.py`, `config/workloads.yaml`, 6 tests), because the cold-share number in `PREREG.md` has to be script-generated. Choices: the first gap of a replication is a real gap, so every function starts cold; in the bursty workload the first task of each burst (including the first) follows a between-burst gap; traces are drawn uniformly with replacement from a seed-controlled generator. Alternative considered: a first arrival at t = 0; rejected because it makes the first task special. NK-08 (Nikhil's runner) should import this module, not rewrite it.
3. **Baseline cold share** (`scripts/cold_share.py`, `all_separate` only, 30 seeds, emulated): at cold 300 ms, keep-alive 300 s: steady 6.8%, sparse 63.5%, bursty 15.3%. Steady is marginal (p95 only moves if more than 5% of calls are cold). Used all 24 tasks of the Haiku corpus because the split does not exist; to be recomputed on the test split at the freeze. New open decision P9 with options and a recommendation (rule: a workload counts only if its baseline cold share is at least 5%).
4. **Task-level bootstrap defined** in `PREREG.md` section 9: resample the 12 test tasks, pool calls over seeds by resampled task, pooled p95 per policy, difference and relative reduction. Unstratified, like E0. Sensitivity only; no verdict change. Not implemented yet (needs the E1 runner output with the source task of every call).

## 2026-11-15, baseline policies and the split built by the agent (NK-01 to NK-06), branches `nikhil/*`

Nikhil had not started, so Harsh asked the agent to build NK-01 to NK-06 as written in `docs/team/NIKHIL_SPEC.md`. Tests first on every card (shown failing before the code), mutation checks on every policy.

1. **Branches** (each pushed): `nikhil/split` (NK-01) -> `nikhil/policies-simple` (NK-02: all_separate, all_merged, plan_all, oracle); `nikhil/policies-fusion` (NK-03), `nikhil/policies-keepwarm` (NK-04) and `nikhil/policies-history` (NK-05) each branch off `policies-simple`; `nikhil/policies-tests` (NK-06) merges all of them. Merge in that order. `policies-tests` also carries copies of the workload files from `harsh/prereg` (identical content) because the determinism test needs the generator.
2. **Split (D5 detail the spec left open):** one `default_rng(0)` for all apps, apps in name order, rather than a fresh generator per app (which would give every app the same permutation of positions). Written by `python -m pwarm.split`; LF line endings forced in `.gitattributes` so the SHA-256 is the same on every machine. Hash `1375ce9d340e15d9627d8c76ae35ebb6134ff49ec23a3d9ed3c03ddcb71ae729`.
3. **The split is lopsided** (counted on Haiku traces, 60 per side): at least 4 tool calls, 25 test and 7 train; incomplete, 6 and 2; no tool call, 0 and 5 (all report-8). The three long tasks and both tasks walked through earlier (logs-8, research-1) are in test. Not changed: re-drawing after seeing it would be choosing the test set. Disclosed in `PREREG.md` sections 4 and 12; open decision P10.
4. **`config/policies.yaml`:** added `fusion_rule.min_share: 0.5` (the spec listed only keep_warm, history_only and plan_score). `history_only.smoothing: 1` is data only: `markov.py` is fixed at add-one, so the registry refuses any other value instead of ignoring it.
5. **`fusion_rule`:** as D2. Groups are numbered `fused_1..` in order of their first tool name; function order is sorted; a tool outside the vocabulary raises (like the Markov model). On the real training split it fuses calc.statistics_summary with chart.make_line_chart, chart.make_bar_chart with logs.count_by_level and logs.parse_log, and papers.get_abstract with papers.search_papers; rag stays one server function. Fused functions are not tied to an app (a tool may serve several apps).
6. **`keep_warm`:** as D3, `tick_ms = tau_fraction x keep_alive_s x 1000`; it also pings warm functions (that renews the idle timer). `tau_fraction` in (0, 1]. The engine stops ticking after the last task, which the tests check.
7. **`history_only`:** as D4 and D6; it raises if used before `layout` (plan_score returns no actions in that case; a silent no-op would corrupt results, so this one fails loudly).
8. **`registry.py`:** `build_policy(name, server_memory_mb, app_tools, keep_alive_s, params=None)` for all eight policies, parameters from `config/policies.yaml`, overridable for ablations. This also wires `plan_score` to the yaml (it was waiting on NK-01). Build a fresh policy for each run.
9. **Shared tests (NK-06):** for the seven non-oracle policies, a no-look-ahead test (two traces identical before 600 ms, different later tool and later plan; every event and action before 600 ms identical), shown not to be vacuous (a cheating stand-in fails it); byte-identical results for the same seed for all eight policies, and a policy object reused for a second run gives the same result.
10. **Mutation checks:** simple.py 11 mutants, fusion_rule 12, keep_warm 8, history_only 9, shared tests 4. Survivors: one no-op mutant, a doubled training set for history_only (the arg-max does not change on that table; counts are covered in `test_markov.py`), and two equivalent mutants. Gaps found and closed: layout order of `all_merged`, function order and tool-order independence of `fusion_rule`, `tau_fraction = 1`.
11. **Cold share recomputed on the test split** (`python scripts/cold_share.py haiku test`, output in `reports/cold_share_test_split.txt`, emulated, `all_separate` only): headline cell steady 6.5% (4.7 to 8.3 over seeds), sparse 63.9%, bursty 15.1%. Steady is still above the 5% line on average, but some seeds are below it.

## 2026-11-15 (second), P9 and P10 decided, duplicate-id guard, walk-through of three baselines

1. **P9 option (b) and P10 option (a) plus (c) decided by Harsh**, who also added a swapped-sides run (fit on the 12 test tasks, replay the 12 train tasks, the whole grid once, secondary table, no verdict). Written into `PREREG.md` sections 4, 8, 9, 10 and 13. Still a draft.
2. **Duplicate-id guard added** (branch `harsh/guards`, not merged). None existed: Haiku and Sonnet traces share 48 ids (`logs-1.r0` under both models), and `plan_score` keeps per-task state by task id. Now `emulate` raises on two arrivals with the same task id, and `make_arrivals` raises if the trace pool holds duplicate ids (so mixing both models in one pool fails; one model at a time works). 4 tests, including the real corpus.
3. **Walk-through on train-side real traces only** (emulated, cold 1000 ms, keep-alive 300 s, each policy fitted on the training tasks minus the one shown). No test-split trace was run. What it showed:
   - `fusion_rule`, logs-5.r0: fitted without logs-5, nothing about logs fuses, so the result equals `all_separate` (3 cold calls). The fit on all 12 training tasks does fuse chart.make_bar_chart with logs.count_by_level and logs.parse_log, but only because logs-5 is the one training task that calls chart.make_bar_chart (1 of 1 chains). One task decides that group. Also: two calls issued 1 ms apart to the same cold function both pay a cold start (a starting instance is not shared).
   - `history_only`, research-2.r0: the first prediction (papers.search_papers, 0.183 against 0.159 for logs.parse_log, nearly a tie) was right, so the first call is warm (30 ms instead of 1030 ms). It then predicted tools whose function was already warm (skipped), never predicted rag, and after the last call prewarmed calc (smaller-name tie-break on an unseen last tool), which no call uses. Net: one cold start saved, two prewarms, MCP cost 0.0000182 against 0.0000157.
   - `keep_warm`, report-3.r0 twice, 400 s apart: the first tick (at the first arrival) pings all five functions, including three the app never uses; a second tick at 240 s keeps them alive, so all four calls are warm. 10 prewarms, MCP cost 0.0000300 against 0.0000117 (2.6 times). The engine keeps ticking through idle gaps while any task has not finished, and stops after the last one, so keep_warm's idle cost after the replay is not counted.

## 2026-11-15, `PREREG.md` frozen, tag `prereg-v1`

Harsh said freeze. Added one line to section 12 (the three baseline walk-throughs were run on real train-side traces and their emulated costs seen; no test-split policy result seen), removed the DRAFT banner, tagged. From now on any change to `PREREG.md`, `config/workloads.yaml`, `config/policies.yaml`, `data/splits.json` or the policy code is post-hoc and goes here.

## 2026-11-15 (fourth), E1 runner built on synthetic traces only (branch `harsh/e1-runner`, not merged)

1. **What exists:** `src/pwarm/experiments/e1_run.py` (grid, paired arrivals, three sides: main, swapped, Sonnet headline-only, sensitivity variants at the headline cell, manifest and hashes), `e1_analysis.py` (win rule, guardrail on total cost with the MCP-only ratio beside it, H1 to H3 verdicts with the counted-workloads rule, 36-cell map, task-level cluster bootstrap with an exact weighted percentile), `e1_report.py` (writes `reports/e1.md` from a run folder), `synthetic_corpus.py` (fake traces with the real task ids), `tests/test_e1.py` (42 tests). 307 tests pass on the branch.
2. **Real mode is guarded:** `--real` is a separate flag, checks that tag `prereg-v1` exists, that `data/splits.json` matches the hash in `PREREG.md`, and that the frozen files are unchanged since the tag, before any trace is read (a test checks the order). It refuses a non-empty output folder. No real test trace has been run.
3. **H2 "matches" follows PREREG exactly:** non-inferior (upper end of the CI of the relative difference below +5%) and total cost no higher than `all_merged`'s; no guardrail condition in that branch (an earlier draft of the code added one; removed).
4. **Mutation checks on the statistics:** 28 mutants over two rounds; survivors were an equivalent mutant (`d_hi <= 0` with a 5% reduction cannot differ) and gaps that tests now cover (non-inferiority CI side, exactly 5% cold share, H2 cost condition, cost-ratio CI).
5. **Lost session:** the previous session ended while a timing script was running; its orphaned worker processes kept running and slowed the next test run (the suite looked hung). Killed. Timing was then redone cleanly on real TRAIN traces (fit and replay on train; an E1-shaped design but not an E1 side; results discarded): 0.27 s per run, 31.6 s per main chunk of 116 runs on one process; 8 processes ran 24 chunks in 103 s.

## 2026-11-15 (fifth), E1 run on the real test traces (SC-07, `prereg-v1`)

1. **Before the run (not post-hoc):** Harsh asked for three sanity checks at the top of the report, so the runner now stores an arrivals hash on every run record and `e1_report` computes (1) baseline cold share per workload and keep-alive against the frozen `PREREG.md` section 7 table, (2) oracle p95 at most every other policy's in every run, (3) one arrival hash per (side, workload, seed); the report is not written if one fails. 7 tests added, 314 pass. No frozen file was touched (`check_frozen_inputs` passed).
2. **Run:** `python -m pwarm.experiments.e1_run --real --out runs/e1 --workers 8`: 19,800 runs (main 8,640 + sensitivity 1,800, swapped 8,640, Sonnet 720), results hash `70b4a6f70af0231bf262ea160e2574a7c09e4226391b6876dfb8b93650a68602`, git head `834cae759bdfc541161174114acb6297111f89af`. Report `reports/e1.md`, manifest `reports/e1_manifest.json` (raw `runs/e1/` is git-ignored).
3. **Sanity checks all passed:** every cold-share number equals the frozen table to one decimal (including the min and max over seeds); oracle never above another policy in 15,750 run comparisons; 270 groups, one arrival hash each.
4. **No bug found, nothing changed after seeing results.** Diagnostic counts read from `runs/e1/results.jsonl` (not in the frozen analysis): at the headline cell the share of calls that are cold under `keep_warm` is still 21.5% in sparse and 5.1% in steady, although every function is pinged. Calls to a function whose only instance is busy start a new instance, so parallel calls to one function are cold under any policy (the stated-in-advance emulator assumption in `PREREG.md` section 11). In sparse, more than 5% of calls stay cold under every policy, so p95 sits at the cold-call latency (351 to 352 ms) for all of them. This is a property of the frozen design, not a defect; any change to it would be post-hoc.

## 2026-11-15 (sixth), E2 run and two POST-HOC exploratory tables (SC-08)

1. **E2 as frozen** (`PREREG.md` section 10): `python -m pwarm.experiments.e2_run --real --out runs/e2 --workers 8`, 1,890 runs (21 variants x 3 workloads x 30 seeds), all at the headline cell on the main side, same arrivals as E1. Report `reports/e2.md`, manifest `reports/e2_manifest.json`. Results hash `9ccb21f2ceed4276c7b4739dac5427f196f8a22f7319fea61ee4b34368f6adaa`. Sanity checks (stop if one fails): arrivals equal E1's, the references (plan_score, all_separate, all_merged x1) reproduce E1's run hashes, the variants that equal the reference (noise 0, k = 3, c_ms = 100, A4 = A7 c_ms = 0) reproduce it. All passed. No win rule, no verdict.
2. **Plan noise rule (a detail PREREG and SPEC leave open, chosen when E2 was built, before any E2 result was seen):** in every plan of every arrival, each planned entry is dropped with probability p, and in each of the len(plan) + 1 gaps one tool drawn uniformly from the 12-tool vocabulary is inserted with probability p. One generator per replication seeded by (seed, p), drawn in arrival order. Only the plan changes, never the steps. Alternative considered: adds only after kept entries (cannot add to an empty plan).
3. **Drift and long-chain splits** use the E1 per-call data of the headline cell (no rerun): drift trace = some call not covered under E0's multiset rule; long trace = at least 4 tool calls. 22% of the replay traces drift, 42% are long.
4. **POST-HOC and EXPLORATORY (added after E2 at Harsh's request; not part of any verdict; both tables are labelled so in `reports/e2.md`):** (a) the cost of `keep_warm` next to `plan_all` at the headline cell, from the E1 runs (MCP cost per replication, ratios with seed CIs, prewarms, cold starts); (b) for `plan_all` and `keep_warm` in the sparse workload, a breakdown of calls that were not warm by cause: cold with no instance, cold because a parallel call needed a second instance, waited for a prewarm that arrived late (the call joined an instance a prewarm was still starting; E1 does not count these as cold). Causes are derived from each run's recorded calls (a cold call is 'parallel' if another call to the same function, issued earlier, was still in flight); `exploratory_causes.py` replays the 60 runs with the E1 arrivals and checks each run hash against E1's (all equal). The emulator and the policies were not changed. `reports/e2_causes.json` holds the numbers.
5. **What table 2 shows (sparse, per replication of about 622 calls):** `plan_all` 8.0 cold with no instance, 134.0 cold because of a parallel call, 0 late-prewarm waits; `keep_warm` 0.0, 134.0, 0. This is a classification of the E1 runs, not a new result about policy quality.
