"""E1 runner (PREREG.md section 8). Every number it produces is emulated.

    python -m pwarm.experiments.e1_run --synthetic --out runs/e1_synthetic      # safe, fake traces
    python -m pwarm.experiments.e1_run --real --out runs/e1                      # needs Harsh's go

One chunk = (side, workload, seed): the arrivals are drawn once and every policy and cell replays
the same arrivals (paired). Sides: `main` (fit on train, replay test), `swapped` (fit on test,
replay train; secondary), `sonnet` (Sonnet traces, headline cell only; secondary). Haiku traces are
primary (P4), each side fitted on its own model's fit traces. The real mode refuses to run unless the
frozen inputs match PREREG.md (tag prereg-v1 exists, split hash equal, configs unchanged).
"""
import argparse
import dataclasses
import hashlib
import json
import platform
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from pwarm.agent.trace import TaskTrace, load_traces
from pwarm.analysis.e0 import cluster_of
from pwarm.emu import EmuConfig, emulate, p95_ms, result_to_json
from pwarm.emu.workloads import load_workloads, make_arrivals
from pwarm.policies.registry import POLICY_NAMES, V2_POLICY_NAMES, build_policy, load_params
from pwarm.split import file_sha256, load_split, split_traces

ROOT = Path(__file__).resolve().parents[3]
HEADLINE = (300.0, 300.0)
SENS_POLICIES = ("all_separate", "plan_all", "plan_score", "all_merged", "history_only")
SENS_POLICIES_V2 = (*SENS_POLICIES, "plan_width", "keep_warm")
FRESH_TRACES = ROOT / "data" / "traces" / "fresh"
FRESH_TASKS = ROOT / "config" / "fresh_tasks.yaml"
VARIANTS = {"base": {}, "warm5": {"warm_overhead_ms": 5.0}, "warm20": {"warm_overhead_ms": 20.0},
            "ping1": {"ping_handler_ms": 1.0}, "ping10": {"ping_handler_ms": 10.0}}
FROZEN_FILES = ("PREREG.md", "config/constants.yaml", "config/policies.yaml",
                "config/workloads.yaml", "config/apps.yaml", "data/splits.json")
# prereg-v2 also freezes the policy and emulator code and the runner and statistics (v1 froze
# only data and config); a later change to any of them stops a real fresh run until it is logged
V2_FROZEN_FILES = ("PREREG_v2.md", "config/fresh_tasks.yaml", *FROZEN_FILES, "src/pwarm/policies",
                   "src/pwarm/emu", "src/pwarm/experiments/e1_run.py",
                   "src/pwarm/experiments/e1_analysis.py")


@dataclass(frozen=True)
class Side:
    name: str
    fit: tuple[TaskTrace, ...]     # the policies are fitted on these only
    replay: tuple[TaskTrace, ...]  # the arrivals draw from these


@dataclass(frozen=True)
class Design:
    sides: dict
    workloads: dict
    n_tasks: int
    seeds: tuple
    colds: tuple
    keeps: tuple
    policies: tuple
    mem: dict
    app_tools: dict
    tools: tuple
    params: dict
    sens_policies: tuple = SENS_POLICIES
    version: str = "v1"


def build_sides(traces: list[TaskTrace], split: dict) -> dict:
    """Haiku main and swapped, Sonnet main. A side's fit and replay tasks never overlap."""
    out = {}
    for model, label in (("haiku", "main"), ("sonnet", "sonnet")):
        train, test = split_traces([t for t in traces if model in t.model_id], split)
        out[label] = Side(label, tuple(train), tuple(test))
        if model == "haiku":
            out["swapped"] = Side("swapped", tuple(test), tuple(train))
    return out


