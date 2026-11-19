# Brief: Abstract

**Owner:** Harsh.
**Page budget:** 0.2 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); 0.15 pages in the 6-page version (provisional, assumptions not confirmed); about 150 to 200 words <!--n: word-count target, not data-->.
**Read time:** 2 minutes.
**All results mentioned are EMULATED.** Say "emulated" in the abstract.

---

## 1. What this section must achieve

Stand alone in under 200 words: the problem, the idea, how it was tested, the main result with its caveat, and the negative result. Lead with cold starts and the cold-call share, with the p95 verdict beside it.

## 2. Key facts (what to say, in this order)

1. **Problem.** Tool calls by LLM agents on serverless platforms pay cold starts.
2. **Idea.** The agent's plan lists the tools it will use before it starts; use it to prewarm function instances while the agent is in an LLM call.
3. **Method.** A deterministic emulator replays real agent traces (24 tasks for the test split, 24 fresh tasks used once) with swept cold-start and keep-alive values and three arrival patterns, under a pre-registered protocol (`PREREG.md` section 4, `PREREG_v2.md` section 5).
4. **Main result.** The policy `plan_width` (one instance per planned entry of a function) lowers the cold-call share compared with `plan_all`, in sparse from 24.4% to 8.3%, and the pre-registered p95 test is supported in two of three workloads (steady and bursty), not in the third (`reports/e1_v2.md`). The steady and bursty effects sit near the 5% cold-share line where p95 is sensitive (`PREREG_v2.md` section 8).
5. **Negative result.** Adding history and a cost test to the plan (`plan_score`) does not improve on the plan alone (`reports/e1.md`, `reports/e1_v2.md`).
6. **Caveat.** Emulated results with assumed constants, not measured on a cloud.

## 3. Tables and figures to include

None.

## 4. What not to claim

- No numbers beyond one or two (suggested: 24.4% to 8.3%, and "two of three workloads").
- No novelty claim over SpecBox, no "first", no "validated", no real-cloud claim.
- No SpecBox-style result as SpecBox's.
- No mechanism for the concentration of the gain; the abstract need not mention it.
- No names, repo link or "our earlier work" (double-blind).

## 5. Limitations to state

"Emulated" and "assumed constants" in one clause.

## 6. Source file for every number

| Number | Source |
| --- | --- |
| 24.4% and 8.3% cold share in sparse; verdicts | `reports/e1_v2.md` |
| 24 tasks per set | `PREREG.md` section 4, `PREREG_v2.md` section 5 |
| The 5% line | `PREREG_v2.md` section 8 |

## 7. Verify before writing

Write the abstract last, after Results and Discussion are final, and copy numbers from the Results section, not from this brief. Run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_abstract.md` on this brief. The CCGrid CFP asks for an abstract by 2026-11-24 (see `docs/briefs/README.md`): a registration abstract written before the Results section is final must say only what the final paper will keep.

## 8. Who to ask

Harsh (owner).
