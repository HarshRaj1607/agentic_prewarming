# Brief: V. Experimental Setup and Emulator

**Owner:** Ma'am with Harsh (Methodology, shared with the Approach brief). Nikhil built the emulator and the baselines and is the person to ask about emulator behaviour.
**Page budget:** 1.25 pages in the 10-page version (CCGrid, see `docs/briefs/README.md`); in the 6-page version (provisional, assumptions not confirmed) Setup and Approach share one section, "Methodology", of 1.6 pages, and the owners split it.
**Read time:** 6 minutes.
**Everything here is EMULATED.** No number in this section comes from a real Lambda deployment.
**Status:** corrected on 2026-11-19 against `SPEC.md` and `src/pwarm/emu/`. This replaces the first version of this brief (see section 7 for what changed).

---

## 1. What this section must achieve

A reviewer should finish it knowing exactly what was replayed, what the emulator does and does not model, which numbers are assumptions, and why the results cannot be mistaken for real-cloud measurements. Say the emulator is verified (tests, hand-walked traces) and not validated against a real deployment. Honesty here protects the whole paper.

## 2. Key facts (five things to say)

1. **What is replayed.** Real agent runs: an LLM agent (`claude-haiku-5-5` primary, `claude-sonnet-5-5` as a robustness check) on 24 tasks across 3 apps (logs, report, research), 8 tasks each, against local MCP servers: 168 traces (Haiku 5 repetitions, 120; Sonnet 2 repetitions, 48). Source: `PREREG.md` section 4. Tool timings are local, not Lambda; the papers and the log are synthetic (`data/DATA_CARD.md`).
2. **What the emulator does** (checked against the code, see section 7): a deterministic discrete-event replay (events ordered by time, ties broken by creation order, `src/pwarm/emu/engine.py`); one instance serves one request at a time; a call takes an idle instance, else joins a starting prewarm, else starts a new instance (cold start); there is no cap on instances; an idle instance expires exactly when its keep-alive runs out, with no jitter, and the boundary instant counts as expired; billing is the request fee plus memory (GB) times billed time, rounded up to whole milliseconds, with the cold-start init time billed (`SPEC.md` section 2.2). A recorded timeline dilates: one delayed call delays every step after it.
3. **Calls between fused tools: the emulator models none.** The Actor calls every tool directly, as one invocation of the function that holds it. A merged or fused function (`all_merged`, `fusion_rule`) therefore costs two things only: its cold start is multiplied (the multiplier applies when the function holds more than one tool, 1.0 in E1 and E1-v2) and it is billed at the memory of its largest member on every call. No remote-call hop, no double billing, no cold-start cascade between tools is modelled. Say this plainly, because the literature on fusion is about exactly those costs.
4. **Split by task, never by trace.** 12 train tasks and 12 test tasks (4 and 4 per app, seed 0); fitted parts (`history_only`, `plan_score`, `fusion_rule`) use train tasks only; E1 replays test tasks only; nothing is tuned. Split file hash in `PREREG.md` section 4 and `data/splits.json`. A second, fresh set of 24 tasks (168 traces, used once) tests `plan_width` in E1-v2: `PREREG_v2.md` section 5. Fresh tasks are new tasks of the same pattern, not a different domain.
5. **Metric and rule.** p95 of tool-call latency as the Actor sees it (cold start, waiting for a starting instance and warm overhead included), 30 seeds, 200 task arrivals per replication, the same arrivals for every policy (paired). A policy beats another in a cell only if the 95% bootstrap CI of the paired difference is entirely below zero, the relative reduction is at least 5%, and total cost is at most 1.10 times `all_separate` (`PREREG.md` sections 3 and 9). A workload counts in a verdict only if its baseline cold share is at least 5%.

## 3. Tables and figures to include

| Asset | File | One-line caption |
| --- | --- | --- |
| Table (write by hand, compact) | constants, below | Emulator constants and how each is used (all emulated, all but price and billing rule are assumptions). |
| Table (or one sentence if space is short) | workloads, below | Arrival workloads (assumptions). |
| Diagram 3 (single column, rough draft) | `paper/generated/diagrams/emulator_pipeline.pdf` (preview `paper/generated/diagrams/emulator_pipeline.png`) | Evaluation pipeline: recorded traces and a workload drive the emulator; a policy acts through prewarm calls; call records give p95, cold-call share and cost, then statistics and sanity checks. |

