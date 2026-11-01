# PROJECT_BRIEF: Plan-Based Prewarming for MCP Tools on FaaS

Status: planning done, no experiments run yet. Last updated: 2026-11-01.
Companion files: `SPEC.md` (how to do the work, step by step), `SPRINT.md` (what to do now).

This file is for two readers: a human (an undergrad, a mentor) who wants to understand the project, and an LLM agent that needs context before touching the repo. Agents: read section 10 (rules) before anything else.

---

## 1. Summary

LLM agents call external tools, often through the Model Context Protocol (MCP). Hosting those tools on serverless platforms (FaaS, e.g. AWS Lambda) is cheap and elastic, but a tool call that finds no ready instance pays a cold start. IISc's FAME system runs each MCP tool server as its own Lambda function and compares only two layouts (each server separate, or all servers of an app merged).

Our idea: an agent's Planner writes the list of tools it plans to use before the Actor runs, and the Actor then spends time in LLM calls between tool calls. We use the plan to warm the right tool functions during that LLM wait, and we test how best to use the plan (plan only, plan plus history, with drift handling and a cost test). We compare against separate and merged layouts, a fusion rule, keep-warm pings, and history-only prediction, on one metric: p95 latency of tool calls.

All results will be emulated (a simulator driven by real agent traces), not measured on AWS. Everything here is a hypothesis until the experiments run.

## 2. People, constraints, goal

| Item | Value |
| --- | --- |
| Researcher | Harsh, B.E. CSE student (graduating 2028) |
| Mentor | Harsh's college proctor (name and expectations to be confirmed) |
| Goal | A reproducible student-level artifact: a GitHub repo plus a short paper (workshop, student symposium or poster, plus arXiv). Negative or mixed results are acceptable if reported honestly |
| Compute | Laptop only. No AWS account (probably none) |
| LLM budget | A few dollars of API calls for trace generation, hard-capped in code |
| Style | Honest pushback preferred over validation |

## 3. Glossary

| Term | Meaning here |
| --- | --- |
| FaaS / serverless | You upload a function; the cloud runs it on demand in short-lived instances and bills by memory and time |
| Cold start | The delay when a call finds no idle instance and one must be created first |
| Keep-alive | How long an idle instance is kept before removal. Not published exactly by providers, so we sweep it |
| MCP | A standard protocol for agents to discover and call tools. An "MCP server" wraps one or more tools |
| FAME | The IISc DREAM:Lab system that runs ReAct agents and MCP tools on AWS Lambda |
| Planner / Actor / Evaluator | FAME's three roles. The Planner writes a plan with the tools to use, the Actor executes it with tool calls, the Evaluator checks the result |
| Function fusion | Deploying several tools in one function to avoid remote-call overhead, double billing and cold-start cascades |
| Prewarming | Starting instances ahead of the call that will need them |
| p95 latency | The value 95% of calls are faster than; captures the slow tail where cold starts live |
| Drift | The Actor calls a tool that is not next in (or not in) the plan |

## 4. What FAME does (facts from the paper, arXiv 2601.14735)

- F1. Splits a ReAct agent into Planner, Actor and Evaluator functions on AWS Step Functions, with DynamoDB memory, S3 caching, and one Lambda per MCP server.
- F2. The Planner returns JSON with a `tools_to_use` list. The Actor's LLM calls tools in a loop (up to 25 supersteps); the Evaluator can send the workflow back to the Planner (3 iterations at most in the experiments).
- F3. Setup: 2 apps (paper summarization, log analytics), 5 MCP servers, 17 tools (10 used), GPT-4o-mini, 512 MB per agent function, region ap-south-1.
- F4. Only two layouts are compared: "singleton" (each server separate) and "consolidated" (all servers of an app in one function). The consolidation test replays a fixed 1 request per second for 120 seconds.
- F5. LLM tokens are about 61 to 94% of spend and MCP Lambda about 3%, so cost cannot move much; latency is the lever. Cost is a guardrail only.
- F6. The authors list adaptive fusion and placement as future work. The repo is said to be open source at github.com/dream-lab/FAME (license and traces not yet checked).

## 5. Prior work (short; the full positioning is done after the first draft)

Read levels: Full = full text; Excerpt = abstract or summary only; Not read. Anything below Full is unverified.

| Paper | What it does | Read |
| --- | --- | --- |
| FAME (arXiv 2601.14735) | See section 4 | Full (v2) |
| SpecBox (arXiv 2607.23933, Aug 2026) | Starts MCP tool sandboxes early, during token generation and across steps, using keyword and semantic routers over the text (the plan included as text) and a Markov model over past traces. Docker on one host, not FaaS; compares only on-demand and always-warm. **Closest related work** | Excerpt |
| PASTE (Sui et al., Microsoft, 2026) | Speculatively executes tools from recurring tool-call patterns | Excerpt |
| ORION (OSDI 2022), WiseFuse (SIGMETRICS 2022) | Sizing, bundling, fusion and prewarming for serverless DAGs with a known DAG | Excerpt |
| Xanadu (Middleware 2020) | Prewarming for cascading cold starts in function chains | Not read |
| Fusionize++ (arXiv 2311.04875), Konflux (arXiv 2601.11156), Provuse (arXiv 2603.06170), Costless, Czentye and Sonkoly (FGCS 2024), Lin et al. (TPDS 2021, 2023) | Function fusion and workflow cost or latency models | Mixed; see `docs/related_work.csv` once created |
| AgentCgroup (Feb 2026) | Agent tool calls and container init take 56 to 74% of task latency in multi-tenant containers | Excerpt |

