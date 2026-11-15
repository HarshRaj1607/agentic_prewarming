# PREREG.md: pre-registration for E1 and E2

**STATUS: DRAFT (2026-11-09). NOT FROZEN. NOT TAGGED.** Harsh has not approved it. The tag `prereg-v1` is created only after he finalises the open decisions in section 13 and says so. Nothing in E1 or E2 has been run.

**Update 2026-11-10.** Harsh answered P1 to P8 "as recommended" with three additions (cost reporting in section 3, a baseline cold-share check in section 7, a task-level bootstrap in section 9). The check raised one new open decision, P9. Still a draft: Harsh has not said to freeze.

**Update 2026-11-15 (second).** Harsh answered P9 (option b) and P10 (seed 0 kept, plus a per-task breakdown) and added a swapped-sides run (sections 4, 8 and 10). All ten decisions are now made; the file is still a draft until Harsh says to freeze.

**Update 2026-11-15.** Nikhil had not started, so the baseline policies and the split (NK-01 to NK-06) were built by the agent on branches `nikhil/*`. The splits hash is filled (section 4) and the baseline cold share is recomputed on the test split (section 7). The split turned out lopsided (section 4); that is new open decision P10.

Everything below is emulated: recorded agent traces replayed through a deterministic emulator with assumed constants. No number here is a measured Lambda result.

## 1. What this file fixes

Once tagged, this file fixes the metric, the guardrail, the hypotheses, the policies and their parameters, the comparisons, the win rule, the data and the split, the workloads and the analysis. After the tag, any change goes in `docs/decisions.md` and is reported as post-hoc. Section 13 lists the decisions; P1 to P8 are decided, **P9 is open** (steady workload, section 7).

## 2. Hypotheses (from `PROJECT_BRIEF.md` section 7)

- **H1.** Plan-based prewarming (`plan_all`) lowers p95 against `all_separate`, within the cost guardrail.
- **H2.** `plan_score` matches or beats `all_merged` without paying for merged memory. "Matches" is defined in P2.
- **H3.** `plan_score` beats `plan_all` and `history_only`, mainly when agents drift from their plans. "Beats" means a win on both comparisons. "Mainly when agents drift" is exploratory (section 10), not part of the verdict.
- **Exploratory, no verdict:** the advantage is largest with sparse traffic and long tool chains.

## 3. Metric and guardrail

- **Metric.** p95 of tool-call latency, where latency is the return time minus the issue time of each tool call as the Actor sees it (includes cold start, waiting for a starting instance, and warm overhead). Pooled over all tool calls of one replication, linear-interpolation percentile (`pwarm.emu.p95_ms`). One number per replication, policy and cell.
- **Aggregation.** Mean over the 30 seeds of the replication p95, with a 95% percentile bootstrap CI (10,000 resamples over seeds, seed 0).
- **Cost guardrail (P1, decided).** Total cost = MCP function cost (including prewarm pings and billed init time) plus Actor cost, as the emulator reports it (`total_cost_usd`). A policy passes the guardrail in a cell if its mean total cost over the 30 seeds is at most 1.10 times the mean total cost of `all_separate` in the same cell. Margin 1.10 (the provisional value in SPEC 2.5) is frozen (P8, decided); "holds" means the point estimate of the mean cost ratio is at most 1.10 (P6, decided); the bootstrap CI of the paired cost ratio is reported alongside. The guardrail is checked for the first-named policy of a comparison, against `all_separate`.
- **MCP-only cost, always reported beside it.** For every guardrail check the report also gives the ratio of mean MCP function cost to `all_separate`'s, in the same cell. It is the cost the policies actually change. It does not decide a win; it is shown so the reader can see it.
- **The total-cost guardrail is weak, and the paper says so.** Actor (LLM) cost dominates the total. Emulated, `all_separate`, Haiku traces, cold start 300 ms, keep-alive 300 s, seeds 0 to 4 (a one-off check, script not kept in the repo; it is not a result about any policy): Actor cost is 28 times MCP cost in the steady workload, 10 times in sparse and 22 times in bursty. At a ratio of 28, a policy could raise its MCP cost to about 3.9 times the baseline and still pass a 1.10 guardrail on total cost. So passing the guardrail does not show that prewarming is cheap; the MCP-only ratio does.
- **Oracle.** `oracle` is an upper bound on latency only. Its cost is never reported (the emulator returns `None`), it is not in any comparison or guardrail, and the paper does not call it realistic.

