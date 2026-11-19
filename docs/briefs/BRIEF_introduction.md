# Brief: I. Introduction

**Owner:** Ishita. Harsh rewrites the contribution paragraph after the Results are final.
**Page budget:** 0.9 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); 0.6 pages in the 6-page version (provisional, assumptions not confirmed).
**Read time:** 5 minutes. Written in plain words; no code knowledge needed.
**All results mentioned are EMULATED** (a simulator driven by real agent runs), not measured on a real cloud.

---

## 1. What this section must achieve

It must make a reader who does not know the area understand, in under a page, the problem (tool calls by LLM agents suffer cold starts on serverless platforms), the idea (the agent writes a plan of the tools it will use before it starts, and that plan can be used to warm the right functions in time), what was done to test it, and what was found, including what did not work. It should end with a short list of contributions that claim only what the evidence supports.

## 2. Key facts (what to say)

1. **The problem.** LLM agents call external tools, often through the Model Context Protocol (MCP). Hosting each tool server as a serverless function is cheap and elastic, but a call that finds no ready instance waits for a cold start. The FAME system (`paper/refs.bib`, key `kollorath2026fame`) runs each MCP tool server as its own function (taken from `PROJECT_BRIEF.md` section 4; not verified against the paper here: Ishita to check). Cloud providers do not publish a cold-start time or an idle-instance lifetime, so the paper sweeps both (`config/constants.yaml`).
2. **The idea.** An agent's Planner writes a list of the tools it plans to use before the Actor runs, and the Actor spends time in LLM calls between tool calls. That wait is time in which the right functions can be started. In the recorded traces the plan was a strong signal: 0.986 of executed tool calls were to a planned tool (coverage by set membership) (`reports/e0.md`).
3. **What was done.** Real agent runs (24 tasks in three apps, 168 traces) were recorded and replayed through a deterministic emulator of tool functions with a cold start, a keep-alive and per-use billing; policies were compared on the p95 latency of tool calls and on the share of calls that were cold, under three arrival patterns, with a pre-registered protocol (`PREREG.md` section 4, `PREREG.md` section 9). A second, fresh set of 24 tasks, used once, tested the main policy (`PREREG_v2.md` section 5).
4. **What was found.** Lead with the cold-call share and put the p95 verdict beside it. The main policy, `plan_width`, prewarms one instance per planned entry of a function so that parallel calls to one function do not each start cold. Compared with `plan_all` it lowers the share of cold calls in every workload (in the sparse workload from 24.4% to 8.3%); the pre-registered p95 test is supported in two of three workloads (steady and bursty) and not in the third (`reports/e1_v2.md`). The policy that adds history and a cost test to the plan, `plan_score`, gives no gain over using the plan alone (a negative result, `reports/e1.md`, `reports/e1_v2.md`).
5. **Honest framing.** The gain is concentrated in a few tasks, and the cause is not identified (POST-HOC, `reports/e1_v2_post_hoc.md`). All results come from an emulator whose constants are assumptions; the emulator is verified, not validated.

## 3. Tables and figures to include

None required. If the paper has a teaser, use diagram 1: `paper/generated/diagrams/system_overview.pdf` (preview `paper/generated/diagrams/system_overview.png`), caption: "System overview: the plan reaches a prewarm policy, which starts function instances while the Actor is in an LLM call." It is a rough draft that Nikhil restyles; it is double-column, so it is probably too costly for 0.9 pages (it is planned for the Approach section).

## 4. What not to claim

- Do not claim that this is the first or only work on prewarming for agents. No novelty claim over SpecBox (`paper/refs.bib`, key `zhang2026specbox`): it is the closest related work, and the paper's `history_only` baseline is close to its predictor without the probability gate (`docs/prior_work_notes.md` section 4).
- Do not say the system was measured on a real cloud, and do not say "validated".
- Do not state a latency gain without the workload and the cold-call share beside it.
- Do not say the SpecBox-style variants reproduce SpecBox.
- Do not name authors, mention the repo link, or write "our earlier work" (double-blind).
- Do not state cold-start or keep-alive values as facts about AWS; they are swept assumptions.
- Do not write more about the post-hoc finding than that a few tasks carry the gain and the cause is open.

## 5. Limitations to state (one sentence, near the end of the section)

Results are emulated with assumed constants and local tool timings; the corpus is small (24 tasks per set); the main policy's win holds in two of three workloads and its p95 effect sits near the 5% cold-share line in steady and bursty (`reports/e1_v2.md`).

## 6. Source file for every number

| Number or claim | Source |
| --- | --- |
| 0.986 plan coverage | `reports/e0.md` |
| 24 tasks, 3 apps, 168 traces | `PREREG.md` section 4 |
| Second set of 24 fresh tasks | `PREREG_v2.md` section 5 |
| 24.4% to 8.3% cold share in sparse; verdicts | `reports/e1_v2.md` |
| `plan_score` negative result | `reports/e1.md`, `reports/e1_v2.md` |
| Post-hoc concentration | `reports/e1_v2_post_hoc.md` |
| Cold start and keep-alive not published | `config/constants.yaml` |

## 7. Verify before writing

- Facts about FAME (one function per MCP server, the three roles) come from `PROJECT_BRIEF.md`, not from `docs/prior_work_notes.md` or `paper/refs.bib`: not verified here, Ishita to check against the FAME paper.
- Anything about SpecBox must come from `docs/prior_work_notes.md`; anything else: not verified, Ishita to check.
- Re-read the numbers against `reports/e1_v2.md` when the Results section is final; run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_introduction.md` on this brief.

## 8. Who to ask

Harsh for the results and what may be claimed; Ishita for citations and background facts; Nikhil for emulator questions.
