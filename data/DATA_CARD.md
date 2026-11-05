# Data card: Pilot (not for results)

Folder: `data/traces/pilot`. Generated 2026-11-05 by `python -m pwarm.agent.data_card`; every number below is computed from the trace files.

**PILOT: 15 tasks x 3 repetitions on Haiku, to check the pipeline and prompts. Not for results.**

## What this is

Agent traces from a Planner, Actor, Evaluator loop with real LLM calls and real calls to five local MCP servers. Tool timings are local runs, not Lambda. The papers and the log the tools read are synthetic (see `docs/decisions.md`). The Actor treats the plan as guidance, not a rule. The LLM cannot be seeded, so `seed` is the repetition index.

## Counts

| Item | Value |
| --- | --- |
| Model(s) | claude-haiku-5-5 |
| Traces | 45 |
| Completed | 44 |
| Failed (marked, kept) | 1 |
| Distinct tasks | 15 |
| Apps | 3 (logs, report, research) |
| LLM calls | 239 |
| Tool calls | 118 |
| Failed tool calls | 0 |
| Traces with more than one Planner iteration | 4 |
| Tool calls that overlap another call of the same task (parallel) | 26 |
| Tokens in / out | 235336 / 30971 |

## Per app

| App | Traces | Completed | Tool calls |
| --- | --- | --- | --- |
| logs | 15 | 15 | 27 |
| report | 15 | 15 | 30 |
| research | 15 | 14 | 61 |

## Tool calls per tool

| Tool | Calls |
| --- | --- |
| calc.evaluate_expression | 6 |
| calc.statistics_summary | 12 |
| calc.unit_convert | 9 |
| chart.make_bar_chart | 6 |
| chart.make_line_chart | 6 |
| logs.count_by_level | 9 |
| logs.find_errors | 3 |
| logs.parse_log | 6 |
| papers.get_abstract | 20 |
| papers.search_papers | 20 |
| rag.retrieve_passages | 13 |
| rag.summarize_passages | 8 |

## Spend (USD, from the token counts and the price table)

| Model | Traces | Spend | Mean per trace |
| --- | --- | --- | --- |
| claude-haiku-5-5 (in 0.1, out 0.5 USD per 1M tokens) | 45 | 0.0390 | 0.00087 |

## Failures

| Trace | Planner iterations | Tool calls |
| --- | --- | --- |
| research-3.r2 | 2 | 7 |
