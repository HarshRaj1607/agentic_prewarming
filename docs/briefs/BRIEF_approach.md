# Brief: IV. Approach and policies

**Owner:** Ma'am with Harsh (Methodology, shared with the Setup brief).
**Page budget:** 1.4 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); in the 6-page version (provisional, assumptions not confirmed) Approach and Setup share one section, "Methodology", of 1.6 pages, and the owners split it.
**Read time:** 7 minutes.
**Everything about results is EMULATED.** This section defines policies; it states no result.

---

## 1. What this section must achieve

It must let a reader rebuild every policy from the text: what the plan is, when each policy acts, what it prewarms, and which parameters it has. It must make `plan_width` (the main policy) the centre, give `plan_score` its formula in a few lines because the paper reports it as a negative result, and describe the SpecBox-style variants as descriptive stand-ins, not as reproductions. It must not claim novelty over SpecBox.

## 2. Key facts (five things to say)

1. **The plan and the three roles.** An agent has a Planner, an Actor and an Evaluator (the roles used by FAME). The Planner writes a list of the tools it plans to use before the Actor starts; the Actor then calls tools between its LLM calls; the Evaluator can ask for a new plan. The Actor treats the plan as guidance, not a rule (`PREREG.md` section 5). Why a plan helps: in the recorded traces 0.986 of executed calls were to a tool that was in the plan (coverage by set membership), 0.894 by multiset (`reports/e0.md`); and a prewarm has time to work: the share of calls whose lead time from the start of the Actor's LLM call exceeds 650 ms (the median of the cold-start grid) is 1.000, but only 0.014 exceed 3000 ms, so the longest cold starts of the grid cannot be fully hidden; the median lead from plan-ready to call is 2045.7 ms (`reports/e0.md`).
2. **Where the layouts stand.** The deployment is one function per MCP server (`all_separate`, the FAME default). `all_merged` puts one function per application; `fusion_rule` fuses tools that are called together in at least half of the training traces that call either of them (a Fusionize-inspired rule, a simplified stand-in, not a reproduction) (`PREREG.md` section 5).
3. **The policies that act at run time**, all on the all-separate layout (`SPEC.md` section 2.4, `PREREG.md` section 5, `PREREG_v2.md` sections 3 and 3b):
   - `keep_warm`: pings every function every 0.8 times the keep-alive (`PREREG.md` section 5).
   - `history_only`: a first-order Markov model of the next tool, fitted on training traces, add-one smoothing, top-1; acts at plan-ready and at every Actor LLM start. A simplified stand-in for history-based prediction (the paper's `history_only` is close to SpecBox's predictor without its probability gate; see related work and `docs/prior_work_notes.md` sections 1 and 4).
   - `plan_all`: at plan-ready, prewarm one instance of each planned function.
   - `plan_score`: plan plus history with a drift rule and a cost test (key fact 4).
   - `plan_width` (the main policy): at plan-ready, prewarm as many instances of a function as the plan has entries for that function (a tool planned twice counts twice). One entry per function makes it equal to `plan_all`. It exists because the emulator, like a real FaaS platform, starts a second instance when a call arrives while the only instance is busy, so parallel calls to one function are cold even under `plan_all` (`PREREG_v2.md` sections 2 and 3).
   - `oracle`: a warm instance is always available. A latency bound only; its cost is never reported.
4. **`plan_score`** (`SPEC.md` section 2.4): per task it keeps a trust `a` in the plan (start 0.8; each call to a tool not in the plan multiplies it by 0.5, floor 0.2) and the list of planned tools not yet called. At plan-ready and at every LLM start, for each function with no warm or starting instance: `p = a * plan(f) + (1 - a) * hist(f)`, where `plan(f)` is 1 if a tool of `f` is among the next 3 planned tools, and `hist(f)` is the highest Markov probability among its tools; prewarm if `p` times the cold start exceeds 100 ms. Parameters are fixed, not tuned (`config/policies.yaml`). At a cold start of 100 ms it never prewarms, because `p` is at most 1 (`PREREG.md` section 11).
5. **The SpecBox-style stand-ins** (`specbox_style_tool`, `specbox_style_server`; descriptive only, no hypothesis, no verdict): a first-order Markov model with add-one smoothing (alpha 1), fitted offline, acting only at a tool call to prefetch for the next step; it takes the most probable other state if its probability is at least 0.6 and prewarms at most one (B 1). The two variants differ in what a state is (a tool, or an MCP server). They are **not reproductions of SpecBox** and no result may be described as SpecBox's. Parameters were taken from the SpecBox paper and not tuned, and the paper's cold-start threshold is not used because its unit is not stated (`PREREG_v2.md` section 3b, `docs/prior_work_notes.md` section 1). Differences that remain are listed in `PREREG_v2.md` section 3b: offline fit instead of online update, a budget per tool call instead of per step, and no keyword router, semantic router or result cache.

## 3. Tables and figures to include