Plan for novelty: we make no novelty claim yet. We cite SpecBox as the closest work. After the first results and first draft, we do a proper positioning pass (full reads, search log, what is and is not new). Background notes from an early abstract-level check are in `docs/novelty_check.md`.

## 6. The idea and the policies

Main idea: use the Planner's tool list to prewarm tool functions during the Actor's LLM wait. No change to the deployment layout.

What we test (details in `SPEC.md` section 2.4):

| Policy | Short description |
| --- | --- |
| `all_separate` | FAME default |
| `all_merged` | FAME consolidated |
| `fusion_rule` | Fuse tools used together in at least half of training tasks |
| `keep_warm` | Periodic pings |
| `history_only` | Predict the next tool from past traces only (stand-in for prediction-based prewarming) |
| `plan_all` | At plan time, warm every planned tool |
| `plan_score` | Combine plan and history: trust the plan more at the start, less after each drift; warm a function only if the expected saving beats a cost threshold |
| `oracle` | Upper bound: always warm |

## 7. Hypotheses and the one metric

Metric: p95 latency of an MCP tool call as the Actor sees it, from issue to response, including queueing and cold start. Cost per task is a guardrail (at most the all-separate cost times 1.10; the margin is provisional and frozen in `PREREG.md`), not a second objective.

- H1: plan-based prewarming (`plan_all`) lowers p95 against `all_separate`, within the cost guardrail.
- H2: `plan_score` matches or beats `all_merged` without paying for merged memory.
- H3: `plan_score` beats `plan_all` and `history_only`, mainly when agents drift from their plans.
- Exploratory: the advantage is largest with sparse traffic and long tool chains.

First check (E0, before anything else): do Actors follow their plans (coverage, recall), and is there enough time between steps to hide a cold start? If not, we still run the experiments and report honestly.

## 8. Scope

In scope: ReAct-style agents, real open-source MCP servers run locally, recorded traces, a deterministic emulator with swept cold-start and keep-alive constants, the eight policies above, seven ablations (`SPEC.md` section 3), a short paper.

Out of scope: real AWS runs (optional later), LLM training, caching and memory summarization, multi-cloud, write-heavy tools, security.

## 9. Timeline and venues

Plan:
- Week of Nov 2 to Nov 8: build, run E0, E1, E2 (the schedule is in `SPRINT.md`).
- Week of Nov 9 to 15: write the first version of the paper.
- After that: compare the draft with the standards of the target venues, list what is missing, changed or to be thought about (including positioning against prior work and new ideas), then several rounds of fixing.

Venues (dates as of 2026-10-26; check before relying on them):

| Venue | Status |
| --- | --- |
| HiPC 2026 | Closed |
| HiPC 2027 Student Research Symposium (Bengaluru, December) | 2 pages; needs one student author; 2027 dates inferred (around September 2027) |
| ICPE 2027 (Gothenburg, May 24 to 28, 2027) | Call issued 2026-09-04; poster and emerging-research tracks take early work; deadlines not retrieved |
| WoAIS at DEBS 2027 (June 29 to July 1, 2027) | AI and serverless workshop; dates TBA |
| CCGrid 2027 | Abstract 2026-11-24, paper 2026-12-01; probably too early |
| AGENT'27 at ICSE 2027 | 2026-11-27; weaker fit; probably too early |

## 10. Rules for agents

1. Never invent numbers, citations, results or file contents. If a value is not from a run or a cited source, write TODO and say so.
2. Make no novelty claim. Cite SpecBox as the closest work. Positioning comes after the first draft.
3. Label every emulated result as emulated. Never mix emulated and measured numbers in one table without a column saying which.
4. Do not change the metric, hypotheses, policies or margin after seeing E1 results. Write them in `PREREG.md` and tag the commit `prereg-v1` before E1. Later changes go in `docs/decisions.md` and are reported as post-hoc.
5. Stop and write a blocker in `SPRINT.md` if a check fails twice, the LLM budget cap would be exceeded, or a needed paper cannot be opened.
6. Keep secrets out of the repo. Keys come from environment variables.
7. Do not add features, policies or formulas that are not in `SPEC.md`. Ideas go in the `SPRINT.md` backlog.
8. At the end of every session, update `SPRINT.md` (status, log, handoff) before stopping.

## 11. Open questions

- U1. Does the Actor follow the Planner's tool list? Answered by E0.
- U2. Is the wait before a tool call usually longer than a cold start? Answered by E0 against swept constants.
- U3. Are cold-start and keep-alive constants plausible? They are swept, not assumed.
- U4. FAME repository license, tool set and traces. Checked in S0 and S1.
- U5. Venue deadlines (ICPE, WoAIS). Checked before submission.
- U6. Mentor's name, authorship expectations, and which venue counts. Harsh to ask.

## 12. Where to start

Read this file, then `SPEC.md`, then take the top unfinished card in `SPRINT.md`.
