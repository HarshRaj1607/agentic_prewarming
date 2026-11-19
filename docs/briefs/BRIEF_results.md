# Brief: VI. Results

**Owner:** Harsh.
**Page budget:** 2.5 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); in the 6-page version (provisional, assumptions not confirmed) Results and Discussion share one section, "Results and Discussion", of 1.6 pages, and the owners split it. This is the biggest section.
**Read time:** 10 minutes.
**Everything here is EMULATED:** recorded agent traces replayed through the emulator with assumed constants. No number is a measured Lambda result. Say so in the section's first sentence.

---

## 1. What this section must achieve

It must lead with what the policies do to **cold calls**, and put the pre-registered **p95 verdict** right beside it, so a reader sees both the mechanism (how many calls are cold) and the outcome (p95). It must report `plan_width` as the main policy, `plan_score` as a negative result, the SpecBox-style variants as descriptive stand-ins, and the concentration of the `plan_width` gain as a POST-HOC observation without a verdict. Every claim carries its limit in the same sentence.

## 2. Key facts (what to say, in this order)

1. **`plan_width` cuts cold calls in every workload; p95 only moves a lot once the cold share is near or below about 5%.** On the fresh tasks (E1-v2, `PREREG_v2.md`, headline cell cold start 300 ms and keep-alive 300 s), the cold-call share under `plan_all` is 5.5% in steady, 24.4% in sparse, 8.5% in bursty; under `plan_width` it is 4.8%, 8.3% and 5.6% (`reports/e1_v2.md`, p95 with cold share table). The pre-registered verdict: H4 (`plan_width` vs `plan_all`) and H5 (`plan_width` vs `keep_warm`) are SUPPORTED, because they win in steady and bursty and not in sparse (`reports/e1_v2.md`, verdict table). The p95 values are 178 against 250 ms in steady, 265 against 343 ms in bursty, and 349 against 358 ms in sparse (`reports/e1_v2.md`). In sparse the cold share fell from 24.4% to 8.3% but stayed well above 5%, and p95 hardly moved. Bursty shows that 5% is a rule of thumb and not a switch: `plan_width` has a 5.6% cold share there, above the line, and p95 still drops from 343 to 265 ms. The 5% line is a rule of thumb on a mean over seeds (`PREREG_v2.md` section 8); do not write it as a threshold that p95 follows exactly.
2. **Read the steady and bursty wins together with their cold share.** `plan_width`'s cold share is 4.8% in steady and 5.6% in bursty, both within 2 points of the 5% line, where p95 is threshold-sensitive and a small change in cold share can give a large change in p95 (`PREREG_v2.md` section 8, `reports/e1_v2.md`). The baseline cold share in steady is only 7.0%, slightly above the 5% line that makes a workload count (`reports/e1_v2.md`). The seed-bootstrap intervals exclude 0 (steady: -72 ms [-108, -37]; bursty: -78 ms [-116, -42]), but the task-level interval, which resamples tasks, only barely excludes 0 (steady [-248, -0]; bursty [-272, -1]) (`reports/e1_v2.md`, primary comparisons).
3. **The extra instances raise the MCP bill, most in sparse, and the total-cost guardrail is weak.** MCP cost ratio of `plan_width` against `all_separate`: 1.02 in steady, 1.19 in sparse, 1.04 in bursty (`reports/e1_v2.md`, cost table). Say plainly that in sparse the MCP cost ratio is 1.19 (19% more) while p95 barely moves (349 against 358 ms); do not call that cost small. The total-cost guardrail passes only because the Actor (LLM) cost dominates the total. The total cost ratio is 1.00, 0.98 and 0.99 and passes the 1.10 guardrail, but Actor (LLM) cost dominates the total (`reports/e1_v2.md`, primary comparisons; `PREREG.md` section 3), so always print the MCP-only ratio beside it. Prewarms per replication in sparse: 397 for `plan_width`, 235 for `plan_all`, 2,546 for `keep_warm` (`reports/e1_v2.md`, cost table).
4. **`plan_score` is a negative result, and it replicates.** H3 on the v1 test split and R3 on the fresh tasks are NOT SUPPORTED: `plan_score` does not beat `plan_all` and `plan_score` beats `history_only` only in steady (`reports/e1.md`, `reports/e1_v2.md`, verdict tables). `plan_score` and `plan_all` have the same p95 to within a few milliseconds (fresh: 260 against 250 ms in steady, 358 against 358 ms in sparse, 343 against 343 ms in bursty, `reports/e1_v2.md`). In E2, the variant that uses the plan only gives the same p95 as `plan_score` (steady 221 ms both, `reports/e2.md`, ablations). H1 and R1 (`plan_all` vs `all_separate`) are also NOT SUPPORTED: the win is in steady only (`reports/e1.md`, `reports/e1_v2.md`). H2 and R2 (`plan_score` vs `all_merged`) are SUPPORTED on both sets, but check how: on the test split the win is in steady (+17.6%) and the other two workloads rest on the pre-registered "matches" clause, and on the fresh tasks steady shows no win (`reports/e1.md`, `reports/e1_v2.md`, `PREREG.md` section 9). Do not present H2 or R2 as a clear win for `plan_score` over merging.
5. **The SpecBox-style variants are descriptive stand-ins, not reproductions of SpecBox** (`PREREG_v2.md` section 3b). With the 0.6 threshold (taken from the SpecBox paper, not tuned) `specbox_style_tool` prewarms nothing and equals `all_separate` (p95 338, 358 and 345 ms, cold share 7.0%, 55.7%, 14.2%; zero prewarms); `specbox_style_server` acts after some calls (p95 319, 358 and 342 ms, cold share 6.3%, 52.8%, 12.4%) (`reports/e1_v2.md`, p95 with cold share and cost tables). This was stated in advance (`PREREG_v2.md` section 9). No comparison, no verdict, no ranking of the two. `history_only` is close to SpecBox's predictor without its probability gate (`docs/prior_work_notes.md` section 4).