## 4. Data and split

- **Corpus.** `data/traces/main/`: 24 tasks (3 apps x 8), 168 real traces (Haiku `claude-haiku-5-5`: 5 repetitions, 120 traces; `claude-sonnet-5-5`: 2 repetitions, 48 traces). Local MCP servers; tool timings are local, not Lambda; papers and the log are synthetic. The pilot and smoke traces are never used for results.
- **Split rule (decisions D5).** By task, never by trace. Trace ids carry the repetition (`logs-1.r0`); the task is the part before `.r`. For each app, sort its 8 task ids, shuffle with `numpy.random.default_rng(0)`, take 4 for training and 4 for testing: 12 and 12 tasks. All traces of a task (both models, all repetitions) go to the task's side. The lists are in `data/splits.json`; its SHA-256 (of the file as committed, LF line endings, forced by `.gitattributes`) is `1375ce9d340e15d9627d8c76ae35ebb6134ff49ec23a3d9ed3c03ddcb71ae729` (`python -m pwarm.split` prints it; written by `src/pwarm/split.py`, NK-01).
- **Use.** Everything fitted (the `history_only` and `plan_score` Markov model, the `fusion_rule` groups) uses training traces only. E1 and E2 replay test traces only. No parameter is tuned on the test split, and none is tuned at all: every parameter below is a fixed value.
- **The split as drawn (2026-11-15).** Test: logs-1, logs-2, logs-6, logs-8, report-1, report-2, report-4, report-6, research-1, research-5, research-6, research-7. Train: logs-3, logs-4, logs-5, logs-7, report-3, report-5, report-7, report-8, research-2, research-3, research-4, research-8. The rule gave this; nobody chose it. It is lopsided in three ways, counted on the Haiku traces (60 per side): traces with at least 4 tool calls, 25 in test and 7 in train; incomplete traces, 6 in test and 2 in train; traces with no tool call, 0 in test and 5 in train (all of report-8). The three long tasks (logs-6, report-6, research-6) are all in test. So the test split is harder than training: more long chains and more drift, and the `history_only` and `plan_score` models are fitted on easier tasks. The seed is not changed (P10): re-drawing after seeing this would be choosing the split.
- **Swapped sides (secondary sensitivity, added 2026-11-15).** Run E1 once more with the roles exchanged: fit on the 12 test tasks, replay the 12 train tasks. Same policies, parameters, constants, workloads and seeds. It shows how much the result depends on which tasks were drawn for test. Reported as a table of the headline comparisons per workload; it has no verdict and does not enter the win rule. Caveats: its replay side includes the five no-call report-8 traces and fewer long chains, and its fit side has the long, drifting tasks.
- **Duplicate ids.** Haiku and Sonnet traces share ids (`logs-1.r0` exists under both models: 48 ids). A replay draws from one model's traces only (P4), and the workload generator and the emulator raise an error if a replay holds duplicate ids (guard and tests, branch `harsh/guards`).
- **Which model's traces (P4, decided).** Proposed: Haiku traces are the primary corpus; Sonnet traces are a secondary robustness run at the headline cell.
- **Which traces (P7, decided).** Proposed: all test traces, including the incomplete ones (test split: Haiku 6, Sonnet 2). The traces with no tool call (report-8) are all on the training side, so the test split has none.

## 5. Policies and parameters (8 in E1)

All run on the all-separate layout (one function per tool server) unless stated. Memory sizes are an assumption (calc 128, chart 200, logs 400, papers 400, rag 512 MB), fixed and not swept.

