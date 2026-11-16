"""E2 runner: ablations of plan_score at the headline cell (PREREG.md section 10). EMULATED.

    python -m pwarm.experiments.e2_run --real --out runs/e2 --workers 8

Same arrivals as E1 (same seeds, same replay pool, Haiku, main side), so every E2 run can be
checked against the E1 run of the same cell. Variants (all at cold 300 ms, keep-alive 300 s):
  A1 plan only (a0 = 1, drift_decay = 1)      A5 plan noise p in {0, 0.1, 0.2, 0.4}
  A2 history_only                             A6 k in {1, 2, 3, all}
  A3 drift_decay = 1                          A7 c_ms in {0, 50, 100, 200}   (A4 is c_ms = 0)
  A4 c_ms = 0                                 A8 all_merged multiplier {1.0, 1.5, 2.0}
plus plan_score and all_separate as references. No win rule: the report is descriptive.

Plan noise (PREREG says "drop or add tools with probability p, applied to the plan only, fixed
seed per replication"; the exact rule is ours): in every plan of every arrival, each planned entry
is dropped with probability p, and in each of the len(plan) + 1 gaps one tool drawn uniformly from
the vocabulary is inserted with probability p. The generator is seeded by (seed, p), one stream per
replication, drawn in arrival order, so every policy would see the same noisy plans.
"""
import argparse
import copy
import dataclasses
import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pwarm.agent.trace import Plan, TaskTrace, load_traces
from pwarm.analysis.e0 import trace_metrics
from pwarm.emu import EmuConfig, emulate, p95_ms, result_to_json
from pwarm.emu.workloads import make_arrivals
from pwarm.experiments import e1_run as E1
from pwarm.policies.registry import build_policy
from pwarm.split import load_split

HEADLINE = E1.HEADLINE
NOISE = (0.0, 0.1, 0.2, 0.4)


@dataclass(frozen=True)
class Variant:
    label: str
    ablation: str            # "ref", "A1" ... "A8"
    policy: str              # registry name
    plan_score: tuple = ()   # overrides of the plan_score parameters, as (name, value) pairs
    noise: float = 0.0
    merged_multiplier: float = 1.0


def variants() -> list[Variant]:
    v = [Variant("plan_score", "ref", "plan_score"), Variant("all_separate", "ref", "all_separate"),
         Variant("A1 plan only", "A1", "plan_score", (("a0", 1.0), ("drift_decay", 1.0))),
         Variant("A2 history_only", "A2", "history_only"),
         Variant("A3 drift_decay=1", "A3", "plan_score", (("drift_decay", 1.0),)),
         Variant("A4 c_ms=0", "A4", "plan_score", (("c_ms", 0.0),))]
    v += [Variant(f"A5 noise {p:g}", "A5", "plan_score", (), p) for p in NOISE]
    v += [Variant(f"A6 k={k if k else 'all'}", "A6", "plan_score", (("k", k),))
          for k in (1, 2, 3, None)]
    v += [Variant(f"A7 c_ms={c:g}", "A7", "plan_score", (("c_ms", float(c)),))
          for c in (0, 50, 100, 200)]
    v += [Variant(f"A8 merged x{m:g}", "A8", "all_merged", (), 0.0, m) for m in (1.0, 1.5, 2.0)]
    return v


def noisy_plans(trace: TaskTrace, p: float, rng, vocabulary: tuple) -> TaskTrace:
    """Copy of the trace with every plan perturbed (steps are untouched)."""
    new = []
    for plan in trace.plans:
        tools = []
        for entry in plan.tools:
            if rng.random() < p:
                tools.append(vocabulary[int(rng.integers(0, len(vocabulary)))])
            if rng.random() >= p:
                tools.append(entry)
        if rng.random() < p:
            tools.append(vocabulary[int(rng.integers(0, len(vocabulary)))])
        new.append(Plan(plan.iteration, plan.t_ready_ms, tuple(tools)))
    return dataclasses.replace(trace, plans=tuple(new))


def arrivals_hash(arrivals) -> str:
    """Same formula as e1_run.run_chunk, so E1 and E2 hashes can be compared."""
    return hashlib.sha256("|".join(f"{a.trace.task_id}@{a.arrival_ms!r}" for a in arrivals)
                          .encode("utf-8")).hexdigest()