Then, in this order and each in one or two sentences:

6. **Why the fresh result differs from the train-side estimate.** Fresh tasks are more parallel: 271 of 587 tool calls (46.2%) overlap another call of the same task, against 175 of 492 (35.6%) in v1 (`PREREG_v2.md` section 11, `reports/parallel_share.txt`). The estimate made on the 12 train tasks before the fresh run expected a large gain in sparse (345 to 58 ms) and small gains in steady and bursty (`reports/plan_width_train_estimate.txt`, `PREREG_v2.md` section 9). The fresh run showed the opposite pattern: large gains in steady and bursty, a small one in sparse. State this as a fact; the estimate was a size estimate, not a prediction to be scored, and no cause for the difference is claimed here.
7. **POST-HOC: where the gain sits** (`reports/e1_v2_post_hoc.md`; no verdict, not part of `PREREG_v2.md`). For `plan_width` against `plan_all` at the headline cell, the gain is carried by a few tasks: 3 of 23 tasks with calls in steady, 7 in sparse and 5 in bursty changed by 50 ms or more; none got worse; those tasks carry 99.6%, 98.8% and 98.9% of the total gain (`reports/e1_v2_post_hoc.md`, summary table). The gaining tasks are not simply the most parallel ones: their parallel shares run from 27% to 67% (`reports/e1_v2_post_hoc.md`), and in steady, tasks with a parallel share of 60% to 67% (logs-15, logs-16, research-10) change by 1 ms or less while research-15 at 65% gains 266 ms (`reports/e1_v2.md`, per-task tables). **The cause is not identified.** Do not give a mechanism. The question "what distinguishes the gaining tasks" is a backlog item in `SPRINT.md`, not an experiment of this paper.
8. **Secondary results, one sentence each, no verdict.** Sonnet traces at the headline cell: `plan_width` against `plan_all` is +15.2% in steady, +5.9% in bursty, +1.7% in sparse (`reports/e1_v2.md`, Sonnet table). Direction: in that table the figure is the relative reduction in p95, (p95 of the second-named policy minus p95 of the first-named) divided by p95 of the second, so a plus sign means the first-named policy, `plan_width`, has the lower p95; in steady `plan_width` is 252 ms and `plan_all` 297 ms, a 15.2% reduction. Write it as a reduction in p95 and name which policy is lower. Sensitivity: changing the warm overhead to 5 or 20 ms and the ping handler to 1 or 10 ms, one at a time, changes no status in any row (`reports/e1_v2.md`, sensitivity table). The v1 swapped-sides run (fit on test, replay train) is a sensitivity check and is not a verdict (`reports/e1.md`). The map over the 36 grid cells is in `reports/e1_v2.md`; mention it in one sentence and do not read cells as verdicts.

