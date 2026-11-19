# Prior work notes: SpecBox and PASTE (read in full)

Written 2026-11-18 by the agent from the two PDFs Harsh put in his Downloads folder:

- **SpecBox**: Zhang et al., "SpecBox: Speculative Sandbox Scheduling for Efficient LLM Agent Serving", arXiv 2607.23933v2 (5 Aug 2026), 13 pages. File `2607.23933v2.pdf`.
- **PASTE**: Sui et al., "Parallelizing Tool Execution and LLM Generation for Low-Latency Agent Serving", arXiv 2603.18897v3 (16 Jun 2026), 16 pages. File `2603.18897v3.pdf`.

**Method.** Each PDF was copied to its own folder and converted with `pdftotext -layout`, then read page by page. The equations and symbols of SpecBox pages 6 and 7 were checked against page images, because the text layer drops Greek letters. Page numbers below are the PDF page, which is also the printed page number. This replaces the abstract-level reading recorded in `docs/novelty_check.md`. Anything the papers do not say is marked **not found**. Nothing here is taken from memory.

A naming oddity in SpecBox: the text and figures call the system "Laplace" in places (pp. 8 to 10) and "PredBox" in the Figure 9 legend (p. 8). They are read here as SpecBox.

## 1. SpecBox against the parameters used in `specbox_style`

| Item | What the paper says | Where |
| --- | --- | --- |
| Laplace smoothing alpha | First-order Markov model with Laplace smoothing, `P_ij = (C_ij + alpha) / sum_k (C_ik + alpha)`, "where alpha = 1 avoids zero-probability collapse for sparsely observed transitions". The sum runs over all states in V. | p. 6, section 3.2, Eqs. 3 and 4 |
| Probability threshold | "prefetch probability threshold as tau = 0.6". The filter is `P_ij >= tau` (at least, not more than). | p. 7, section 4 "Control Plane"; Eq. 6 on p. 6 |
| Top-B | `A_i = top-B(C_i, P_ij)`; "B bounds the number of sandboxes prewarmed per step"; "the per-step prefetch budget as B = 1". | Eq. 7 on p. 6; p. 7, section 4 |
| Cold-start threshold lambda | Candidates are `K_i = { v_j in V \ {v_i} | L_j >= lambda }`, "L_j denotes the estimated cold-start penalty of sandbox v_j and lambda is a lightweight cost threshold". Value: "lambda = 5". | Eq. 5 on p. 6; p. 7, section 4 |
| Units of lambda (and of L_j) | **Not found.** No unit is stated for lambda or L_j. Circumstantial only: Figure 2b (p. 3) plots sandbox cold-start latency in seconds (most 2 to 4 s, up to about 20 s); the paper does not say lambda is in seconds. | pp. 3, 6, 7 |
| Order of the filters | First drop the current state and states with `L_j < lambda` (Eq. 5), then keep `P_ij >= tau` (Eq. 6), then take the top B (Eq. 7). Probabilities are not renormalised after the first filter. | p. 6 |
| Model order | First order ("assumes first-order history dependence via a Markov Chain model"). | p. 6; p. 12, section 6 Limitations |
| Model state | "each state is a sandbox type or a typed tool-state tuple in the state-level SDG" (SDG = sandbox dependency graph). Which of the two is used in the experiments: **not found**. | p. 6 |
| Model update | Online: "After each completed sandbox invocation, SpecBox appends one transition edge to SDG and updates C_ij and P_ij asynchronously in the background prefetch worker." | p. 6, "Online Update" |

### When the prefetcher acts

The paper has two statements about timing and they are worded differently:

1. "After step N finishes in sandbox v_i, SpecBox queries the SDG for likely successor sandboxes, filters ... and then selects a budgeted prefetch set A_i **before step N+1 is fully committed**." (p. 6, "Online Update")
2. A background worker "applies the transition probabilities ... and submits budgeted next-step warmups **while the current tool is executing**." (p. 7, section 4). Section 3.2 (p. 6) says the same: the preparation happens "during T_sandbox_exec^(N), before the next step commits to a specific invocation".

Reading both together: the cross-step prefetch decision is keyed on the state of the step that has just been invoked, made while that step's tool is executing, for the next step. It is **not** made at the start of a step. The model update happens after a tool completes.

A separate mechanism acts **within a step**: the keyword router and semantic router read the streamed LLM tokens and start sandboxes mid-generation (section 3.1, pp. 4 and 5; keyword threshold gamma = 2 on p. 7, Table 1 on p. 9). That is the part `specbox_style` does not have.

The first step of a session has no Markov prediction: at turn 1 "no historical transition signal is available to initialize the Markov predictor" (p. 10, section 5.3.2). The first step is covered by the intent-aware prewarmer only.

