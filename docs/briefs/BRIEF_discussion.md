# Brief: VII. Discussion and Limitations

**Owner:** Harsh.
**Page budget:** 0.75 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); in the 6-page version (provisional, assumptions not confirmed) Discussion and Results share one section, "Results and Discussion", of 1.6 pages, and the owners split it.
**Read time:** 5 minutes.
**Everything here is EMULATED.**

---

## 1. What this section must achieve

It must say what the results mean without going past them, and gather the limitations a reviewer will look for, in one place, in plain words. It interprets only what the data support; where the data do not support an explanation, it says the cause is not identified. It is the place to be explicit about what was negative.

## 2. Key facts (what to say)

1. **What the evidence supports.** In the emulator, using the plan to start several instances of a function (one per planned entry) removes cold calls that parallel tool calls cause, and the pre-registered p95 test is supported on the fresh tasks in steady and bursty, not in sparse (`reports/e1_v2.md`). The cold-call share falls in all three workloads (sparse from 24.4% to 8.3%, `reports/e1_v2.md`), so the policy does what it is built to do even where p95 does not move.
2. **The p95 metric hides part of the effect, and exaggerates another part.** p95 can only move while more than 5% of the calls are cold. In sparse the cold share stays above the line and p95 does not move; in steady and bursty `plan_width`'s cold share is within 2 points of the line (4.8% and 5.6%), where p95 reacts strongly to small changes (`PREREG_v2.md` section 8, `reports/e1_v2.md`). The reader should look at the cold share and at p95 together.
3. **Where the gain sits is not explained.** The gain is concentrated in a few tasks (POST-HOC: 3 of 23 in steady, 7 in sparse, 5 in bursty carry 99.6%, 98.8% and 98.9% of it, `reports/e1_v2_post_hoc.md`); their parallel shares are mixed, from 27% to 67%, and several tasks with similar shares do not change (`reports/e1_v2_post_hoc.md`, `reports/e1_v2.md`). The cause is not identified. Say so and name it as open work; do not offer a mechanism.
4. **The train-side estimate pointed the other way.** The estimate on the train tasks expected the largest gain in sparse and small gains elsewhere; the fresh tasks showed the reverse pattern (`reports/plan_width_train_estimate.txt`, `reports/e1_v2.md`). The fresh tasks are also more parallel (46.2% of calls overlap, against 35.6%, `PREREG_v2.md` section 11). The honest reading: the size and the workload pattern of the gain depend on the task set, and two sets of 24 tasks do not settle it.
5. **`plan_score` is a negative result.** Adding history, a drift rule and a cost test to the plan did not improve on `plan_all` in either set (H3 and R3 not supported; the plan-only ablation gives the same p95, `reports/e1.md`, `reports/e1_v2.md`, `reports/e2.md`). A likely reason is not claimed here. The plan was already a strong signal (coverage 0.986 by set membership, `reports/e0.md`), and the policy's added parts are not what limited latency; present this as a possibility, not as a finding.
6. **Relation to prior work.** `history_only` is close to SpecBox's predictor without its probability gate; the SpecBox-style stand-ins prewarm little or nothing at the threshold taken from the paper (`reports/e1_v2.md`, `docs/prior_work_notes.md`). They are not reproductions and say nothing about SpecBox's own results. No novelty claim over SpecBox is made.

## 3. Tables and figures to include

None. A short bulleted limitations list is allowed if space permits; otherwise one paragraph.

## 4. What not to claim

- Do not give a mechanism for why a few tasks carry the gain, and do not say it is "because" they are parallel-heavy.
- Do not say the results "show" real-cloud benefit. They show an effect in an emulator under assumed constants.
- Do not say `plan_width` is best in general, or that plan-based prewarming "works"; say what held on which workload.
- Do not claim the p95 verdict alone proves a latency gain in steady: its baseline cold share is slightly above the 5% line and `plan_width` ends within 2 points of it.
- Do not claim novelty over SpecBox, or that the SpecBox-style variants represent SpecBox.
- Do not explain why `plan_score` failed as if it were established.
- Do not mention the repo link, author names or "our earlier work".

## 5. Limitations to state (the list for this section; one sentence each)

- **Emulated, not validated.** All results are from a deterministic emulator with assumed constants; the emulator is verified by tests and hand-walked traces, not validated against a real deployment (`SPEC.md` section 6).
- **Assumed constants.** Cold start and keep-alive are swept ranges; AWS publishes neither (`config/constants.yaml`). Rankings, not absolute numbers, are the claim.
- **Local tool timings.** The recorded tool times come from local servers, not Lambda; the papers and the log are synthetic (`PREREG.md` section 4).
- **Small corpus, few models.** 24 tasks per set; Haiku is primary and Sonnet a secondary check (`PREREG.md` section 4).
- **Fresh tasks are more parallel** than the v1 tasks (46.2% against 35.6%), which favours `plan_width`; fresh tasks were used once (`PREREG_v2.md` sections 5 and 9).
- **One instance per request, and a starting instance is not shared**: the premise of `plan_width` is an emulator assumption (`PREREG.md` section 11).
- **No tool-to-tool calls between fused functions are modelled**, so the fusion baselines carry no remote-call cost (Setup section).
- **`plan_width` has no top-up and the plan has no timing**, so some prewarmed instances are never used (`PREREG_v2.md` section 3).
- **The total-cost guardrail is weak** because Actor cost dominates; the MCP-only ratio is reported beside it (`PREREG.md` section 3).
- **`keep_warm` idle cost after the last task is not counted**, so its cost is understated (`PREREG.md` section 11).
- **The SpecBox-style variants are descriptive stand-ins** with the differences listed in `PREREG_v2.md` section 3b.
- **Task-level uncertainty is large**: the task-level interval barely excludes 0 where `plan_width` wins (`reports/e1_v2.md`).
- **No multiplicity correction** over six comparisons per workload; the 5% effect threshold is the guard (`PREREG_v2.md` section 4).

## 6. Source file for every number

| Number | Source |
| --- | --- |
| Cold shares 24.4%, 8.3%, 4.8%, 5.6% | `reports/e1_v2.md` (p95 with cold share table) |
| 3 of 23, 7, 5 tasks; 99.6%, 98.8%, 98.9%; 27% to 67% | `reports/e1_v2_post_hoc.md` |
| 46.2% against 35.6% | `PREREG_v2.md` section 11, `reports/parallel_share.txt` |
| Coverage 0.986 | `reports/e0.md` |
| Train-side estimate | `reports/plan_width_train_estimate.txt` |
| Twenty-four tasks per set, trace counts | `PREREG.md` section 4, `PREREG_v2.md` section 5 |

## 7. Verify before writing

- Key fact 5 offers a possible reason for the `plan_score` result; the repo has no experiment that tests it. Keep it hedged or drop it.
- Check each limitation against its source line before it goes in; the list is long and the page budget is short, so choose the five or six that matter most to a reviewer (suggested: emulated and not validated; assumed constants; fresh tasks more parallel and used once; one instance per request; weak guardrail; task-level uncertainty).
- Run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_discussion.md`.

## 8. Who to ask

Harsh (owner). Emulator limits: Nikhil. Whether a limitation is stated the way the data card or the traces record it: Ishita.