## 3. Tables and figures to include

The four LaTeX assets are in `paper/generated/` and are generated from `reports/e1_v2.md` by `scripts/make_paper_assets.py` (a test checks that every number equals the report). **The agent did not compile the LaTeX** (no LaTeX run here). The PNG and PDF previews in `paper/generated/preview/` are matplotlib renderings of the same numbers, to look at the content; they are not LaTeX output and the layout will differ.

| Asset | File (preview) | One-line caption |
| --- | --- | --- |
| Figure | `paper/generated/fig_cold_share.tex` (`paper/generated/preview/fig_cold_share.png`) | Share of tool calls that were cold, by policy and workload at the headline cell (emulated; mean over seeds); p95 can only move while more than 5% of the calls are cold. |
| Table | `paper/generated/tab_p95_cold.tex` (`paper/generated/preview/tab_p95_cold.png`) | p95 tool-call latency (mean over seeds, 95% bootstrap CI) and the share of cold calls at the headline cell (emulated). |
| Table | `paper/generated/tab_verdicts.tex` (`paper/generated/preview/tab_verdicts.png`) | Hypotheses on the fresh tasks at the headline cell by the pre-registered rules (emulated); R1 to R3 replicate the v1 hypotheses. |
| Table | `paper/generated/tab_cost.tex` (`paper/generated/preview/tab_cost.png`) | Cost per replication at the headline cell (emulated): MCP cost, its ratio to `all_separate` with a 95% CI, total cost, prewarms and cold starts. |

**Page cost warning.** All four are full-width floats (`table*`, `figure*`), and the section has 2.5 pages. They will not all fit with the text. Recommendation (Harsh decides): keep the p95-with-cold-share table and the verdict table; keep the cold-share figure only if it fits (it repeats the cold-share column of the table as bars against the 5% line, which is the picture of key fact 1); shrink or move the cost table. Check after compiling.

The v1 verdicts (H1 to H3) have no asset yet: give them in one sentence or one short table written by hand from `reports/e1.md`.

## 4. What not to claim

- Do not say `plan_width` "wins" or "reduces p95 by 28.7%" (steady, `reports/e1_v2.md`) without the workload and the cold share. It wins in steady and bursty, not in sparse, and the cold shares are near the 5% line.
- Do not call the fresh-task result a generalisation test of everything: the fresh set is 24 tasks of the same pattern, used once, with a mix written from a brief (`PREREG_v2.md` section 5).
- Do not give a mechanism for the concentration of the gain, and do not say the gaining tasks are the parallel-heavy ones. The data do not show that (key fact 7).
- Do not describe sparse as "no benefit": the cold share falls from 24.4% to 8.3% (`reports/e1_v2.md`); p95 stays because 8.3% is still above the 5% line.
- Do not call the SpecBox-style variants SpecBox, call either of them better, or compare them to `plan_width` with a verdict.
- Do not call `plan_score` a success, and do not hide that H2 and R2 rest partly on the "matches" clause.
- Do not report the oracle's cost; it is a latency bound only.
- Do not mix the v1 test-split numbers and the fresh-task numbers into one table without labelling the set. They are separate runs with separate pre-registrations (`PREREG.md`, `PREREG_v2.md`).
- Do not call the post-hoc table a result, a hypothesis or a verdict. Label it POST-HOC every time.
- Do not call anything "validated" or "measured on AWS".
- Do not mention the repo link, author names or "our earlier work".