def build_fresh_sides(v1_traces: list[TaskTrace], fresh_traces: list[TaskTrace]) -> dict:
    """prereg-v2: fit on every v1 task, replay only the fresh tasks. No swapped side (it would use
    the fresh tasks a second time). Haiku is primary (main); Sonnet is the secondary run."""
    out = {}
    for model, label in (("haiku", "main"), ("sonnet", "sonnet")):
        fit = tuple(t for t in v1_traces if model in t.model_id)
        replay = tuple(t for t in fresh_traces if model in t.model_id)
        if replay:
            out[label] = Side(label, fit, replay)
    return out


def cells_for(side: str, d: Design) -> list[tuple]:
    """(policy, cold_ms, keep_s, variant) runs of one chunk."""
    if side == "sonnet":  # secondary robustness run: headline cell only
        return [(p, *HEADLINE, "base") for p in d.policies]
    out = [(p, c, k, "base") for c in d.colds for k in d.keeps for p in d.policies]
    if side == "main":  # sensitivity table at the headline cell (PREREG section 6)
        out += [(p, *HEADLINE, v) for v in VARIANTS if v != "base" for p in d.sens_policies
                if p in d.policies]
    return out


def chunks_for(d: Design) -> list[tuple]:
    return [(s, w, seed) for s in d.sides for w in d.workloads for seed in d.seeds]


_DESIGN: Design | None = None


def _init(design: Design) -> None:
    global _DESIGN
    _DESIGN = design


def run_chunk(chunk: tuple, d: Design | None = None) -> tuple[list[dict], dict]:
    """All runs of one (side, workload, seed). Returns run records and, for the main side at the
    headline cell, the per-call latencies and the replay-pool index of each call."""
    d = d or _DESIGN
    side_name, workload, seed = chunk
    side = d.sides[side_name]
    pool = list(side.replay)
    pool_index = {t.task_id: i for i, t in enumerate(pool)}
    arrivals = make_arrivals(pool, d.workloads[workload], d.n_tasks, seed)
    arrival_pool = [pool_index[a.trace.task_id] for a in arrivals]
    # one hash of the arrivals (which trace, when) so the report can prove every policy saw the same ones
    arrivals_hash = hashlib.sha256(
        "|".join(f"{a.trace.task_id}@{a.arrival_ms!r}" for a in arrivals).encode("utf-8")).hexdigest()
    records, calls = [], {}
    for policy_name, cold, keep, variant in cells_for(side_name, d):
        policy = build_policy(policy_name, d.mem, d.app_tools, keep, d.params)
        layout = policy.layout(list(d.tools), list(side.fit))
        cfg = dataclasses.replace(EmuConfig.from_constants(cold, keep), **VARIANTS[variant])
        res = emulate(arrivals, layout, policy, cfg)
        n_calls = len(res.calls)
        records.append({
            "side": side_name, "workload": workload, "policy": policy_name, "cold_ms": cold,
            "keep_s": keep, "variant": variant, "seed": seed,
            "p95_ms": p95_ms(res) if n_calls else float("nan"), "n_calls": n_calls,
            "n_cold_calls": sum(c.kind == "cold" for c in res.calls),
            "prewarms": res.prewarm_count, "cold_starts": res.cold_start_count,
            "mcp_usd": res.mcp_cost_usd, "actor_usd": res.actor_cost_usd,
            "total_usd": res.total_cost_usd,  # None for the oracle: its cost is never reported
            "arrivals_hash": arrivals_hash,
            "hash": hashlib.sha256(result_to_json(res).encode("utf-8")).hexdigest()})
        if side_name == "main" and (cold, keep) == HEADLINE and variant == "base":
            calls[(workload, policy_name, seed)] = (
                np.array([c.latency_ms for c in res.calls]),
                np.array([arrival_pool[int(c.task_id[4:])] for c in res.calls], dtype=np.int16))
    return records, calls


def run_design(d: Design, workers: int = 1) -> tuple[list[dict], dict]:
    chunks = chunks_for(d)
    if workers <= 1:
        parts = [run_chunk(c, d) for c in chunks]
    else:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(d,)) as ex:
            parts = list(ex.map(run_chunk, chunks, chunksize=1))
    records = sorted((r for rs, _ in parts for r in rs), key=lambda r: (
        r["side"], r["workload"], r["policy"], r["cold_ms"], r["keep_s"], r["variant"], r["seed"]))
    calls = {k: v for _, c in parts for k, v in c.items()}
    return records, calls