Diagram 3 is a rough draft (Nikhil restyles it if he responds; otherwise the draft stays). It carries no numbers. Cut it first if the section runs over 1.25 pages.

**Constants table (corrected).** Source: `config/constants.yaml`, `PREREG.md` sections 5 and 6, `src/pwarm/emu/types.py`.

| Constant | Value(s) | How it is used | Label |
| --- | --- | --- | --- |
| Cold start | 100 / **300** / 1000 / 3000 ms | swept on a grid, headline 300 ms | assumption |
| Keep-alive | 60 / **300** / 900 s | swept on a grid, headline 300 s | assumption |
| Warm invoke overhead | range 5 to 20 ms | fixed at the midpoint 12.5 ms; 5 and 20 ms one at a time in the sensitivity table | assumption |
| Ping (prewarm) handler time | range 1 to 10 ms | fixed at the midpoint 5.5 ms; 1 and 10 ms one at a time in the sensitivity table | assumption |
| Merged-function cold-start multiplier | 1.0 / 1.5 / 2.0 | 1.0 in E1 and E1-v2; 1.5 and 2.0 only in the E2 ablation A8 (test split) | assumption |
| Function memory | calc 128, chart 200, logs 400, papers 400, rag 512 MB | fixed, not swept | sizes taken from the values FAME reports (labelled `published_number` in `config/constants.yaml`); which server gets which size is our assumption (`PREREG.md` section 5) |
| Lambda price | $0.20 per 1M requests; $0.0000166667 per GB-s (x86, us-east-1) | `src/pwarm/emu/engine.py` bill() | vendor doc (aws.amazon.com/lambda/pricing, accessed 2026-11-01) |
| Init time billed | yes | cold-start time added to the billed duration | vendor doc |
| Remote-call overhead | 20 / 60 ms in the config | **not used by the emulator** (see below) | not a model parameter |

**`remote_call_overhead_ms`: do not list it as a modelled cost.** It is defined in `config/constants.yaml` and never read by any code (a search of `src/` finds no use). `PREREG.md` section 6 already says so. Either leave the row out of the paper's table or write "defined in the config, not used by the emulator", and never describe it as a cost the emulator charges for fused functions.

Say plainly: AWS does not publish a cold-start number or an idle-instance lifetime, so cold start and keep-alive are swept ranges, not measurements. One open note in `config/constants.yaml`: 1 ms billing granularity was not re-confirmed on the pricing page; treat it as vendor knowledge and say so, or check it before submission.

**Workloads table.** All values are assumptions (`config/workloads.yaml`). One replication = one seed = 200 arrivals drawn with replacement from the replayed traces. No warm-up is discarded (the all-cold start is part of the system).

| Workload | Arrival process | Why this one |
| --- | --- | --- |
| steady | Poisson, mean gap 20 s | a busy service |
| sparse | Poisson, mean gap 600 s | longer than keep-alive 60 and 300 s, shorter than 900 s |
| bursty | bursts of 10 tasks, mean 1 s between tasks inside a burst, mean 300 s between bursts | clustered use |

Also give the share of tool calls that are cold under `all_separate` at the headline cell (emulated, Haiku): **steady 6.5%, sparse 63.9%, bursty 15.1%** on the v1 test split (`PREREG.md` section 7, `reports/cold_share_test_split.txt`); **steady 7.0%, sparse 55.7%, bursty 14.2%** on the fresh tasks (`reports/e1_v2.md`, `reports/cold_share_fresh.txt`). This matters because p95 cannot move once 5% or fewer of the calls are cold, and steady sits only 1.5 points above that line on the test split (`PREREG.md` section 7) and 2.0 points above it on the fresh tasks (`reports/e1_v2.md`).

## 4. What not to claim

- Do not call the emulator "validated". It is **verified** (tests T1 to T8 in `tests/test_emulator.py`, hand-walked traces) but **not validated** against a real deployment.
- Do not say cold-start or keep-alive values are measured. They are assumptions swept over a grid.
- Do not claim local tool timings represent Lambda timings.
- Do not say the emulator models the cost of calls between fused tools, or list a remote-call overhead as modelled.
- Do not present the total-cost guardrail as proving prewarming is cheap. Actor (LLM) cost dominates the total, so the guardrail is weak; always give the MCP-only cost ratio beside it (`reports/e1_v2.md`, cost table, shows both the MCP cost and the total).
- Do not mention the repo link, author names or "our earlier work" (double-blind).
- Do not describe the fresh tasks as a different domain or as held out from the authors' knowledge. They are new tasks of the same pattern; the task writer was told the mix and the format, not the purpose (`PREREG_v2.md` section 5).

