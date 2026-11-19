# Brief: VIII. Conclusion and Future Work

**Owner:** Harsh.
**Page budget:** 0.25 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); 0.2 pages in the 6-page version (provisional, assumptions not confirmed).
**Read time:** 2 minutes.
**All results mentioned are EMULATED.**

---

## 1. What this section must achieve

In a few sentences: say what was done, what held and what did not, and what comes next. It adds no new result, no new number and no new claim beyond the Results and Discussion sections.

## 2. Key facts (what to say)

1. **What was done.** Plan-based prewarming policies were compared with layout, fusion, keep-warm and history baselines in a deterministic emulator driven by real agent traces, under a pre-registered protocol, on a test split of 12 tasks and on 24 fresh tasks used once (`PREREG.md` section 4, `PREREG_v2.md` section 5).
2. **What held.** The main policy, `plan_width`, lowers the share of cold calls compared with `plan_all` in all three workloads, and the pre-registered p95 test is supported in steady and bursty and not in sparse (`reports/e1_v2.md`).
3. **What did not.** Adding history, a drift rule and a cost test to the plan (`plan_score`) gave no gain over the plan alone on either set (`reports/e1.md`, `reports/e1_v2.md`).
4. **What is open.** The gain is concentrated in a few tasks and the cause is not identified (POST-HOC, `reports/e1_v2_post_hoc.md`).
5. **Future work** (only items already in the `SPRINT.md` backlog; no new ideas here): validate on a real deployment if credits ever appear; find what distinguishes the tasks that gain; a set-based drift rule for `plan_score`; history conditioned on the app; a cost threshold that scales with the cold start; compare against the full positioning of related work once all papers are read.

## 3. Tables and figures to include

None.

## 4. What not to claim

- No new claim, number or policy that is not in the Results section.
- Do not call the result a confirmation that plan-based prewarming works in general; it is an emulated effect on two sets of 24 tasks.
- Do not claim a real-cloud benefit or novelty over SpecBox.
- Do not name authors or mention the repo link.

## 5. Limitations to state

One clause pointing back: emulated, assumed constants, small corpus.

## 6. Source file for every number

| Number | Source |
| --- | --- |
| 12 test tasks | `PREREG.md` section 4 |
| 24 fresh tasks | `PREREG_v2.md` section 5 |
| Verdicts | `reports/e1_v2.md` |
| Future-work list | `SPRINT.md` section 6 (backlog) |

## 7. Verify before writing

Check that every sentence repeats something the Results or Discussion sections say. The future-work list must match the backlog in `SPRINT.md`; the item "what distinguishes the gaining tasks" is there as a backlog item, not as a planned experiment.

## 8. Who to ask

Harsh (owner).