## 5. Limitations to state (in this section, one sentence each)

- Emulated, not measured; the emulator is verified, not validated (Setup section).
- The fresh tasks are more parallel than the v1 tasks (46.2% against 35.6% of calls), which favours `plan_width` (`PREREG_v2.md` section 9); a win here may overstate the effect on less parallel workloads.
- Steady is only slightly above the 5% line (7.0%), and `plan_width`'s cold share in steady and bursty is within 2 points of it (`reports/e1_v2.md`).
- The task-level interval barely excludes 0 in steady and bursty (`reports/e1_v2.md`).
- The total-cost guardrail is weak because Actor cost dominates; the MCP-only ratio is shown beside it.
- Six comparisons per workload, no multiplicity correction; the 5% effect threshold is the practical guard (`PREREG_v2.md` section 4).
- The fresh tasks were used once, for this test, and any later idea tested on them would no longer be held out (`PREREG_v2.md` section 5).
- `keep_warm` idle cost after the last task is not counted, so its cost is understated (`PREREG.md` section 11).

## 6. Source file for every number

| Number or claim | Source file |
| --- | --- |
| Verdicts H4, H5, R1 to R3 and per-workload yes or no | `reports/e1_v2.md` (verdict table) |
| p95 and cold share per policy and workload | `reports/e1_v2.md` (p95 with cold share table) |
| Cost ratios, prewarms, cold starts | `reports/e1_v2.md` (cost table and primary comparisons) |
| Seed and task-level intervals | `reports/e1_v2.md` (primary comparisons) |
| Baseline cold share, counted workloads | `reports/e1_v2.md` (first tables) |
| Parallel share 46.2% against 35.6% | `PREREG_v2.md` section 11, `reports/parallel_share.txt` |
| Train-side estimate | `reports/plan_width_train_estimate.txt`, `PREREG_v2.md` section 9 |
| Post-hoc concentration | `reports/e1_v2_post_hoc.md`; per-task rows in `reports/e1_v2.md` |
| v1 verdicts and numbers | `reports/e1.md` |
| Ablations | `reports/e2.md` |
| Sonnet and sensitivity | `reports/e1_v2.md` (secondary and sensitivity tables) |
| Run size and hash | `reports/e1_v2.md` (15,390 runs), `reports/e1_v2_manifest.json` |
| Asset tables | `paper/generated/tab_*.tex`, `paper/generated/fig_cold_share.tex` |

Run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_results.md` after every edit. It checks that each number in the brief appears in a file named in the brief. It cannot check that the number is the right one for the sentence.

## 7. Verify before writing

- Read every sentence of key fact 4 against `reports/e1.md` and `reports/e1_v2.md`: in particular how H2 and R2 reach SUPPORTED in sparse and bursty. The brief reads it as the pre-registered "matches" rule (`PREREG.md` section 9); the agent did not re-derive the rule from `src/pwarm/experiments/e1_analysis.py` for this brief.
- Check that the cold-share numbers in the text equal the table you print; the asset generator checks them, hand-written sentences are not checked except by the number checker.
- The LaTeX was not compiled. Compile and look at the page count: four full-width floats in 2.5 pages is unlikely to fit.
- The "one-off" ratio of Actor to MCP cost in `PREREG.md` section 3 was computed on the v1 headline cell and a few seeds; it was not repeated on the fresh tasks. If you quote a ratio for the fresh run, compute it from the MCP and total cost columns of `reports/e1_v2.md` and say how.
- The v1 swapped-sides and Sonnet tables are in `reports/e1.md`; if a sentence about them goes in, copy the numbers from there.

## 8. Who to ask

Interpretation and what to put in or cut: Harsh (owner). Emulator behaviour behind a number: Nikhil. An independent number audit once a draft exists: Ishita.
