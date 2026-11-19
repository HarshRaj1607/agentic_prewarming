"""EXPLORATORY, POST-HOC: why calls were not warm, for plan_all and keep_warm in the sparse workload.

    python -m pwarm.experiments.exploratory_causes --real --e1 runs/e1 --out runs/e2/causes.json

Replays the same runs as E1 (main side, headline cell, same seeds), checks that every run hash equals
E1's, and classifies each call from its recorded call record. The emulator and the policies are not
changed. Causes:
  cold_parallel     a cold call while another call to the same function, issued earlier, was still
                    in flight (its instance was busy, so a second instance had to start)
  cold_no_instance  any other cold call (no instance existed: never started, or expired)
  prewarm_wait      the call joined an instance that a prewarm was still starting
  warm              served by an idle instance
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from pwarm.agent.trace import load_traces
from pwarm.emu import EmuConfig, emulate, result_to_json
from pwarm.emu.workloads import make_arrivals
from pwarm.experiments import e1_run as E1
from pwarm.policies.registry import build_policy
from pwarm.split import load_split

POLICIES = ("plan_all", "keep_warm")
WORKLOAD = "sparse"
KEYS = ("cold_no_instance", "cold_parallel", "prewarm_wait", "warm")


def classify(calls) -> dict:
    """Count the calls of one run by cause. `calls` are CallRecords in issue order."""
    out = dict.fromkeys(KEYS, 0)
    for i, c in enumerate(calls):
        if c.kind == "warm":
            out["warm"] += 1
        elif c.kind == "prewarm_wait":
            out["prewarm_wait"] += 1
        else:
            busy = any(o.function_id == c.function_id and o.issue_ms <= c.issue_ms < o.return_ms
                       for o in calls[:i])
            out["cold_parallel" if busy else "cold_no_instance"] += 1
    return out


def causes_for(d, workload: str, policies, hashes: dict | None = None) -> dict:
    """{policy: {"mean": ..., "share": ...}} for one workload at the headline cell (main side).
    hashes: {(policy, seed): run hash} from the run being explained, checked when given."""
    side = d.sides["main"]
    cold, keep = E1.HEADLINE
    per_policy = {p: [] for p in policies}
    for seed in d.seeds:
        arrivals = make_arrivals(list(side.replay), d.workloads[workload], d.n_tasks, seed)
        for p in policies:
            policy = build_policy(p, d.mem, d.app_tools, keep, d.params)
            layout = policy.layout(list(d.tools), list(side.fit))
            res = emulate(arrivals, layout, policy, EmuConfig.from_constants(cold, keep))
            if hashes is not None:
                h = hashlib.sha256(result_to_json(res).encode("utf-8")).hexdigest()
                if h != hashes[(p, seed)]:
                    raise RuntimeError(f"{p} seed {seed}: replay differs from the run")
            counts = classify(list(res.calls))
            counts["calls"] = len(res.calls)
            per_policy[p].append(counts)
    out = {}
    for p, runs in per_policy.items():
        mean = {k: float(np.mean([r[k] for r in runs])) for k in (*KEYS, "calls")}
        out[p] = {"mean": mean, "share": {k: mean[k] / mean["calls"] for k in KEYS}}
    return out


def run_causes(d, e1_hashes: dict | None = None) -> dict:
    """e1_hashes: {(policy, seed): run hash} from the E1 records, checked when given."""
    cold, keep = E1.HEADLINE
    return {"workload": WORKLOAD, "cell": [cold, keep], "n_seeds": len(d.seeds),
            "policies": causes_for(d, WORKLOAD, POLICIES, e1_hashes)}


V2_POLICIES = ("plan_width", "plan_all", "keep_warm")


def run_causes_v2(d, records: list[dict]) -> dict:
    """prereg-v2: the three policies in every workload; every replay is checked against the run."""
    head = {(r["workload"], r["policy"], r["seed"]): r["hash"] for r in records
            if (r["side"], r["cold_ms"], r["keep_s"], r["variant"]) == ("main", *E1.HEADLINE, "base")}
    return {"cell": list(E1.HEADLINE), "n_seeds": len(d.seeds),
            "workloads": {w: causes_for(d, w, V2_POLICIES,
                                        {(p, s): head[(w, p, s)] for p in V2_POLICIES
                                         for s in d.seeds}) for w in d.workloads}}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--synthetic", action="store_true")
    mode.add_argument("--real", action="store_true")
    ap.add_argument("--e1", default=None, help="E1 run folder, to check every run hash")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", type=int, default=30)
    args = ap.parse_args(argv)
    if Path(args.out).exists():
        sys.exit(f"{args.out} exists: results are never overwritten")
    hashes = None
    if args.real:
        E1.check_frozen_inputs()
        traces = load_traces(E1.ROOT / "data" / "traces" / "main")
        split = load_split(E1.ROOT / "data" / "splits.json")
        if args.e1:
            recs = [json.loads(line) for line in
                    (Path(args.e1) / "results.jsonl").read_text(encoding="utf-8").splitlines() if line]
            hashes = {(r["policy"], r["seed"]): r["hash"] for r in recs
                      if (r["side"], r["workload"], r["cold_ms"], r["keep_s"], r["variant"])
                      == ("main", WORKLOAD, *E1.HEADLINE, "base")}
    else:
        from pwarm.experiments.synthetic_corpus import make_corpus
        traces, split = make_corpus()
    d = E1.design_from(traces, split, seeds=range(args.seeds))
    result = run_causes(d, hashes)
    Path(args.out).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