def results_hash(records: list[dict]) -> str:
    """One hash over every run's hash: a rerun must give the same value."""
    lines = [f"{r['side']}|{r['workload']}|{r['policy']}|{r['cold_ms']}|{r['keep_s']}|"
             f"{r['variant']}|{r['seed']}|{r['hash']}" for r in records]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def overlapping_calls(trace: TaskTrace) -> tuple[int, int]:
    """(tool calls that start while another tool call of the same trace is running, tool calls).
    The same definition as `pwarm.agent.data_card.overlapping_tool_calls`."""
    tools = [s for s in trace.steps if s.kind == "tool"]
    n = sum(any(o is not s and o.t_start_ms <= s.t_start_ms < o.t_end_ms for o in tools)
            for s in tools)
    return n, len(tools)


def pool_parallel(d: Design) -> list[list[int]]:
    """[overlapping calls, tool calls] of each replay-pool trace on the main side (the report shows
    each task's parallel share beside its per-task effect, PREREG_v2.md section 9)."""
    return [list(overlapping_calls(t)) for t in d.sides["main"].replay]


def pool_clusters(d: Design) -> list[str]:
    """Task (cluster) of each replay-pool index on the main side, and the order used in tables."""
    return [cluster_of(t.task_id) for t in d.sides["main"].replay]


# ---------- frozen inputs ----------

def prereg_split_hash(text: str) -> str:
    for line in text.splitlines():
        if "SHA-256" in line:
            m = re.search(r"[0-9a-f]{64}", line)
            if m:
                return m.group(0)
    raise ValueError("no split hash found in PREREG.md")


def check_frozen_inputs() -> dict:
    """Real mode only: the tag prereg-v1 exists and the frozen inputs are what PREREG.md names."""
    tag = subprocess.run(["git", "rev-parse", "--verify", "-q", "prereg-v1^{commit}"], cwd=ROOT,
                         capture_output=True, text=True, check=False)
    if tag.returncode != 0:
        raise RuntimeError("tag prereg-v1 does not exist: E1 must not run on real traces before it")
    want = prereg_split_hash((ROOT / "PREREG.md").read_text(encoding="utf-8"))
    if file_sha256(ROOT / "data" / "splits.json") != want:
        raise RuntimeError("data/splits.json does not match the hash in PREREG.md")
    changed = subprocess.run(["git", "diff", "--name-only", "prereg-v1", "--", *FROZEN_FILES],
                             cwd=ROOT, capture_output=True, text=True, check=False).stdout.split()
    if changed:
        raise RuntimeError(f"frozen files changed since prereg-v1: {changed}")
    return {"prereg_commit": tag.stdout.strip()}


def fresh_traces_hash(folder: Path = FRESH_TRACES) -> str:
    """One hash of the fresh trace files: SHA-256 of the sorted 'name:sha256' lines (each file's
    bytes taken with LF line endings)."""
    # line endings are normalised first: git checks the files out with CRLF on some machines
    crlf, lf = b"\r\n", b"\n"
    lines = [f"{f.name}:{hashlib.sha256(f.read_bytes().replace(crlf, lf)).hexdigest()}"
             for f in sorted(Path(folder).glob("*.jsonl"))]
    if not lines:
        raise RuntimeError(f"no trace files in {folder}")
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def labelled_hash(text: str, label: str) -> str:
    """The 64-hex hash on the line of PREREG_v2.md that holds `label` (TODO lines have none)."""
    for line in text.splitlines():
        if label in line:
            m = re.search(r"\b[0-9a-f]{64}\b", line)
            if m:
                return m.group(0)
    raise ValueError(f"no hash recorded for '{label}' in PREREG_v2.md")


