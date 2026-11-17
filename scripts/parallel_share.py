"""Share of tool calls that start while another tool call of the same task is running.

    python scripts/parallel_share.py data/traces/main [data/traces/fresh ...]

Counts only (no policy, no emulator). Same definition as the data card (`overlapping_tool_calls`),
reported per model and in all. Used for PREREG_v2 section 11."""
import sys
from pathlib import Path

from pwarm.agent.data_card import load_traces, overlapping_tool_calls

for folder in sys.argv[1:]:
    traces = load_traces(Path(folder))
    print(folder)
    for model in sorted({t["model_id"] for t in traces}) + ["all"]:
        ts = [t for t in traces if model in (t["model_id"], "all")]
        calls = sum(s["kind"] == "tool" for t in ts for s in t["steps"])
        par = sum(overlapping_tool_calls(t) for t in ts)
        print(f"  {model:20s} traces {len(ts):4d}  tool calls {calls:4d}  overlapping {par:4d}  "
              f"share {par / calls * 100:5.1f}%")
