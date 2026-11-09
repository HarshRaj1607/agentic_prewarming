# Nikhil: spec from here on (baseline policies, then emulator review)

Project: plan-based prewarming for MCP tools on FaaS (emulated). Repo: https://github.com/HarshRaj1607/agentic_prewarming
This file replaces the emulator card in `docs/team/NIKHIL.md`. The emulator is already built and merged to `main` (73 tests pass on the branch `harsh/merged-routing`, which Harsh merges before you start NK-02), but nobody besides the agent has looked at it. You build the baseline policies on top of it.

Put this file in the repo as `docs/team/NIKHIL_SPEC.md`.

## Where we are

Done: MCP servers, 24 tasks, a corpus of 168 real agent traces in `data/traces/main/`, the emulator in `src/pwarm/emu/`, E0 code (Harsh).
Not done: policies (you), `plan_score` (Harsh), `PREREG.md`, E1 and E2.
We are a few days behind. Aim for working and tested, not perfect.

## Read first (30 min)

1. `SPEC.md` sections 2.2 to 2.4 (emulator model, the `Policy` interface, the policy table) and S5.
2. `src/pwarm/emu/types.py` (`Policy`, `Event`, `EmuView`, `Prewarm`, `NullPolicy`) and `src/pwarm/emu/layouts.py`.
3. `CONTRIBUTING.md`.

## Design decisions (approved by Harsh, 2026-11-09; also in `docs/decisions.md`)

Follow these. If one looks wrong when you build it, write it in your log and ask Harsh; do not change it yourself.

- **D1 `all_merged` and shared tools.** One merged function per application, but `calc` and `chart` tools are used by both `logs` and `report`. A tool shared by two apps is **duplicated**: each app gets its own function holding it. The emulator now supports this: `FunctionSpec.app` (optional) ties a function to one app, and a call is routed by its task's app. Build each function with `merged_function(f"merged_{app}", tools, server_memory_mb, app=app)`. App tool lists come from `config/apps.yaml`.
- **D2 `fusion_rule`.** SPEC says "at least half of training tasks", but over all tasks no pair can reach half because apps use different tools. Use this instead: a *chain* is one training trace (the tools it actually called). Fuse tools `a` and `b` if, among training traces where `a` or `b` was called, at least half called both. Then take the transitive closure (connected groups). Start from the all-separate layout (one function per server); each fused group is pulled out into one function `fused_<n>` (memory = largest member, via `merged_function`), and the remaining tools of a server stay in the server's function. Document the deviation from Fusionize in the log.
- **D3 `keep_warm`.** `tau_s = tau_fraction * keep_alive_s` with `tau_fraction = 0.8` in `config/policies.yaml` (ping just before expiry). A fraction, not an absolute number, so it follows the keep-alive grid. `tick_ms = tau_s * 1000`.
- **D4 `history_only`.** First-order Markov model with Laplace smoothing (add 1), fitted on training traces only. Acts at the same moments as `plan_score`: on `PLAN_READY` and on every Actor `LLM_START`. At each, predict the single most likely next tool (top 1) from the last tool in `view.called`, or the start token if none, and prewarm that tool's function.
- **D5 Split.** By task id, never by trace. Seed 0, stratified by app: for each app, sort its task ids, shuffle with `numpy.random.default_rng(0)`, take 4 train and 4 test. 24 tasks, 12 and 12. All traces of a task (both models, all repetitions) go on the task's side. **Trace ids carry the repetition**: `logs-1.r0`, `logs-1.r1`, ... The task is the part before `.r`; use `cluster_of(trace.task_id)` from `src/pwarm/analysis/e0.py` and split those, otherwise repetitions of one task land on both sides. The test in NK-01 must check this on the real corpus. Which model's traces E1 uses is decided in `PREREG.md`, not by you.
- **D6 (Harsh to confirm; do it this way until he says otherwise).** `plan_all` and `history_only` skip a function that is already in `view.warm_functions` or `view.starting_functions`, as `plan_score` does (SPEC 2.4). `plan_all` also prewarms each function at most once per `PLAN_READY`, even if several planned tools share it, and ignores planned tools that are not in the layout.

## Rules

- Branch `nikhil/<topic>`, never `main`. One pull request per card. Harsh reviews and merges.
- Tests first: write them, show them failing, then implement.
- Do not edit `SPRINT.md`. Write what you did in `docs/team/nikhil_log.md`: what you tested, what you did not, any assumption.
- Ask Harsh before changing anything that affects results (billing, how a prewarm is counted, cold-start handling) or adding anything not in `SPEC.md`.
- No policy may read a future event. Only `oracle` may (`uses_future=True`).
- No API key needed. Nothing here calls an LLM.

## Cards

