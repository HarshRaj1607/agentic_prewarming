"""ESTIMATE FOR prereg-v2, TRAIN traces only (Haiku, the 12 train tasks of data/splits.json).

    python scripts/plan_width_train_estimate.py > reports/plan_width_train_estimate.txt

Fit and replay on the train tasks, headline cell (cold 300 ms, keep-alive 300 s), 30 seeds, the three
workloads. Compares all_separate, plan_all, plan_width, keep_warm. EMULATED. The test tasks are not
loaded into the analysis: traces of other tasks are dropped before anything is run. This is not an
E1 side and no verdict comes from it; it exists so the size of the expected effect was written down
before any fresh trace exists.

Part 1 counts, from the recorded calls of the train traces, how many extra instances the parallel
calls of one Actor turn needed and how many the plan implies (variant A: planned entries per function;
variant B: distinct planned tools per function)."""
import sys
from collections import defaultdict

import numpy as np
import yaml

from pwarm.agent.trace import load_traces
from pwarm.analysis.e0 import cluster_of
from pwarm.emu import EmuConfig, emulate
from pwarm.emu.workloads import load_workloads, make_arrivals
from pwarm.experiments.exploratory_causes import classify
from pwarm.policies.registry import build_policy
from pwarm.split import load_split

with open("config/apps.yaml", encoding="utf-8") as f:
    apps = yaml.safe_load(f)
MEM = apps["server_memory_mb"]
APP_TOOLS = {a: s["tools"] for a, s in apps["apps"].items()}
TOOLS = sorted({t for ts in APP_TOOLS.values() for t in ts})
train_tasks = set(load_split()["train"])
train = [t for t in load_traces("data/traces/main")
         if "haiku" in t.model_id and cluster_of(t.task_id) in train_tasks]
assert len(train) == 60 and all(cluster_of(t.task_id) in train_tasks for t in train)


def server_of(tool: str) -> str:
    return tool.split(".", 1)[0]  # all-separate layout: one function per server


def peak_concurrency(calls) -> int:
    events = sorted([(c.t_start_ms, 1) for c in calls] + [(c.t_end_ms, -1) for c in calls],
                    key=lambda e: (e[0], e[1]))
    cur = peak = 0
    for _, d in events:
        cur += d
        peak = max(peak, cur)
    return peak


counts = {"A": [0, 0, 0], "B": [0, 0, 0]}  # extra instances needed, covered by the plan, unused
groups = 0
for tr in train:
    plans = {p.iteration: p for p in tr.plans}
    by_iter = defaultdict(list)
    for s in tr.steps:
        if s.kind == "tool":
            by_iter[s.iteration].append(s)
    for it, calls in by_iter.items():
        plan = plans.get(it)
        per_fn = defaultdict(list)
        for c in calls:
            per_fn[server_of(c.tool)].append(c)
        for fn, cs in per_fn.items():
            peak = peak_concurrency(cs)
            planned = [t for t in (plan.tools if plan else ()) if server_of(t) == fn]
            for mode, width in (("A", len(planned)), ("B", len(set(planned)))):
                counts[mode][0] += peak - 1
                counts[mode][1] += max(0, min(width, peak) - 1)
                counts[mode][2] += max(0, width - peak)
            groups += peak > 1
print("plan_width train estimate (EMULATED, TRAIN traces only)")
print(f"\nPart 1. {len(train)} train traces; (iteration, function) groups with parallel calls: {groups}")
for mode, (need, cov, unused) in counts.items():
    print(f"  variant {mode}: extra instances needed {need}, covered by the plan {cov} "
          f"({cov / need * 100:.0f}%), instances prewarmed beyond need {unused}")

cold, keep = 300.0, 300.0
cfg = EmuConfig.from_constants(cold, keep)
names = ("all_separate", "plan_all", "plan_width", "keep_warm")
print("\nPart 2. replay of train traces, headline cell, 30 seeds (means per replication of 200 tasks)")
print(f"{'workload':8s} {'policy':13s} {'p95 ms':>7s} {'cold-call share':>16s} {'cold:parallel':>14s} "
      f"{'cold:no inst':>13s} {'prewarms':>9s} {'MCP uUSD':>9s} {'total uUSD':>11s}")
for w, spec in load_workloads()["workloads"].items():
    res = defaultdict(list)
    for seed in range(30):
        arrivals = make_arrivals(train, spec, 200, seed)
        for n in names:
            pol = build_policy(n, MEM, APP_TOOLS, keep)
            r = emulate(arrivals, pol.layout(TOOLS, train), pol, cfg)
            c = classify(list(r.calls))
            lat = np.array([x.latency_ms for x in r.calls])
            res[n].append((np.percentile(lat, 95),
                           (c["cold_parallel"] + c["cold_no_instance"]) / len(lat),
                           c["cold_parallel"], c["cold_no_instance"], r.prewarm_count,
                           r.mcp_cost_usd * 1e6, r.total_cost_usd * 1e6))
    for n in names:
        a = np.array(res[n]).mean(axis=0)
        print(f"{w:8s} {n:13s} {a[0]:7.0f} {a[1] * 100:15.1f}% {a[2]:14.1f} {a[3]:13.1f} "
              f"{a[4]:9.1f} {a[5]:9.1f} {a[6]:11.1f}")
sys.stdout.flush()