## 2. Answers asked for

**Is "2.96 tools per step" parallel or sequential?** The paper says it only once: "averaging 6.4 steps per session and 2.96 tools per step" (p. 8, section 5.1 "Workloads"). Whether the tools of one step run in parallel or one after the other: **not found**. What the paper does say: a step is an agent iteration (p. 2, section 1: "within a single step (agent iteration)"); a step "involves reasoning, planning, or invoking local and remote sandboxes" (p. 2, section 2.1); traces are replayed "in a step-wise manner, preserving dependencies across reasoning, tool invocation, and sandbox execution" (p. 8). Equation 1 (p. 3) gives one `T_sandbox_exec` per step. The per-step prefetch budget is B = 1 (p. 7) while a step averages 2.96 tools; the paper does not reconcile the two.

**Does SpecBox warm more than one instance of a tool?** **Not found.** Evidence that points to one: prewarm decisions are sets of sandboxes (Eqs. 2, 5 to 7), B bounds "the number of sandboxes prewarmed per step" (p. 6), and the sandbox manager "deduplicates requests and starts the corresponding containers" (p. 7, section 4). Figure 8 (p. 7) shows a "Sandbox Pool". The text never says how many instances of one tool can exist, and never discusses two simultaneous calls to the same tool.

**Is there a keep-alive or TTL policy?** **Not found.** No idle timeout, keep-alive or time-to-live is given. The only lifecycle statement is that "unused warmups are discarded" (p. 7, "Execution boundary and correctness"). The Reserved baseline keeps sandboxes "permanently warm" and the On-demand baseline starts them "upon tool calls" (p. 8, section 5.2); no lifetime is stated for the latter.

**Baselines.** End-to-end (section 5.2, p. 8): **Reserved** (permanently warm sandboxes for all candidate tools, the latency lower bound) and **On-demand** (sandboxes instantiated on tool calls, "the standard practical baseline"). Within the micro-benchmarks (section 5.3): SpecBox-Reactive (intent routing only, no cross-step prediction) against SpecBox-Proactive (the full design) (p. 10); keyword threshold gamma in {1, 2, 3} (Table 1, p. 9); three semantic router models (Table 2, p. 10); Union, Intersection and Weighted assembly (Table 3, p. 10); no cache, exact-match cache and semantic cache (Table 4, p. 11); JSON-RPC against out-of-band transport (p. 11). No other predictive prewarming system is run as a baseline; Mitosis and IceBreaker are only discussed in related work (p. 12).

Other numbers worth having: 200 traces, 32 MCP tool servers, 6.4 steps and 2.96 tools per step (p. 8); P99 latency up to 2.9x lower than On-demand and peak memory 45.9% lower than Reserved (abstract, p. 1; section 5.2); prefetch parameters lambda = 5, tau = 0.6, B = 1 and cache threshold tau_c = 0.8 (p. 7).

## 3. PASTE

PASTE does **speculative tool execution**, not container prewarming: it predicts concrete future tool calls and runs them while the LLM is still generating.

**How it predicts** (section 4.1, pp. 6 and 7):
- It mines recurring short contexts over **event signatures** (tool type and success or failure status, excluding natural-language content) from prior traces, then infers simple **argument mappers** (field lookup in tool output, indexed result with fallback, light string normalisation).
- A stored **pattern record** holds a recent event context, a future tool target, an argument mapper and an empirical confidence. Each candidate is validated against historical traces, and "PASTE keeps only patterns whose empirical probability is high enough for speculation". The threshold value: **not found**.
- Online, it keeps a bounded recent event window, matches the suffix of the signature stream against the validated pattern pool and binds arguments from the live session ("late binding").
- If the needed inputs are present it emits a concrete invocation with tool name, arguments, confidence and expected latency benefit. If only the tool identity or coarse parameters are known, it emits "at most a preparation hint", and partial predictions are "limited to preparation work such as warm-up or dependency loading" (p. 7, section 4.2).
- It is not a first-order Markov chain over tool names, and it does not use a Planner's plan.
- Reported prediction quality (section 6.7, p. 12): top-1 accuracy up to 27.8%, top-3 recall up to 43.9%, overall hit rate up to 93.8% (any speculatively executed prediction matches the next call).

**Baselines** (section 6.1, p. 9): vLLM (agent-unaware serving), Agentix (session-aware serving), ORION (serverless tool startup by "sizing, bundling, and prewarming") and SpecFaaS (speculative execution of serverless functions). Ablations (section 6.6, p. 11): PASTE-Tool-Only and PASTE-LLM-Only. Workloads: Gemini-CLI, Qwen Deep Research and Virtual-Lab agents on DeepResearchBench, SWE-bench and ScholarQA; arrivals replay an Azure Functions invocation trace (p. 9).