_DESIGN = None


def _init(design) -> None:
    global _DESIGN
    _DESIGN = design


def make_policy(v: Variant, d, keep_alive_s: float):
    """The policy of one variant: config/policies.yaml with the variant's plan_score overrides."""
    params = copy.deepcopy(d.params)
    params["plan_score"].update(dict(v.plan_score))
    return build_policy(v.policy, d.mem, d.app_tools, keep_alive_s, params)


def run_chunk(chunk: tuple, d=None) -> list[dict]:
    d = d or _DESIGN
    workload, seed = chunk
    side = d.sides["main"]
    pool = list(side.replay)
    arrivals = make_arrivals(pool, d.workloads[workload], d.n_tasks, seed)
    base_hash = arrivals_hash(arrivals)
    cold, keep = HEADLINE
    records = []
    for v in variants():
        policy = make_policy(v, d, keep)
        layout = policy.layout(list(d.tools), list(side.fit))
        arr = arrivals
        if v.noise or v.ablation == "A5":
            rng = np.random.default_rng([seed, round(v.noise * 100)])
            arr = [dataclasses.replace(a, trace=noisy_plans(a.trace, v.noise, rng, d.tools))
                   for a in arrivals]
        cfg = dataclasses.replace(EmuConfig.from_constants(cold, keep),
                                  merged_cold_start_multiplier=v.merged_multiplier)
        res = emulate(arr, layout, policy, cfg)
        records.append({
            "side": "main", "workload": workload, "policy": v.label, "policy_name": v.policy,
            "ablation": v.ablation, "cold_ms": cold, "keep_s": keep, "variant": "base",
            "seed": seed, "p95_ms": p95_ms(res), "n_calls": len(res.calls),
            "n_cold_calls": sum(c.kind == "cold" for c in res.calls), "prewarms": res.prewarm_count,
            "cold_starts": res.cold_start_count, "mcp_usd": res.mcp_cost_usd,
            "actor_usd": res.actor_cost_usd, "total_usd": res.total_cost_usd,
            "arrivals_hash": base_hash,
            "hash": hashlib.sha256(result_to_json(res).encode("utf-8")).hexdigest()})
    return records


def run_design(d, workers: int = 1) -> list[dict]:
    chunks = [(w, s) for w in d.workloads for s in d.seeds]
    if workers <= 1:
        parts = [run_chunk(c, d) for c in chunks]
    else:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(d,)) as ex:
            parts = list(ex.map(run_chunk, chunks, chunksize=1))
    return sorted((r for p in parts for r in p),
                  key=lambda r: (r["workload"], r["policy"], r["seed"]))


def pool_flags(d) -> dict:
    """Per replay-pool index: the task, whether the trace drifts (some call not covered under the
    multiset rule, E0's definition) and whether it is long (at least 4 tool calls)."""
    ms = [trace_metrics(t) for t in d.sides["main"].replay]
    return {"main_pool_clusters": [m.cluster for m in ms],
            "pool_drift": [bool(m.cov_multi < m.n_calls) for m in ms],
            "pool_long": [bool(m.n_calls >= 4) for m in ms]}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--synthetic", action="store_true")
    mode.add_argument("--real", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--tasks", type=int, default=None)
    args = ap.parse_args(argv)
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty: choose a new folder (results are never overwritten)")
    extra: dict = {}
    if args.real:
        extra = E1.check_frozen_inputs()
        traces = load_traces(E1.ROOT / "data" / "traces" / "main")
        split = load_split(E1.ROOT / "data" / "splits.json")
    else:
        from pwarm.experiments.synthetic_corpus import make_corpus
        traces, split = make_corpus()
    d = E1.design_from(traces, split, seeds=range(args.seeds), n_tasks=args.tasks)
    records = run_design(d, args.workers)
    out.mkdir(parents=True, exist_ok=True)
    import json
    with open(out / "results.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in records)
    man = E1.manifest(d, records, "real" if args.real else "synthetic", {**extra, **pool_flags(d)})
    man["experiment"] = "E2"
    man["variants"] = [v.label for v in variants()]
    (out / "manifest.json").write_text(json.dumps(man, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")
    print(f"{len(records)} runs (EMULATED); results hash {man['results_hash']}; wrote {out}")


if __name__ == "__main__":
    main()