| Policy | Definition and fixed parameters | Notes |
| --- | --- | --- |
| `all_separate` | Does nothing | Baseline for the guardrail |
| `all_merged` | One function per app, memory = largest member; a tool shared by two apps is duplicated, one function per app (D1) | Merged cold-start multiplier 1.0 in E1; swept 1.0, 1.5, 2.0 in A8 |
| `fusion_rule` | Fuse tools `a`, `b` if at least half of the training traces that call either call both; transitive closure; fused memory = largest member (D2) | Fusionize-inspired, not a reproduction |
| `keep_warm` | Ping every function every `tau_s = 0.8 x keep_alive_s` (D3) | `tau_fraction = 0.8` |
| `history_only` | First-order Markov, Laplace add-one, top-1 prediction; acts at `PLAN_READY` and every Actor `LLM_START`; skips a function already warm or starting (D4, D6) | Simplified stand-in for SpecBox-style prediction |
| `plan_all` | At `PLAN_READY`, prewarm each planned function once, skipping warm or starting ones (D6) | |
| `plan_score` | SPEC 2.4 as written: `k = 3`, `a0 = 0.8`, `drift_decay = 0.5`, `a_min = 0.2`, `c_ms = 100` | Same Markov model as `history_only` |
| `oracle` | Every call served warm; `uses_future = True` | Latency upper bound only |

`plan_score` treats a repeat of a planned tool beyond its planned count as drift, as SPEC says. The Actor treats the plan as guidance, not a rule; the paper states this.

## 6. Constants

- **Grid.** Cold start {100, 300, 1000, 3000} ms; keep-alive {60, 300, 900} s: 12 cells per workload.
- **Other assumptions, fixed at the midpoint of their range in E1:** warm overhead 12.5 ms (range 5 to 20), ping handler 5.5 ms (range 1 to 10). `remote_call_overhead_ms` is not used by the emulator (the Actor calls each tool directly); this is a limitation. Prices, region and init-billing rule as in `config/constants.yaml` at the tagged commit.
- **Sensitivity table (secondary).** At the headline cell (P3), rerun the primary comparisons with warm overhead 5 and 20 ms and ping handler 1 and 10 ms, one change at a time. Reported as a table. It does not change any verdict.

## 7. Workloads (P5, decided)

One replication = one seed = 200 task arrivals drawn with replacement from the test traces, with arrival times from the workload. The same seed gives the same arrivals for every policy (paired). Proposed values (assumptions, not measured; the corpus median task takes about 7 s for Haiku):

| Workload | Arrival process |
| --- | --- |
| steady | Poisson, mean gap 20 s |
| sparse | Poisson, mean gap 600 s (longer than keep-alive 60 and 300 s, shorter than 900 s) |
| bursty | Bursts of 10 tasks, gaps inside a burst exponential with mean 1 s, gaps between bursts exponential with mean 300 s |

No warm-up period is discarded: the start of a replication, with every function cold, is part of the system. Values are in `config/workloads.yaml` (assumptions; draft until the freeze). The generator is `src/pwarm/emu/workloads.py`.

### Baseline cold share (checked before the freeze, `all_separate` only)

Share of tool calls that are cold under `all_separate`, mean over 30 seeds (min to max over seeds). Emulated. Haiku traces of the **test split** only (60 traces, 12 tasks), as E1 will replay them (`python scripts/cold_share.py haiku test`). No policy is involved. The first version of this table (2026-11-10) used all 24 tasks and gave steady 6.8%, sparse 63.5%, bursty 15.3% at the headline cell.

| Workload | keep-alive 60 s | 300 s (headline) | 900 s |
| --- | --- | --- | --- |
| steady | 35.4% | **6.5%** (4.7 to 8.3) | 2.3% |
| sparse | 70.9% | **63.9%** (57.8 to 70.0) | 49.6% |
| bursty | 26.3% | **15.1%** (7.4 to 23.2) | 4.4% |

Values are for cold start 300 ms; the cold start changes the share by at most a few points (steady: 35.4% to 35.8% at 60 s across 100 to 3000 ms; bursty: 25.7% to 34.5% at 60 s, because a longer cold start keeps more instances busy when a burst arrives).

Why it matters: p95 can only move if more than 5% of the calls are cold. At or below 5% the 95th percentile is already a warm call, and no prewarming policy can lower it. At the headline cell the steady workload is 6.5%, only 1.5 points above that line, and some seeds are at 4.7%, below it; steady at 900 s (2.3%) and bursty at 900 s (4.4%) are below it. The steady headline test is therefore weak, not empty. Options and a recommendation are in P9.