| Asset | File | One-line caption |
| --- | --- | --- |
| Diagram 1 (double column, rough draft) | `paper/generated/diagrams/system_overview.pdf` (preview `paper/generated/diagrams/system_overview.png`) | System overview: the Planner's plan reaches a prewarm policy, which starts function instances while the Actor is in an LLM call; tool calls then find warm or cold instances. |
| Diagram 2 (double column, rough draft) | `paper/generated/diagrams/timeline_policies.pdf` (preview `paper/generated/diagrams/timeline_policies.png`) | Two parallel calls to one function under `all_separate`, `plan_all` and `plan_width`: no prewarm (both cold), one prewarm (one warm, one cold), two prewarms (both warm). Durations are illustrative. |
| Table (write by hand, compact) | policies table, below | Policies: what each does, when it acts, parameters. |

Both diagrams are rough drafts: Nikhil restyles them if he responds; otherwise the drafts stay. Content was checked, not styling: every name drawn exists in `SPEC.md` or the code, and the diagrams carry no measured number (`tests/test_diagrams.py`). Diagram 2 uses illustrative durations and says so on the figure. Both are double-column and cost about 0.3 pages each; if the section runs over 1.4 pages, keep diagram 2 (it shows the `plan_width` idea) and cut diagram 1 or shrink it. In the 6-page version (provisional) keep diagram 2, and keep diagram 1 only if it fits at single-column size (`docs/briefs/README.md`).

**Policies table (write this).** Columns: policy, acts at, prewarms, parameters.

| Policy | Acts at | Prewarms | Parameters |
| --- | --- | --- | --- |
| `all_separate` | never | nothing | none |
| `all_merged` | never | nothing (merged layout) | merged multiplier 1.0 |
| `fusion_rule` | never | nothing (fused layout) | fuse at half of training chains |
| `keep_warm` | ticks | every function | ping every 0.8 times keep-alive |
| `history_only` | plan-ready, LLM start | most likely next tool | add-one smoothing, top-1 |
| `plan_all` | plan-ready | one instance per planned function | none |
| `plan_score` | plan-ready, LLM start | functions with high score | k 3, a0 0.8, drift decay 0.5, a_min 0.2, c_ms 100 |
| `plan_width` | plan-ready | one instance per planned entry | none |
| `specbox_style_*` | tool call | at most one predicted function | alpha 1, threshold 0.6, B 1 |

## 4. What not to claim

- Do not claim novelty over SpecBox. Say that SpecBox is the closest work, that its predictor is close to `history_only` before its probability gate, and that the contribution here is a plan-based family evaluated under a pre-registered protocol (`PREREG.md`, `PREREG_v2.md`).
- Do not call `specbox_style_tool` or `specbox_style_server` SpecBox, a reproduction, or a SpecBox result. Do not call one of them better than the other (the choice between them was not made from results, `PREREG_v2.md` section 3b).
- Do not call `plan_score` a success. It is a negative result (see the Results brief).
- Do not say the plan holds timing or turn structure. It does not: calls that run one after another look the same as calls that run together, so `plan_width` also prewarms some instances that are never needed (`PREREG_v2.md` section 3, limit 2).
- Do not describe `fusion_rule` or `history_only` as reproductions of published systems. They are simplified stand-ins (`SPEC.md` section 2.4).
- Do not mention the repo link, author names or "our earlier work".

## 5. Limitations to state (one sentence each)

- `plan_width` has no top-up: a function that already has one idle instance is skipped even if two are needed, because a prewarm of a function with an idle instance is only a ping (`PREREG_v2.md` section 3, limit 1).
- `plan_width`'s premise, that one instance serves one call at a time, is an emulator assumption, not a measurement (`PREREG.md` section 11).
- The plan is guidance: the Actor may repeat or skip planned tools (`reports/e0.md`).
- `fusion_rule` rests on one training task for the chart group (`PREREG.md` section 11).
- `history_only` uses one table over all three apps, so its first guess is close to a coin flip (`PREREG.md` section 11).
- The SpecBox-style variants are fitted offline on the v1 traces and, on those fit sets, the tool variant is expected to prewarm nothing at the 0.6 threshold (`PREREG_v2.md` section 3b).

## 6. Source file for every number

| Number | Where |
| --- | --- |
| Coverage 0.986 and 0.894, lead-time shares, median lead from plan | `reports/e0.md` |
| `plan_score` parameters and formula | `SPEC.md` section 2.4, `config/policies.yaml`, `PREREG.md` section 5 |
| `keep_warm` ping interval, fusion rule, Markov smoothing | `PREREG.md` section 5 |
| SpecBox-style parameters and differences | `PREREG_v2.md` section 3b, `docs/prior_work_notes.md` section 1 |
| `plan_width` definition and limits | `PREREG_v2.md` section 3 |

## 7. Verify before writing

- Check the policy table against `src/pwarm/policies/` and `config/policies.yaml` (the agent did not re-read every policy file for this brief; the definitions are taken from `SPEC.md` and the two preregistrations).
- Check each statement about SpecBox against `docs/prior_work_notes.md` (page numbers there). Anything else about SpecBox: not verified, Ishita to check.
- The FAME roles (Planner, Actor, Evaluator) are taken from `PROJECT_BRIEF.md` section 4, not from `docs/prior_work_notes.md` or `paper/refs.bib`: not verified here, Ishita to check against the FAME paper.
- The LaTeX assets for the Results section were not compiled; diagrams here are PDF and PNG, which do not need LaTeX.

## 8. Who to ask

Policy definitions: Harsh (owner), Nikhil for the baselines and the emulator. SpecBox details and citations: Ishita.
