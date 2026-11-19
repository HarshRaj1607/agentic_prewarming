# Brief: III. Related Work

**Owner:** Ma'am. **Citation check:** Ishita (against `paper/refs.bib`).
**Page budget:** 1.0 page (of the 10-page limit, see `docs/briefs/README.md`).
**Read time:** 8 minutes. Plain words.
**Rule for this section:** facts about SpecBox, PASTE, FAME, ORION, Xanadu and function fusion come only from `docs/prior_work_notes.md` and `paper/refs.bib`. Anything else is marked below as "not verified, Ishita to check".

---

## 1. What this section must achieve

It must place the work among three groups of earlier work, honestly: systems that start tool sandboxes or run tools early for LLM agents (SpecBox, PASTE), serverless work on cold starts and function chains (ORION, Xanadu, pool-based prewarming), and function fusion (Fusionize++ and others), and say what is different. It must call SpecBox the closest work, make no novelty claim over it, and describe the SpecBox-style policies as stand-ins.

## 2. Key facts (what may be said, each with its source)

1. **SpecBox** (`paper/refs.bib`, key `zhang2026specbox`; `docs/prior_work_notes.md` sections 1 and 2). A first-order Markov model with add-one smoothing predicts the next sandbox; a prefetch is made while the current tool is executing, for the next step, when the probability is at least 0.6, with a budget of one per step. Its keyword and semantic routers read streamed LLM tokens to start sandboxes during generation. Baselines in its evaluation: On-demand and Reserved. It reports 200 traces, 32 MCP tool servers, P99 latency up to 2.9 times lower than On-demand and peak memory 45.9% lower than Reserved. No keep-alive or time-to-live is stated in the paper, and no discussion of two simultaneous calls to one tool (`docs/prior_work_notes.md` section 2: not found).
2. **How this work relates to SpecBox.** The paper's `history_only` baseline is close to SpecBox's predictor without its probability gate; `specbox_style_tool` and `specbox_style_server` are descriptive stand-ins for the cross-step part with the parameters from the paper, not reproductions, and they omit the routers, the result cache and the online update (`PREREG_v2.md` section 3b, `docs/prior_work_notes.md` section 4). No novelty claim over SpecBox.
3. **PASTE** (key `sui2026paste`; `docs/prior_work_notes.md` section 3). It does speculative tool execution, not container prewarming: it predicts concrete future tool calls from recurring patterns over event signatures and runs them while the LLM is still generating. It does not use a Planner's plan. Its model is sequential; handling of several tool calls in one turn is not found. Baselines include ORION and SpecFaaS. Reported: top-1 accuracy up to 27.8%, hit rate up to 93.8%.
4. **ORION and Xanadu** (keys `mahgoub2022orion`, `daw2020xanadu`). `paper/refs.bib` gives titles: "ORION and the Three Rights: Sizing, Bundling, and Prewarming for Serverless DAGs" (OSDI 2022) and "Xanadu: Mitigating Cascading Cold Starts in Serverless Function Chain Deployments" (Middleware 2020). `docs/prior_work_notes.md` section 3 only says PASTE compares against ORION, described there as serverless tool startup by sizing, bundling and prewarming. Anything further about how they work (for example that they need a known DAG): **not verified, Ishita to check.**
5. **Function fusion** (keys `schirmer2023fusionizepp`, `kowallik2026konflux`, `kowallik2026provuse`, `elgamal2018costless`, `czentye2024composition`, `mahgoub2022wisefuse`, `lin2021modeling`, `lin2023finegrained`). `paper/refs.bib` gives titles and venues only. The paper's `fusion_rule` is a simplified, Fusionize-inspired stand-in, not a reproduction (`SPEC.md` section 2.4). Anything about what these papers do or find: **not verified, Ishita to check.**
6. **Other entries in `paper/refs.bib`** (titles only, contents not verified): `zheng2026agentcgroup` (AgentCgroup: Understanding and Controlling OS Resources of AI Agents), `nichols2025speculative` (Optimizing Agentic Language Model Inference via Speculative Tool Calls), `lin2019pool` (Mitigating Cold Starts in Serverless Platforms: A Pool-Based Approach), `kollorath2026fame` (FAME).
7. **What differs (say only these, they follow from this work's design):** the policies here use the plan the Planner writes before the Actor runs; the evaluation emulates a serverless platform with an explicit cold start, keep-alive and billing; the protocol is pre-registered. Whether SpecBox or others use a planner's plan: **not verified, Ishita to check** (the notes say PASTE does not).

## 3. Tables and figures to include

A compact comparison table is optional if space allows (rows: SpecBox, PASTE, ORION, Xanadu, fusion papers; columns: what is predicted, when it acts, what it starts). Fill a cell only from `docs/prior_work_notes.md` or `paper/refs.bib`; leave "not verified" cells out of the paper.

## 4. What not to claim

- No novelty claim over SpecBox, and no "first". SpecBox is the closest work.
- Do not call the SpecBox-style policies SpecBox or its results.
- Do not describe ORION, Xanadu, the fusion papers, AgentCgroup, or the speculative-tool-calls paper beyond their titles until Ishita has checked them.
- Do not repeat early abstract-level notes from `docs/novelty_check.md` or `PROJECT_BRIEF.md` section 5 as facts; the full reads are in `docs/prior_work_notes.md` for SpecBox and PASTE only.
- Do not write "Docker on one host, not FaaS" for SpecBox: that comes from an abstract-level reading in `PROJECT_BRIEF.md`, not from `docs/prior_work_notes.md`. Not verified, Ishita to check.
- Do not name authors, link the repo, or write "our earlier work" (double-blind).

## 5. Limitations to state

The positioning rests on a full reading of two papers (SpecBox, PASTE) and on titles for the rest; say that the comparison to other work is by design, not by experiment: no other system was run, and the stand-ins are not reproductions.

## 6. Source file for every number

| Number or claim | Source |
| --- | --- |
| SpecBox: 0.6, B of 1, 200 traces, 32 servers, 2.9 times, 45.9% | `docs/prior_work_notes.md` |
| PASTE: 27.8%, 93.8% | `docs/prior_work_notes.md` |
| Titles, venues, years, arXiv ids | `paper/refs.bib` |
| `fusion_rule` and `history_only` are stand-ins | `SPEC.md` section 2.4, `PREREG.md` section 5 |

## 7. Verify before writing (Ishita's checklist)

- For each of the 16 entries in `paper/refs.bib`: author list, year, venue and arXiv id or DOI correct; the entry is cited in the text; nothing is cited that is not in the file. Keys in the file: `kollorath2026fame`, `zhang2026specbox`, `sui2026paste`, `mahgoub2022orion`, `daw2020xanadu`, `schirmer2023fusionizepp`, `kowallik2026konflux`, `kowallik2026provuse`, `elgamal2018costless`, `czentye2024composition`, `mahgoub2022wisefuse`, `lin2021modeling`, `lin2023finegrained`, `zheng2026agentcgroup`, `nichols2025speculative`, `lin2019pool`.
- `paper/main.tex` uses `\nocite{*}`, which prints every entry in the bibliography whether cited or not; remove it before submission and cite only what is used (the reference list has about 1 page of the 10).
- Read the full text of every paper before writing a sentence about it that is not in `docs/prior_work_notes.md`; the open item "positioning against prior work" is in the `SPRINT.md` backlog.
- The LaTeX was not compiled by the agent.
- Run `python scripts/check_brief_numbers.py docs/briefs/BRIEF_related_work.md`.

## 8. Who to ask

Ishita for every citation and any claim about a paper; Harsh for how the paper is positioned; for SpecBox and PASTE, `docs/prior_work_notes.md` is the record of the full reading.