def declared_policies(text: str) -> tuple[str, ...]:
    """The policy list written in PREREG_v2.md: the backticked names on the line '**Policies (N):**'.
    N must equal the number of names."""
    for line in text.splitlines():
        m = re.search(r"\*\*Policies \((\d+)\):\*\*", line)
        if m:
            names = tuple(re.findall(r"`([a-z_]+)`", line))
            if int(m[1]) != len(names):
                raise ValueError(f"PREREG_v2.md says {m[1]} policies but names {len(names)}")
            return names
    raise ValueError("no '**Policies (N):**' line in PREREG_v2.md")


def check_frozen_inputs_v2() -> dict:
    """Real fresh mode only: the tag prereg-v2 exists, the v1 frozen files and the v2 files are
    unchanged since it, and the task-list and trace-file hashes recorded in PREREG_v2.md are the
    files on disk."""
    tag = subprocess.run(["git", "rev-parse", "--verify", "-q", "prereg-v2^{commit}"], cwd=ROOT,
                         capture_output=True, text=True, check=False)
    if tag.returncode != 0:
        raise RuntimeError("tag prereg-v2 does not exist: no policy may run on fresh traces before it")
    changed = subprocess.run(["git", "diff", "--name-only", "prereg-v2", "--", *V2_FROZEN_FILES],
                             cwd=ROOT, capture_output=True, text=True, check=False).stdout.split()
    if changed:
        raise RuntimeError(f"frozen files changed since prereg-v2: {changed}")
    text = (ROOT / "PREREG_v2.md").read_text(encoding="utf-8")
    if declared_policies(text) != V2_POLICY_NAMES:
        raise RuntimeError("the policy list in PREREG_v2.md is not the list in the registry")
    if file_sha256(FRESH_TASKS) != labelled_hash(text, "Task list SHA-256"):
        raise RuntimeError("config/fresh_tasks.yaml does not match the hash in PREREG_v2.md")
    if fresh_traces_hash() != labelled_hash(text, "Trace files SHA-256"):
        raise RuntimeError("data/traces/fresh does not match the hash in PREREG_v2.md")
    return {"prereg_v2_commit": tag.stdout.strip(), **check_frozen_inputs()}


def manifest(d: Design, records: list[dict], mode: str, extra: dict) -> dict:
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False)
    files = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in FROZEN_FILES}
    return {"label": "EMULATED", "mode": mode, "design": d.version, "git_head": head.stdout.strip() or "unknown",
            "n_runs": len(records), "results_hash": results_hash(records),
            "n_tasks": d.n_tasks, "seeds": [d.seeds[0], d.seeds[-1]], "colds": list(d.colds),
            "keeps": list(d.keeps), "policies": list(d.policies),
            "workloads": list(d.workloads), "sides": {k: [len(s.fit), len(s.replay)]
                                                      for k, s in d.sides.items()},
            "main_pool_clusters": pool_clusters(d), "main_pool_parallel": pool_parallel(d), "file_sha256": files, "python": platform.python_version(),
            "numpy": np.__version__, **extra}


def write_outputs(out: Path, d: Design, records: list[dict], calls: dict, mode: str,
                  extra: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(r, sort_keys=True) + "\n" for r in records)
    arrays = {}
    for (w, p, s), (lat, pool) in calls.items():
        arrays[f"{w}|{p}|{s}|lat"], arrays[f"{w}|{p}|{s}|pool"] = lat, pool
    np.savez_compressed(out / "calls_main.npz", **arrays)
    (out / "manifest.json").write_text(
        json.dumps(manifest(d, records, mode, extra), indent=2, sort_keys=True) + "\n",
        encoding="utf-8")


# ---------- designs ----------

