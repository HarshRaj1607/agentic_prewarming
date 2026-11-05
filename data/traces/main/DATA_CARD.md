# Data card: Main corpus

Folder: `data/traces/main`. Generated 2026-11-05 by `python -m pwarm.agent.data_card`; every number below is computed from the trace files.

**MAIN CORPUS: 24 tasks; 5 repetitions on claude-haiku-5-5 and 2 on claude-sonnet-5-5. Emulated downstream results use these traces; tool timings are local.**

## What this is

Agent traces from a Planner, Actor, Evaluator loop with real LLM calls and real calls to five local MCP servers. Tool timings are local runs, not Lambda. The papers and the log the tools read are synthetic (see `docs/decisions.md`). The Actor treats the plan as guidance, not a rule. The LLM cannot be seeded, so `seed` is the repetition index.

## Counts

| Item | Value |
| --- | --- |
| Model(s) | claude-haiku-5-5, claude-sonnet-5-5 |
| Traces | 168 |
| Completed | 158 |
| Failed (marked, kept) | 10 |
| Distinct tasks | 24 |
| Apps | 3 (logs, report, research) |
| LLM calls | 890 |
| Tool calls | 492 |
| Failed tool calls | 0 |
| Traces with more than one Planner iteration | 23 |
| Tool calls that overlap another call of the same task (parallel) | 175 |
| Tokens in / out | 891617 / 137774 |

## Per app

| App | Traces | Completed | Tool calls |
| --- | --- | --- | --- |
| logs | 56 | 51 | 130 |
| report | 56 | 56 | 115 |
| research | 56 | 51 | 247 |

## Tool calls per tool

| Tool | Calls |
| --- | --- |
| calc.evaluate_expression | 27 |
| calc.statistics_summary | 40 |
| calc.unit_convert | 41 |
| chart.make_bar_chart | 21 |
| chart.make_line_chart | 21 |
| logs.count_by_level | 43 |
| logs.find_errors | 24 |
| logs.parse_log | 28 |
| papers.get_abstract | 103 |
| papers.search_papers | 92 |
| rag.retrieve_passages | 42 |
| rag.summarize_passages | 10 |

## Spend (USD, from the token counts and the price table)

| Model | Traces | Spend | Mean per trace |
| --- | --- | --- | --- |
| claude-haiku-5-5 (in 0.1, out 0.5 USD per 1M tokens) | 120 | 0.1173 | 0.00098 |
| claude-sonnet-5-5 (in 2.0, out 10.0 USD per 1M tokens) | 48 | 0.8141 | 0.01696 |

## Failures

| Trace | Planner iterations | Tool calls |
| --- | --- | --- |
| logs-8.r0 | 2 | 2 |
| research-3.r1 | 2 | 8 |
| research-7.r1 | 2 | 9 |
| logs-8.r1 | 2 | 2 |
| research-3.r2 | 2 | 9 |
| logs-8.r2 | 2 | 1 |
| logs-8.r3 | 2 | 1 |
| logs-8.r4 | 2 | 2 |
| research-1.r0 | 2 | 6 |
| research-6.r1 | 2 | 8 |