**Parallel calls: not handled as such; not found as a topic.** The model is sequential: "Agent execution is semantically sequential: each step depends on the output of the previous step" (p. 1, repeated p. 3), and an iteration "either emits the final answer or invokes a tool" (p. 2, section 2.1). The scheduler "may start one or more predicted tool calls in the speculative path" while the LLM generates (p. 7, section 4.2), may issue several candidates under a bounded budget (p. 12, section 6.7), and "deduplicates predictions at the invocation level, so multiple matching patterns do not launch redundant work" (p. 7). Several LLM-issued tool calls in one turn, or several instances of one tool for simultaneous calls: **not found**.

**TTL or expiry:** speculative jobs are "discarded if no match arrives before expiry" (p. 7, section 4.2); the expiry value: **not found**.

## 4. Check of `PREREG_v2.md` section 3b and `src/pwarm/policies/specbox_style.py` against SpecBox

Nothing was changed. These are the points where the prereg or the code **agree** and **disagree** with the paper.

**Agree (verified in the paper):**
1. alpha = 1 add-one smoothing over all states (p. 6, Eq. 4).
2. Threshold 0.6, applied as "at least" (p. 7; Eq. 6). The code uses `<` to reject, so exactly 0.6 prewarms, as in Eq. 6.
3. Top-1 / B = 1 (p. 7).
4. First-order Markov model (p. 6).
5. The prereg's statement that lambda is skipped because no unit is given is correct: the unit is **not found** (section 1 above).
6. The prereg's statement that the keyword and streaming component cannot be emulated from traces is correct: it reads streamed tokens (pp. 4 and 5).

**Disagree, or not in the paper:**
1. **When it acts.** The paper's prefetch is made during the current tool's execution for the next step (pp. 6 and 7). `specbox_style` acts at `PLAN_READY` and at every Actor `LLM_START`, the same moments as `history_only` (Harsh's instruction), which is after the previous tool has returned. The nearest emulated analogue of the paper's moment is the `TOOL_CALL` event.
2. **First step.** The paper has no Markov prediction for the first step (p. 10); the first step is covered by the keyword and semantic routers. `specbox_style` predicts the first tool from a start token at `PLAN_READY` (an addition).
3. **Candidates exclude the current state** (`V \ {v_i}`, Eq. 5, p. 6). `specbox_style` takes the top-1 over all tools including the tool just called. When that top-1 is the same function, it is already warm and skipped, so the outcome is mostly the same, but the rule differs.
4. **State granularity.** The paper's states are "a sandbox type or a typed tool-state tuple" (p. 6). `specbox_style` uses 12 tool states and prewarms the function (server) of the predicted tool. If the states were servers (5 states, our all-separate functions), the threshold would be reached more often. This is the agent's own check on the v1 fit traces, not from the paper: with server states and add-one smoothing, the non-self top-1 reaches 0.6 for `chart` to `calc` (0.800) and `rag` to `papers` (0.680) on the Haiku traces, and nowhere on the Sonnet traces. With tool states (as coded) no state reaches 0.6 on either fit set (`PREREG_v2.md` section 3b).
5. **Online update.** The paper updates the transition counts after every completed invocation (p. 6). `specbox_style` is fitted offline on the fit traces and never updated during a replay.
6. **Unmentioned omissions.** `PREREG_v2.md` section 3b names lambda and the keyword and streaming component. The paper's design also has a semantic router and union assembly (pp. 4 and 5), a semantic result cache that skips repeated invocations (pp. 6 and 7) and an out-of-band data path (p. 7); none is emulated. The prereg already says the policy is a stand-in and not a reproduction.
7. **Outdated sentence.** Section 3b and `docs/decisions.md` (2026-11-18) say alpha = 1 and 0.6 were taken as stated by Harsh and not verified by the agent. They are now verified (section 1 above); lambda's value is 5 in the paper (unit not found), B = 1.

Open questions for Harsh are not decided here.

## 5. Status after Harsh's decision (2026-11-18)

The first `specbox_style` was replaced by `specbox_style_tool` and `specbox_style_server`. Points 1 (timing), 2 (first step) and 3 (current-state exclusion) of section 4 are now matched in the code; point 4 (state granularity) is covered by running both variants and not choosing between them; point 5 (online update) stays different (offline fit); point 6 (unmodelled components) stays and is listed in `PREREG_v2.md` section 3b; point 7 (outdated wording) is fixed there. A new difference is listed: the budget B = 1 is per tool call, not per step.
