# Novelty check (background notes, abstract level)

Date: 2026-10-26. Project: plan-based prewarming for MCP tools on FaaS.

Status: background only. This is not a gate. The full positioning pass (full reads, claims) happens after the first draft; see `SPRINT.md` backlog.

**Early reading: do not claim a new prewarming mechanism. Cite SpecBox as the closest prior work, and claim only what the results support.**

## Read levels (honest)

Every source below was read at abstract or summary level only (publisher page or arXiv abstract, via a summarising fetch). None was read in full. Before any novelty claim goes in a paper, SpecBox and PASTE need a full read.

## Closest prior work

| Paper | What it does | Overlap with our idea | What it does NOT do |
| --- | --- | --- | --- |
| SpecBox (Zhang et al., arXiv 2607.23933, Aug 2026) | Starts MCP tool sandboxes early, during token generation and across steps. Predicts with keyword and semantic routers over the streamed text (which includes the plan) and a Markov model over past traces. Reports up to 2.9x lower P99 vs on-demand. | **High.** Same target (MCP tool cold starts), same trick (hide startup inside LLM generation time), same kind of metric (tail latency). | Runs Docker sandboxes on one host, not FaaS. Treats the plan as text, not as a structured schedule. Baselines are only on-demand and always-warm. No fusion comparison, no Lambda billing or keep-alive model, no plan-adherence study. |
| PASTE (Sui et al., Microsoft, Mar 2026) | Speculatively executes tools using recurring tool-call patterns. Reports 48.5% lower task time. | Medium. Same idea of using the agent's predictable tool sequence to hide tool latency. | Speculates execution, not environment warmth. No serverless or cold-start angle on the page. |
| ORION (Mahgoub et al., OSDI 2022) | Sizing, bundling and prewarming for serverless DAGs, with a tuned look-ahead time. Reports up to 90% lower P95. | Medium. Prewarming the next functions on Lambda to cut P95. | Assumes a DAG, not an LLM agent with a plan that can drift. No agents or MCP. |
| Speculative Tool Calls (Nichols et al., arXiv 2512.15834) | Speculates tool calls to cut inference-engine overhead. | Low. | About inference throughput, not cold starts. |
| Provuse (Kowallik et al., arXiv 2603.06170), WiseFuse (Mahgoub et al., SIGMETRICS 2022), Czentye and Sonkoly (FGCS 2024) | Function fusion for FaaS. | Low for prewarming; they are our fusion baselines. | No prewarming (WiseFuse and Provuse pages do not mention it), no agent angle. |
| Pool-based cold start mitigation (Lin and Glikson, arXiv 1903.12221, 2019) | Shared warm pod pool on Knative. | Low. | Independent services, no workflows or agents. |

Not retrieved: Xanadu (Middleware 2020, cascade cold-start mitigation for function chains) and Lin, Mahmoudi, Fan, Khazaei (TPDS 2023, as listed in the brief). The brief's labels are right; I simply could not open these two. The Lin paper I did open (Lin and Glikson, 2019, pool-based) is a different paper. "From Plan to Action: How Well Do Agents Follow the Plan?" (arXiv 2604.12147) also failed to load; it may bear on the E0 test.

## Update after discussion (2026-10-26)

Candidate mechanism B+ (plan as a long-horizon prior, drift recovery, cost-aware just-in-time warm-ups) targets SpecBox's stated weak spots. Each part has precedent (ORION look-ahead, SPES and MPC cost trade-offs, replanning in agents); only the combination for MCP tools on FaaS looked open in a quick search. It is built only if E0 shows moderate plan adherence. Novelty to be rechecked after E0 and the full reads.

## What is still open (our possible delta)

1. **Fusion vs prewarming on FaaS for agent tools.** SpecBox compares against on-demand and always-warm only. Nobody I found compares fusing MCP tool functions against prewarming them, with a cost view (double billing, keep-alive).
2. **Structured plan as the schedule.** In FAME-style systems the Planner emits an explicit tool list. SpecBox infers from text. Using the plan directly, and measuring how often the Actor follows it (plan adherence), is a clean empirical question.
3. **When does hiding work?** A sweep of cold-start length against LLM wait time gives a map of where prewarming alone is enough and where fusion is still needed.

## What we cannot claim

- That warming MCP tools during LLM wait is new. SpecBox does it.
- That we beat SpecBox. We would not run it; its code was not mentioned anywhere I looked.
- Any result on real Lambda. Everything planned is emulated.

## Suggested framing

"We ask whether an agent's own plan is enough to hide MCP cold starts on FaaS, and how that compares with function fusion and keep-warm, across a range of cold-start and LLM-latency settings." Contribution is a measurement study plus a policy comparison, with SpecBox cited as the closest related system. That is modest, but honest, and fits a student symposium or workshop.

## Before G1 is signed

- Read SpecBox and PASTE in full; check whether SpecBox reports anything on Lambda or fusion.
- Retrieve Xanadu and the 2023 paper the brief meant.
- Rename policy `plan_prewarm` in the spec to make clear it is a plan-driven variant, and add a SpecBox-style text-trigger baseline if feasible.
