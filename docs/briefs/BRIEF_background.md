# Brief: II. Background

**Owner:** Ma'am (her survey draft exists, see the note below); Ishita checks the citations and adds missing references to `paper/refs.bib`.
**Page budget:** 0.5 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); in the 6-page version (provisional, assumptions not confirmed) Background and Related Work share one section, "Literature Survey", of 1.0 pages, and the owners split it.
**Read time:** 4 minutes. Plain words.
**No result is stated in this section.**

---

## State of Ma'am's draft (reviewed 2026-11-19)

Ma'am's literature-survey draft exists (a Google Doc; reviewed here as a four-page PDF export; nothing from it was copied into the repo). Her first two paragraphs (serverless and cold-start latency; prewarming) are the Background material; the rest is Related Work. The full list of fixes is in `docs/briefs/BRIEF_related_work.md`. Those that touch Background:

- **Voice.** She writes "the proposed research"; write "we" or "this paper".
- **Our method.** Do not describe `plan_score` as our main method: `plan_width` is the main policy and `plan_score` is a negative result.
- **References for Background.** Verma et al., Li et al. (the serverless survey) and Htet et al. are not in `paper/refs.bib`; Ishita adds them. Her claims about Verma and Htet were not checked against the papers. In all, nine of her references are missing from `paper/refs.bib`, including the original Fusionize paper (Schirmer et al., IC2E 2022), because `paper/refs.bib` has only Fusionize++; the full list is in `docs/briefs/BRIEF_related_work.md`, and the README index says Ishita adds them. <!--n: year of a reference in her draft, not repo data-->
- **Dates.** Papers from 2020 to 2026 are preferred <!--n: venue guidance from Harsh, not data-->; her list is inside that range.

---

## 1. What this section must achieve

It must give a reader the few ideas they need for the rest of the paper, and no more: what a serverless function, a cold start and a keep-alive are; how billing works; what an MCP tool server is; what a Planner, an Actor and an Evaluator are; and what p95 latency and cold-call share measure. Half a page is tight, so each idea gets one or two sentences.

## 2. Key facts (what to say)

1. **Serverless (FaaS) and cold starts.** A function runs in short-lived instances that the platform starts on demand. A call that finds no idle instance waits while one is created: a cold start. An idle instance is removed after a keep-alive time. Providers do not publish a single cold-start number or an idle lifetime, so the paper treats both as swept ranges (`config/constants.yaml`).
2. **Billing.** A function is billed per request and per memory-time (GB-seconds); the initialisation time of a cold start is billed too (vendor documentation: `config/constants.yaml`, price rows and `lambda_init_billing`). Say "vendor documentation" and give the access date in the table of the Setup section, not here.
3. **MCP.** The Model Context Protocol is a standard way for an agent to discover and call tools; an MCP server wraps one or more tools (`PROJECT_BRIEF.md` section 3). Here each tool server is deployed as its own function by default.
4. **Planner, Actor, Evaluator.** The Planner writes a plan with the tools to use, the Actor carries it out with LLM calls and tool calls, and the Evaluator checks the result and may ask for a new plan. These are the roles used by FAME (`paper/refs.bib`, key `kollorath2026fame`). The Actor treats the plan as guidance, not a rule (`PREREG.md` section 5). Tool calls the Actor issues together can run in parallel.
5. **Metrics.** The main metric is p95 of tool-call latency as the Actor sees it (cold start, waiting for a starting instance and warm overhead included). The cold-call share, the fraction of calls that are cold, is reported beside it, because p95 can only move while more than 5% of the calls are cold (`PREREG.md` section 3, `PREREG_v2.md` section 8).

## 3. Tables and figures to include

None.

## 4. What not to claim

- Do not give a number for AWS cold starts or idle lifetimes as a fact; none is published.
- Do not describe FAME beyond what the FAME paper says. The statements above about the roles are from `PROJECT_BRIEF.md`; do not add more from memory.
- Do not state any result here.
- Do not name authors or mention the repo link.

## 5. Limitations to state

None needed in this section beyond "constants are assumptions", which belongs to Setup. One clause is enough: "cold start and keep-alive values are not published and are swept here".

## 6. Source file for every number

| Number or claim | Source |
| --- | --- |
| Billing rule (request fee, GB-seconds, init billed) | `config/constants.yaml` |
| p95 definition and the 5% line | `PREREG.md` section 3, `PREREG_v2.md` section 8 |
| Roles Planner, Actor, Evaluator | `PROJECT_BRIEF.md` section 4 (not verified against the FAME paper) |

## 7. Verify before writing

- Ishita: check the FAME roles and the "one function per MCP server" statement against the FAME paper; neither is in `docs/prior_work_notes.md` or `paper/refs.bib`. Until checked: not verified.
- Ishita: check each definition against a source you will cite; no source for the generic serverless definitions is in `paper/refs.bib` except FAME (key `kollorath2026fame`) and a pool-based cold-start paper (key `lin2019pool`, title only: not verified what it says).
- Run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_background.md`.

## 8. Who to ask

Ishita for facts and citations; Harsh for what the paper needs from this section; Nikhil for the emulator's billing rule.