## 8. E1 design

3 workloads x 8 policies x 4 cold starts x 3 keep-alives x 30 seeds (seeds 0 to 29) = 8,640 runs. A rerun gives identical hashes. Each run is labelled emulated.

The swapped-sides run (section 4) repeats the same 8,640-run grid with the two sides exchanged, once: 17,280 runs in all. The Sonnet robustness run (P4) is at the headline cell only.

## 9. Statistics and win rule

- **Paired difference.** For a comparison "A vs B" in one cell: per seed, `d_s = p95(A, s) - p95(B, s)`. Report the mean of `d_s` with a 95% percentile bootstrap CI over seeds (10,000 resamples, seed 0). Relative reduction = `-mean(d_s) / mean(p95(B))`.
- **Win (SPEC 2.6).** A beats B in a cell if (1) the CI of `d_s` is entirely below zero, (2) the relative reduction is at least 5%, and (3) A passes the cost guardrail in that cell. Otherwise "no clear difference". A significant loss is a CI entirely above zero with a relative increase of at least 5%.
- **Primary comparisons (SPEC 2.6):** `plan_all` vs `all_separate` (H1); `plan_score` vs `all_merged` (H2); `plan_score` vs `plan_all` and `plan_score` vs `history_only` (H3).
- **Verdict per hypothesis (P2, P3, P9, decided).** The verdict uses the headline cell of each workload (cold start 300 ms, keep-alive 300 s). A hypothesis is supported if its comparison(s) win in at least 2 of the 3 workloads at their headline cells. **Counted workloads (P9, option b).** A workload counts in the verdicts only if its baseline cold share (`all_separate`, mean over the 30 seeds, at the headline cell, on the frozen test split) is at least 5%, because below that p95 is already a warm call. A hypothesis is "supported" if its comparison(s) win in at least 2 counted workloads, and "not testable" if fewer than 2 workloads count. Computed value at the draft: steady 6.5%, sparse 63.9%, bursty 15.1% (section 7), so all three count; the cold share is reported again with the results. The other 33 cells per workload are reported in full as a map of where the effect holds and do not enter the verdict. 12 headline tests (4 comparisons x 3 workloads), no multiplicity correction; the 5% effect threshold is the practical guard.
- **Task-level cluster bootstrap (sensitivity, added 2026-11-10).** The seed bootstrap resamples arrival times and draws over a fixed test split of only 12 tasks, so it understates the uncertainty about new tasks. For every headline comparison, also resample the 12 test tasks with replacement (10,000 resamples, seed 0; unstratified, as in E0's `ratio_ci`). In each resample, for each policy pool every call, over all 30 seeds, whose arrival used a resampled task (a task drawn twice counts twice), compute the pooled p95, and take the difference A minus B and its relative reduction; report the 95% percentile interval beside the seed-based CI. The same arrivals are used for every policy, so the comparison stays paired. It is a sensitivity check and does not change the verdict; if the seed CI excludes zero and the task CI does not, the report says the result is not robust to the choice of tasks. The cost guardrail is not bootstrapped this way.
- **H2 "matches".** Proposed (P2): at a headline cell, H2 holds if `plan_score` beats `all_merged`, or if it is non-inferior (the upper end of the CI of the relative difference is below +5%) and its mean total cost is no higher than `all_merged`'s.
- **H3 "beats".** Both comparisons must win at the same headline cell.

## 10. E2 ablations and exploratory analyses

- **E2** runs on `plan_score` at mid-grid constants = the headline cell (P3), all 3 workloads, 30 seeds: A1 plan only (`a0 = 1`, `drift_decay = 1`); A2 `history_only`; A3 `drift_decay = 1`; A4 `c_ms = 0`; A5 plan noise (drop or add tools with probability 0, 0.1, 0.2, 0.4, applied to the plan only, with a fixed seed per replication); A6 `k` in {1, 2, 3, all}; A7 `c_ms` in {0, 50, 100, 200}; A8 `all_merged` multiplier {1.0, 1.5, 2.0}. Ablations are descriptive: no win rule, same paired-difference reporting against `plan_score`.
- **Drift split (exploratory, for H3's "mainly when agents drift").** A trace is a drift trace if at least one of its calls is not covered under the multiset rule (E0's definition). Report the p95 of the calls of drift traces and of non-drift traces separately, per replication. No verdict.
- **Per-task breakdown (P10, reported).** For every headline comparison, a table with one row per test task: the p95 of the calls of that task over the 30 seeds, for each policy in the comparison, and their paired difference. It shows whether a result comes from a few tasks (the test split is lopsided, section 4). No verdict.
- **Long chains and traffic (exploratory).** Long trace = at least 4 tool calls (corpus median is 2). Report the p95 of the calls of long traces, and the effect by workload. No verdict.
- **Model robustness (secondary, P4).** The headline comparisons on the Sonnet traces. No verdict.

## 11. Stated in advance, so they are not read as surprises

- At a 100 ms cold start `plan_score` never prewarms: `p` is at most 1, so `p x 100 > 100` never holds with `c_ms = 100` (`docs/decisions.md`, 2026-11-09). There it behaves like `all_separate`, so H3 is not expected to hold at that cell. This follows SPEC and is not a bug.
- `all_merged` has a cheaper layout for chains but a larger function and a possible multiplier (A8); any cost excess is reported, not hidden.
- Deviations from the cited systems (`fusion_rule`, `history_only`) are stated in the paper.
- `fusion_rule` rests on one training task for the chart group: `chart.make_bar_chart` is called by only one training task (logs-5), so its fusion with `logs.count_by_level` and `logs.parse_log` is decided by that one task. A fit that leaves logs-5 out fuses nothing for logs.
- `history_only`'s first guess is nearly a coin flip: from the start token the top tool (`papers.search_papers`, 0.183) barely beats the next (`logs.parse_log`, 0.159) in the walk-through, because the model is one table over all three apps.
- `keep_warm`'s idle cost after the last task is not counted: the engine stops sending ticks once every task has finished, so pings that a real deployment would keep paying are outside the replay. Its cost is therefore understated.
- Two concurrent calls to a cold function each pay a cold start: a starting instance is not shared between calls (an assumption of the emulator, not a measurement). This hits parallel tool calls under every policy.

## 12. Disclosures: what was seen before this draft

- E0 (`reports/e0.md`) used all 24 tasks, test tasks included. It is descriptive and tunes nothing. The `lead_llm` measure was added after seeing the pilot (post-hoc, `docs/decisions.md` 2026-11-06).
- Two real traces (research-1.r0, logs-8.r1) were walked through `plan_score` for code review, emulated, with a leave-one-task-out training set. No E1 or E2 number has been seen. Both tasks are in the test split (checked 2026-11-15), so those two are test traces; no number from them is used. The composition of the split (section 4) and the baseline cold share on it were seen before the freeze; no policy result has been.
- Plan adherence from E0 (coverage 0.986 by set, 0.894 by multiset) motivates H3's drift wording; it was seen before this draft.

## 13. Decisions (P1 to P8 answered 2026-11-10 as recommended; P9 and P10 answered 2026-11-15)

The "Recommendation" column is what was proposed and approved. P9: option (b). P10: option (a) plus (c), and Harsh added the swapped-sides run.

| Id | Question | Options | Recommendation |
| --- | --- | --- | --- |
| P1 | Which cost to compare in the guardrail | (a) total = MCP + Actor (SPEC 2.5); (b) MCP only | **Decided (a)**, with the MCP-only ratio always reported beside it and the weakness of the total-cost guardrail stated (section 3) |
| P2 | How a hypothesis gets its verdict, and what "matches" means for H2 | Verdict: (a) headline cell per workload, supported if it wins in at least 2 of 3 workloads; (b) whole grid, supported if wins in at least half of 36 cells and no significant loss; (c) counts only, no verdict. "Matches": (i) strict win only; (ii) win, or non-inferior within 5% and not costlier | Verdict (a): one pre-declared cell per workload avoids testing 36 cells; the grid stays as a map. "Matches" (ii): H2's wording says "matches or beats", and (i) would turn "matches" into "beats" |
| P3 | The headline and mid-grid cell (SPEC says "mid-grid" without a value) | (a) cold 300 ms, keep-alive 300 s; (b) cold 1000 ms, keep-alive 300 s | (a). It is the harder case for prewarming (smaller cold start, less to hide), and E2's A7 (`c_ms` 0 to 200) is informative there: at 300 ms a planned function can fail `c_ms = 200` after a drift (trust 0.4 gives 120 ms), at 1000 ms it cannot (400 ms). Choosing it before results avoids picking the cell that flatters us. Keep-alive 300 s is the middle of the grid either way |
| P4 | Which model's traces E1 replays | (a) Haiku only; (b) Sonnet only; (c) both pooled; (d) Haiku primary, Sonnet secondary robustness at the headline cell | (d). Haiku has 5 repetitions (120 traces) against Sonnet's 2 (48), and the pooled mix of 5:2 would be an artefact of how many repetitions we ran. E0 shows the two differ in drift (multiset coverage 0.866 Haiku, 0.965 Sonnet), so a second look matters. Fit each run on its own model's training traces; Sonnet's training set is thin (24 traces), stated as a limitation |
| P5 | Workload parameters and size (SPEC names the three types, gives no values) | Values in section 7; tasks per replication 100, 200 or 500 | Section 7 values and 200 tasks. They are assumptions; the sparse gap is chosen to straddle the keep-alive grid as SPEC requires. Emulation is cheap (100 tasks took 0.05 s on this machine, one local measurement), so 8,640 runs are minutes, not hours |
| P6 | How the guardrail "holds" | (a) point estimate: mean total cost ratio at most 1.10 per cell; (b) the upper end of a bootstrap CI of the paired cost ratio at most 1.10 | (a), matching SPEC's wording; the CI of the ratio is reported alongside |
| P7 | Which test traces are replayed | (a) all, including incomplete and no-call traces; (b) completed only | (a). Dropping failed or no-call traces keeps only easy tasks and flatters every policy. The same traces enter training |
| P8 | Guardrail margin | (a) 1.10 (SPEC's provisional value); (b) 1.05; (c) 1.20 | (a). SPEC gives it and nothing in the project argues for another; changing it after E1 is not allowed once frozen |
| **P9 (decided: b)** | The steady workload has a baseline cold share of only 6.5% on the test split at the headline cell (section 7), so its p95 test is weak | (a) keep the headline cell for all workloads, no rule; (b) keep it, and pre-register a rule: a workload counts in the verdicts only if its baseline cold share at the headline cell, computed on the frozen test split, is at least 5%; a hypothesis is supported if it wins in at least 2 counted workloads, and "not testable" if fewer than 2 count; (c) move the headline keep-alive to 60 s (shares 35%, 71%, 26%); (d) a different headline keep-alive per workload; (e) change the steady arrival gap until its cold share is higher | (b). Steady is marginal, not near zero: 6.5% (mean over seeds, on the real test split) is above the 5% line, so with today's numbers all three workloads count; "baseline cold share" in the rule means this mean over the 30 seeds. The 5% threshold is not tuned: it is the point where p95 stops being a cold call. (c) gives a strong test but puts the headline at the grid edge, where prewarming has the most to gain, and loses the "harder case" argument of P3. (d) and (e) pick the setting after seeing the cold share, which favours prewarming and is hard to defend. The full 36-cell map is reported either way |
| **P10 (decided: a + c, plus swapped sides)** | The seed-0 split is lopsided: the test side has the long, drifting tasks and none of the no-call tasks (section 4) | (a) keep seed 0 as the rule says; (b) pick another seed now; (c) keep it, and add a per-task breakdown of every headline comparison | (a), plus (c) as a reported table. The rule was fixed before the split was drawn (D5); choosing another seed after seeing the lists is choosing the test set, and with 12 test tasks any seed will be lopsided in some way. The harder test side makes it a conservative test of plan_score's training, and the limitation is stated in the paper |

Before the freeze: Harsh says freeze. Then remove the DRAFT banner and commit. Tag `prereg-v1` only when Harsh says so. The split file and its hash are final; the hash only changes if the rule or `apps.yaml` changes.