def design_from(traces: list[TaskTrace], split: dict, *, seeds=range(30), n_tasks=None,
                colds=None, keeps=None, policies=POLICY_NAMES, sides=None) -> Design:
    apps = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text(encoding="utf-8"))
    consts = yaml.safe_load((ROOT / "config" / "constants.yaml").read_text(encoding="utf-8"))
    wl = load_workloads()
    app_tools = {a: s["tools"] for a, s in apps["apps"].items()}
    return Design(
        sides=sides or build_sides(traces, split), workloads=wl["workloads"],
        n_tasks=n_tasks or wl["tasks_per_replication"], seeds=tuple(seeds),
        colds=tuple(float(c) for c in (colds or consts["constants"]["cold_start_ms"]["range"])),
        keeps=tuple(float(k) for k in (keeps or consts["constants"]["keep_alive_s"]["range"])),
        policies=tuple(policies), mem=apps["server_memory_mb"], app_tools=app_tools,
        tools=tuple(sorted({t for ts in app_tools.values() for t in ts})), params=load_params())


def design_fresh(v1_traces: list[TaskTrace], fresh_traces: list[TaskTrace], *, seeds=range(30),
                 n_tasks=None, colds=None, keeps=None) -> Design:
    """The prereg-v2 design: nine policies, sides main and sonnet, seven sensitivity policies."""
    base = design_from(v1_traces, {}, seeds=seeds, n_tasks=n_tasks, colds=colds, keeps=keeps,
                       policies=V2_POLICY_NAMES,
                       sides=build_fresh_sides(v1_traces, fresh_traces))
    return dataclasses.replace(base, sens_policies=SENS_POLICIES_V2, version="v2")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--synthetic", action="store_true", help="fake traces, for testing only")
    mode.add_argument("--real", action="store_true", help="real test traces: needs Harsh's go")
    mode.add_argument("--synthetic-fresh", action="store_true",
                      help="prereg-v2 design on fake traces, for testing only")
    mode.add_argument("--real-fresh", action="store_true",
                      help="prereg-v2 design on the fresh traces: needs the tag prereg-v2")
    mode.add_argument("--hash-fresh", action="store_true",
                      help="print the hash of data/traces/fresh and stop")
    ap.add_argument("--out")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--tasks", type=int, default=None)
    args = ap.parse_args(argv)
    if args.hash_fresh:
        print(fresh_traces_hash())
        return
    if not args.out:
        sys.exit("--out is required")
    out = Path(args.out)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty: choose a new folder (results are never overwritten)")
    extra: dict = {}
    fresh = args.real_fresh or args.synthetic_fresh
    if args.real_fresh:
        extra = check_frozen_inputs_v2()  # before any trace is read
        v1 = load_traces(ROOT / "data" / "traces" / "main")
        new = load_traces(FRESH_TRACES)
        extra["fresh_traces_sha256"] = fresh_traces_hash()
    elif args.synthetic_fresh:
        from pwarm.experiments.synthetic_corpus import make_corpus, make_fresh_corpus
        v1, _ = make_corpus()
        new = make_fresh_corpus()
    elif args.real:
        extra = check_frozen_inputs()
        traces = load_traces(ROOT / "data" / "traces" / "main")
        split = load_split(ROOT / "data" / "splits.json")
    else:
        from pwarm.experiments.synthetic_corpus import make_corpus
        traces, split = make_corpus()
    if fresh:
        d = design_fresh(v1, new, seeds=range(args.seeds), n_tasks=args.tasks)
    else:
        d = design_from(traces, split, seeds=range(args.seeds), n_tasks=args.tasks)
    records, calls = run_design(d, args.workers)
    mode_name = {True: "real", False: "synthetic"}[args.real or args.real_fresh]
    write_outputs(out, d, records, calls, mode_name, extra)
    if fresh:  # the cause breakdown of PREREG_v2 section 8, with every replay checked
        from pwarm.experiments.exploratory_causes import run_causes_v2
        (out / "causes.json").write_text(
            json.dumps(run_causes_v2(d, records), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(records)} runs (EMULATED); results hash "
          f"{results_hash(records)}; wrote {out}")


if __name__ == "__main__":
    main()