## 5. Limitations this section should state (one sentence each)

- Two concurrent calls to a cold function each pay a cold start: a starting instance is not shared between calls. This is an emulator assumption and it affects parallel tool calls under every policy (`PREREG.md` section 11; engine.py `starting`/`claimed`).
- One request per instance (a function is one MCP server). Assumption about the platform; it is the premise of `plan_width`.
- No tool-to-tool calls and no remote-call cost between fused tools are modelled (key fact 3).
- `keep_warm` idle cost after the last task is not counted (the engine stops sending ticks once every task has finished), so its cost is understated (`PREREG.md` section 11).
- The oracle is a latency bound only; its cost is never reported.
- The v1 test split is lopsided: more long chains than train (`docs/decisions.md`, the entry on the split; counted on Haiku traces: at least 4 tool calls, 25 test traces and 7 train). The swapped-sides run is reported as a sensitivity check (`reports/e1.md`).
- Tool timings are local, the corpus is small (24 tasks per set), and traces come from one model family.

## 6. Source file for every number

| Fact | Where to check |
| --- | --- |
| Constants and evidence labels | `config/constants.yaml` |
| Constants actually used by the emulator (midpoints, multiplier default, Actor memory) | `src/pwarm/emu/types.py` (`EmuConfig.from_constants`) |
| Workloads | `config/workloads.yaml`, `PREREG.md` section 7 |
| Split rule, hash, composition | `PREREG.md` section 4, `data/splits.json` |
| Metric, win rule, guardrail, counted-workloads rule | `PREREG.md` sections 3 and 9 |
| Cold-share tables | `PREREG.md` section 7, `reports/e1_v2.md` (fresh) |
| Fresh tasks | `PREREG_v2.md` section 5, `config/fresh_tasks.yaml` |
| Trace counts | `PREREG.md` section 4, `reports/e0.md` (v1 corpus), `PREREG_v2.md` section 11 (fresh) |
| Stated limitations | `PREREG.md` section 11, `PREREG_v2.md` section 9 |

## 7. Verify before writing

The first version of this brief held statements from memory. They were checked on 2026-11-19 against `SPEC.md` and `src/pwarm/emu/`. Result:

| Statement | Result | Where |
| --- | --- | --- |
| Deterministic replay | confirmed. Event heap ordered by (time, creation counter); same seed gives identical runs (test T7) | `src/pwarm/emu/engine.py` (push, run), `tests/test_emulator.py` (T7), `SPEC.md` section 4 |
| No concurrency limit | confirmed. A new instance is created whenever no idle or starting instance exists; no cap anywhere | `src/pwarm/emu/engine.py` (serve_call, new_instance) |
| Exact keep-alive, no jitter | confirmed. An instance is expired when its idle time reaches the keep-alive; the boundary instant is expired | `src/pwarm/emu/engine.py` (purge and the module docstring) |
| One request per instance | confirmed | `SPEC.md` section 2.2, `src/pwarm/emu/engine.py` |
| Remote-call overhead applied to fused functions | **wrong in the first version.** The constant is not used by the emulator | `config/constants.yaml` (defined), `PREREG.md` section 6 (says unused); no use under `src/` |
| Warm overhead and ping handler "swept" | **wrong in the first version.** Fixed at the midpoint in E1 and E1-v2, varied one at a time in the sensitivity table | `src/pwarm/emu/types.py`, `reports/e1_v2.md` (sensitivity table) |
| Merged multiplier "swept" | **partly wrong.** 1.0 in E1 and E1-v2; swept only in ablation A8 | `PREREG.md` section 5, `reports/e2.md` |
| Function memory "published number" | **inexact.** The set of sizes comes from FAME; the assignment per server is ours and fixed | `config/constants.yaml`, `PREREG.md` section 5 |

Still to do before submission: re-confirm the 1 ms billing granularity on the AWS pricing page; Ishita to check the FAME memory sizes against the FAME paper (`paper/refs.bib`, key `kollorath2026fame`; the sizes are in `config/constants.yaml`, not in `docs/prior_work_notes.md`).

## 8. Who to ask

Emulator behaviour: Nikhil (owner), or Harsh via the agent. Numbers and the citation of FAME: Ishita for an audit once a draft exists.
