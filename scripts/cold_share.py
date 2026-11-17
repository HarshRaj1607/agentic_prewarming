"""Baseline only: share of tool calls that are cold under all_separate, per workload and cell.

No policy comparison. Used to check, before the freeze, that each workload has a meaningful
cold share at the proposed headline cell. EMULATED.
Usage: python scripts/cold_share.py [model] [all|test]   (default: haiku all)
"test" replays only the test side of data/splits.json, as E1 will; "all" uses every task;
"fresh" uses the fresh traces of prereg-v2 (data/traces/fresh). Only all_separate is run."""
import sys

import numpy as np
import yaml

from pwarm.agent.trace import load_traces
from pwarm.emu import EmuConfig, NullPolicy, emulate
from pwarm.emu.layouts import all_separate_layout
from pwarm.emu.workloads import load_workloads, make_arrivals
from pwarm.split import load_split, split_traces

model = sys.argv[1] if len(sys.argv) > 1 else "haiku"
with open("config/apps.yaml", encoding="utf-8") as f:
    apps = yaml.safe_load(f)
tools = sorted({t for a in apps["apps"].values() for t in a["tools"]})
layout = all_separate_layout(tools, apps["server_memory_mb"])
which = sys.argv[2] if len(sys.argv) > 2 else "all"
traces = [t for t in load_traces("data/traces/fresh" if which == "fresh" else "data/traces/main")
          if model in t.model_id]
if which == "test":
    traces = split_traces(traces, load_split())[1]
cfg = load_workloads()
seeds = range(cfg["seeds"]["first"], cfg["seeds"]["last"] + 1)
print(f"emulated, all_separate only; {len(traces)} {model} traces ({which}); {len(list(seeds))} seeds")
print(f"{'workload':8s} {'cold_ms':>7s} {'keep_s':>6s} {'cold share':>10s} {'min':>6s} {'max':>6s}")
for name, spec in cfg["workloads"].items():
    for cold in (100, 300, 1000, 3000):
        for keep in (60, 300, 900):
            shares = []
            for s in seeds:
                arr = make_arrivals(traces, spec, cfg["tasks_per_replication"], s)
                r = emulate(arr, layout, NullPolicy(), EmuConfig.from_constants(cold, keep))
                shares.append(sum(c.kind == "cold" for c in r.calls) / len(r.calls))
            print(f"{name:8s} {cold:7d} {keep:6d} {np.mean(shares):10.3f} "
                  f"{min(shares):6.3f} {max(shares):6.3f}")