### NK-01. Setup and train/test split (about 1.5 h)
Branch `nikhil/split`. Depends on: nothing.
- Do: create `config/policies.yaml` with parameters per policy: `keep_warm.tau_fraction: 0.8`, `history_only.smoothing: 1`, and `plan_score` with the SPEC values as data only (`k: 3`, `a0: 0.8`, `drift_decay: 0.5`, `a_min: 0.2`, `c_ms: 100`; Harsh writes the policy). Create the split of decision D5 and save it as `data/splits.json` (`{"seed": 0, "train": [...], "test": [...]}`, sorted ids).
- Done when: a test shows no task id is on both sides, each app is split about evenly, and rerunning gives the same file.

### NK-02. The four simple policies (about 2 h)
Branch `nikhil/policies-simple`. Depends on: NK-01 (only for `config/policies.yaml`).
- `all_separate`: does nothing. Same as `NullPolicy`; reuse it.
- `all_merged`: decision D1. A test checks that a shared tool (`calc.statistics_summary`) is in both the logs and the report function, and that each app's task is served by its own function.
- `plan_all`: on `PLAN_READY`, prewarm the function of every planned tool (see D6).
- `oracle`: `uses_future=True`; the engine then serves every call warm and reports no cost, so the policy itself only needs the all-separate layout and no actions. Its cost is never reported.
- Done when: each has a unit test on a small hand-built trace with the expected prewarms listed. (The shared no-lookahead test is NK-06; it covers these too.)

### NK-03. `fusion_rule` (about 2 h)
Branch `nikhil/policies-fusion`.
- Decision D2. Fit on training task ids only. This is Fusionize-inspired and not a reproduction; note the deviation in the log.
- Done when: a test builds a tiny training set where exactly one pair should fuse, checks the layout, and checks that a test-split task never changes the fit.

### NK-04. `keep_warm` (about 1.5 h)
Branch `nikhil/policies-keepwarm`.
- Decision D3. Ping each function every `tau_s` seconds, using the `TICK` event (`tick_ms`, see SPEC 2.3). `tau_fraction` is in `config/policies.yaml`; `keep_alive_s` is a constructor argument because E1 sweeps it.
- Done when: a test shows pings happen at the right times, including between tasks, and that nothing is pinged after the last task ends.

### NK-05. `history_only` (about 2.5 h)
Branch `nikhil/policies-history`.
- Decisions D4 and D6. A first-order Markov model of the next tool, fitted on training traces only; the start token covers the first call. **Do not write the model.** It exists: `src/pwarm/policies/markov.py` (`MarkovModel.fit(train_traces, tools)`, `.prob(last, nxt)`, `.top(last)`, and the `START` token), shared with `plan_score` so ablation A2 uses the same smoothing. Fit it inside `layout(tools, train)`, where `train` holds the training traces only. Your policy only decides when to prewarm (D4, D6). It is already on `main`. Do not replace `src/pwarm/policies/__init__.py`.
- It is a simplified stand-in for SpecBox-style prediction. Say so in the log.
- Done when: a test with a tiny training set checks the prediction table by hand, and a test confirms test-split ids are never used in fitting.

### NK-06. No-lookahead and determinism tests (about 1.5 h)
Branch `nikhil/policies-tests`. Depends on: NK-02 to NK-05 (can start with the ones that are done).
- One shared test: take two traces that are identical up to some step and differ after it (different later tools and a different later plan revision). For every policy except `oracle`, the prewarms emitted up to that step must be identical for both. This shows nothing from the future reaches the policy.
- One shared test: same seed and same input give byte-identical results for every policy.
- Done when: both pass for all seven policies.

### NK-07. Review the emulator (about 2 h)
Branch `nikhil/emulator-review`. Do after NK-02, or when you are waiting on feedback.
- Read `src/pwarm/emu/engine.py` and tests T1 to T8 in `tests/test_emulator.py`.
- Try to break it: write at least 3 new tests that the current ones would miss (examples: two parallel calls to a cold function, a keep-alive expiry exactly at a call time, a prewarm that arrives after the call).
- Do not change engine behaviour. If you find a bug, write it in the log and tell Harsh.
- Done when: the new tests pass or the bugs found are written down with a failing test for each.

### NK-08. Experiment runner for E1 (stretch, about 3 h)
Blocked until Harsh has frozen `PREREG.md` and tagged `prereg-v1`. Harsh will tell you. Details then.

## Order and timing

NK-01, NK-02, NK-04 and NK-05 can go in parallel if you want; NK-03 and NK-06 come after. Rough target: policies NK-01 to NK-06 done in 2 to 3 working days. Tell Harsh early if you are stuck on anything for more than an hour.

## Handoff

For each card: open the PR, update `docs/team/nikhil_log.md`, and message Harsh with the PR link. Harsh will walk one trace through your policies by hand before E1.
