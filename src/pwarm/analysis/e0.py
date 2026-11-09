"""E0: does the Actor follow the plan, and is there time to prewarm? (SPEC 2.5, section 3)

    python -m pwarm.analysis.e0 data/traces/pilot --label "Pilot (not for results)" \
        --note "..." --out reports/e0_pilot.md

Analysis of recorded agent traces only. No emulator is involved, and no policy.

Matching rules (all by tool name, within the call's own Planner iteration):
- coverage (headline, SPEC wording): a call is covered if its tool is anywhere in the plan.
- coverage_multiset (drift diagnostic): each planned entry can cover only one call, in call
  order, the same rule plan_score uses for drift. Repeated or extra calls are not covered.
- recall: share of planned tools that were executed, by name (set) and by entry (multiset).
- first_tool_match: the task's first executed tool equals the first tool of its first plan.

Lead times, in ms, per tool call:
- lead_plan: call time minus the time the plan of the call's iteration was ready.
- lead_prev: call time minus the end of the previous step, as SPEC defines it. The Actor issues
  a call the instant its LLM call returns, so this is about 0 by construction.
- lead_llm: call time minus the start of the Actor LLM call that issued it. ADDED AFTER SEEING
  THE PILOT (docs/decisions.md): it is the window a prewarm started at the Actor's LLM_START has.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import yaml

from pwarm.agent.trace import TaskTrace, load_traces
from pwarm.analysis.stats import N_RESAMPLES, ratio_ci

EPS = 1e-9
CONSTANTS = Path(__file__).resolve().parents[3] / "config" / "constants.yaml"
HEADLINE_STRONG, HEADLINE_WEAK = 0.80, 0.60  # SPEC section 3, unchanged
LEADS = ("lead_plan", "lead_prev", "lead_llm")


@dataclass(frozen=True)
class CallLead:
    lead_plan: float | None
    lead_prev: float
    lead_llm: float | None


@dataclass(frozen=True)
class TraceMetrics:
    cluster: str   # the task, without the repetition suffix
    app: str
    model: str
    completed: bool
    n_calls: int
    cov_set: int
    cov_multi: int
    rec_set: tuple[int, int]    # (planned tools executed, planned tools)
    rec_multi: tuple[int, int]  # (planned entries matched, planned entries)
    first: tuple[int, int]      # (match, 1) or (0, 0) when undefined
    leads: tuple[CallLead, ...]


def cluster_of(task_id: str) -> str:
    return task_id.rsplit(".r", 1)[0]


def call_lead(trace: TaskTrace, call, plan) -> CallLead:
    ended = [s.t_end_ms for s in trace.steps if s is not call and s.t_end_ms <= call.t_start_ms + EPS]
    llm = [s for s in trace.steps if s.kind == "llm" and s.role == "actor"
           and s.t_end_ms <= call.t_start_ms + EPS]
    return CallLead(
        call.t_start_ms - plan.t_ready_ms if plan else None,
        call.t_start_ms - max(ended) if ended else call.t_start_ms,
        call.t_start_ms - max(llm, key=lambda s: s.t_start_ms).t_start_ms if llm else None)


def trace_metrics(trace: TaskTrace) -> TraceMetrics:
    plans = {p.iteration: p for p in trace.plans}
    calls = sorted((s for s in trace.steps if s.kind == "tool"),
                   key=lambda s: (s.t_start_ms, s.tool))
    remaining = {k: list(p.tools) for k, p in plans.items()}
    executed = defaultdict(list)
    cov_set = cov_multi = 0
    for c in calls:
        executed[c.iteration].append(c.tool)
        plan = plans.get(c.iteration)
        cov_set += bool(plan and c.tool in plan.tools)
        rem = remaining.get(c.iteration)
        if rem is not None and c.tool in rem:
            rem.remove(c.tool)
            cov_multi += 1
    rec_set, rec_multi = [0, 0], [0, 0]
    for k, p in plans.items():
        planned, done = Counter(p.tools), Counter(executed.get(k, []))
        rec_set[0] += sum(1 for t in planned if done[t] > 0)
        rec_set[1] += len(planned)
        rec_multi[0] += sum(min(n, done[t]) for t, n in planned.items())
        rec_multi[1] += sum(planned.values())
    first = (0, 0)
    if calls and plans and plans[min(plans)].tools:
        first = (int(calls[0].tool == plans[min(plans)].tools[0]), 1)
    leads = tuple(call_lead(trace, c, plans.get(c.iteration)) for c in calls)
    return TraceMetrics(cluster_of(trace.task_id), trace.app, trace.model_id, trace.completed,
                        len(calls), cov_set, cov_multi, tuple(rec_set), tuple(rec_multi), first,
                        leads)


# --- aggregation over clusters (tasks) ---

def per_cluster(metrics: list[TraceMetrics], num_den) -> tuple[np.ndarray, np.ndarray]:
    """Sum (numerator, denominator) per task, so a task's repetitions stay together."""
    sums = defaultdict(lambda: [0, 0])
    for m in sorted(metrics, key=lambda m: m.cluster):
        n, d = num_den(m)
        sums[m.cluster][0] += n
        sums[m.cluster][1] += d
    rows = [sums[k] for k in sorted(sums)]
    return np.array([r[0] for r in rows]), np.array([r[1] for r in rows])


def share_above(variant: str, threshold: float):
    def f(m):
        vals = [getattr(c, variant) for c in m.leads if getattr(c, variant) is not None]
        return sum(v > threshold for v in vals), len(vals)
    return f


ADHERENCE = (
    ("coverage (set membership, headline)", lambda m: (m.cov_set, m.n_calls)),
    ("coverage (multiset, drift diagnostic)", lambda m: (m.cov_multi, m.n_calls)),
    ("recall (set)", lambda m: m.rec_set),
    ("recall (multiset, drift diagnostic)", lambda m: m.rec_multi),
    ("first_tool_match", lambda m: m.first),
)


def fmt_ci(num, den, seed, n_resamples) -> str:
    point, lo, hi = ratio_ci(num, den, n_resamples, seed)
    return "n/a" if np.isnan(point) else f"{point:.3f} [{lo:.3f}, {hi:.3f}]"


def adherence_table(metrics, seed, n_resamples) -> list[str]:
    out = ["| Metric | Value [95% CI] | Tasks | Denominator (calls, planned entries or tasks) |",
           "| --- | --- | --- | --- |"]
    for name, f in ADHERENCE:
        num, den = per_cluster(metrics, f)
        out.append(f"| {name} | {fmt_ci(num, den, seed, n_resamples)} | {int((den > 0).sum())} "
                   f"| {int(den.sum())} |")
    return out


def lead_values(metrics, variant) -> np.ndarray:
    return np.array([v for m in metrics for c in m.leads
                     if (v := getattr(c, variant)) is not None])


def grid_thresholds() -> list[float]:
    rows = yaml.safe_load(CONSTANTS.read_text(encoding="utf-8"))["constants"]
    return sorted(float(v) for v in rows["cold_start_ms"]["range"])


def median_threshold(grid) -> float:
    return float(np.median(grid))


def lead_table(metrics, grid, seed, n_resamples) -> list[str]:
    med = median_threshold(grid)
    cols = sorted(set(grid) | {med})
    head = [f"share > {g:g} ms" + (" (median of grid)" if g == med else "") for g in cols]
    out = ["| Lead time | Calls | Median ms | p10 ms | p90 ms | " + " | ".join(head) + " |",
           "| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in cols) + " |"]
    for v in LEADS:
        vals = lead_values(metrics, v)
        if len(vals) == 0:
            continue
        p10, p50, p90 = np.percentile(vals, [10, 50, 90], method="linear")
        cells = [fmt_ci(*per_cluster(metrics, share_above(v, g)), seed, n_resamples)
                 for g in cols]
        out.append(f"| {v} | {len(vals)} | {p50:.1f} | {p10:.1f} | {p90:.1f} | "
                   + " | ".join(cells) + " |")
    return out


def group_table(metrics, key, seed, n_resamples) -> list[str]:
    out = [(f"| {key} | Traces | Calls | Coverage (set) | Coverage (multiset) | Recall (set) "
           "| Recall (multiset) | first_tool_match |"), "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for g in sorted({getattr(m, key) for m in metrics}):
        sub = [m for m in metrics if getattr(m, key) == g]
        cells = [fmt_ci(*per_cluster(sub, f), seed, n_resamples) for _, f in ADHERENCE]
        out.append(f"| {g} | {len(sub)} | {sum(m.n_calls for m in sub)} | " + " | ".join(cells) + " |")
    return out


def task_table(metrics) -> list[str]:
    out = ["| Task | Traces | Calls | Coverage (set) | Coverage (multiset) | Recall (set) |",
           "| --- | --- | --- | --- | --- | --- |"]

    def ratio(sub, f):
        n, d = (sum(x) for x in zip(*(f(m) for m in sub), strict=True))
        return "n/a" if d == 0 else f"{n / d:.3f}"

    for c in sorted({m.cluster for m in metrics}):
        sub = [m for m in metrics if m.cluster == c]
        out.append(f"| {c} | {len(sub)} | {sum(m.n_calls for m in sub)} | "
                   f"{ratio(sub, ADHERENCE[0][1])} | {ratio(sub, ADHERENCE[1][1])} | "
                   f"{ratio(sub, ADHERENCE[2][1])} |")
    return out


# --- reading (numbers are filled in by the script; thresholds are SPEC's) ---

def coverage_reading(c: float) -> str:
    if c >= HEADLINE_STRONG:
        return "at least 0.80: the plan is a strong signal."
    if c >= HEADLINE_WEAK:
        return ("between 0.60 and 0.80: drift handling matters, so ablation A3 and the "
                "`plan_score` vs `plan_all` comparison become the key results.")
    return ("under 0.60: the plan is a weak signal. We run E1 and E2 anyway and report "
            "honestly.")


def reading(metrics, grid) -> list[str]:
    calls = sum(m.n_calls for m in metrics)
    cov_set = sum(m.cov_set for m in metrics) / calls
    n_multi = sum(m.cov_multi for m in metrics)
    cov_multi = n_multi / calls
    med = median_threshold(grid)
    shares = {}
    for v in LEADS:
        n, d = (sum(x) for x in zip(*(share_above(v, med)(m) for m in metrics), strict=True))
        shares[v] = n / d if d else float("nan")
    lines = [
        (f"- **Plan adherence (headline).** Coverage by set membership is {cov_set:.3f}, which is "
        f"{coverage_reading(cov_set)}"),
        (f"- **Drift diagnostic.** Coverage by multiset matching is {cov_multi:.3f} (set "
        f"membership: {cov_set:.3f}); {calls - n_multi} of {calls} calls "
        "are repeats of a planned tool beyond the planned count, or calls to an unplanned tool. "
        "`plan_score` treats exactly these as drift. A gap between the two coverage numbers "
        "means the Actor repeats tools more often than the plan lists."),
        f"- **Time to prewarm.** The share of calls whose `lead_llm` (call time minus the start "
        f"of the Actor LLM call that issued it) exceeds {med:g} ms, the median of the "
        f"cold-start grid, is {shares['lead_llm']:.3f}. "
        + ("This is at least 50%, so a prewarm started when the Actor's LLM call starts has "
           "time to hide a cold start of that length for most calls."
           if shares["lead_llm"] >= 0.5 else
           "This is under 50%: prewarming cannot hide most cold starts of that length. "
           "Tell the mentor."),
        (f"- **`lead_prev` as SPEC defines it** (call time minus the end of the previous step) "
        f"gives a share of {shares['lead_prev']:.3f} above {med:g} ms. It is about 0 by "
        "construction: the Actor issues a call the instant its LLM call returns, so the previous "
        "step ends right before the call. No prewarm can use that window, so the 50% test is "
        "applied to `lead_llm` instead (see `docs/decisions.md`). `lead_plan` (call time minus "
        f"plan-ready time) has a share of {shares['lead_plan']:.3f} above {med:g} ms."),
    ]
    return lines


def build_report(traces: list[TaskTrace], label: str, note: str, seed: int = 0,
                 n_resamples: int = N_RESAMPLES) -> str:
    metrics = [trace_metrics(t) for t in traces]
    grid = grid_thresholds()
    models = sorted({t.model_id for t in traces})
    out = [f"# E0: plan adherence and lead times ({label})", "",
           f"**{note}**", "",
           ("Analysis of recorded agent traces (real LLM calls, real calls to local MCP servers). "
           "No emulator is used. Tool timings are local runs, not Lambda; the papers and the "
           "log the tools read are synthetic. The Actor treats the plan as guidance, not a "
           "rule; plan adherence here describes that prompt design. Generated by "
           "`python -m pwarm.analysis.e0`; every number is computed from the traces."), "",
           "## Corpus", "", "| Item | Value |", "| --- | --- |",
           f"| Models | {', '.join(models)} |", f"| Traces | {len(traces)} |",
           f"| Completed | {sum(t.completed for t in traces)} |",
           f"| Tasks (clusters for the bootstrap) | {len({m.cluster for m in metrics})} |",
           f"| Tool calls | {sum(m.n_calls for m in metrics)} |",
           (f"| Bootstrap | {n_resamples} resamples of tasks, percentile 95% interval, "
           f"seed {seed} |"), "",
           "## Reading", ""] + reading(metrics, grid) + [
           "", "## Plan adherence, all traces", ""] + adherence_table(metrics, seed, n_resamples)
    out += ["", "## Plan adherence by app", ""] + group_table(metrics, "app", seed, n_resamples)
    if len(models) > 1:
        out += ["", "## Plan adherence by model", ""] + group_table(metrics, "model", seed,
                                                                  n_resamples)
    out += ["", "## Plan adherence by task (pooled over repetitions)", ""] + task_table(metrics)
    out += ["", "## Lead times against the cold-start grid", "",
            ("Share of tool calls whose lead time exceeds each value, with a 95% interval over "
            "tasks. A prewarm can hide a cold start of at most the lead time it has. Medians "
            "and percentiles are pooled over calls, without an interval."), ""]
    out += lead_table(metrics, grid, seed, n_resamples)
    out += ["", ("Definitions: `lead_plan` is the call time minus the plan-ready time of the "
            "call's iteration. `lead_prev` is the call time minus the end of the previous step "
            "(SPEC 2.5). `lead_llm` is the call time minus the start of the Actor LLM call "
            "that issued it (added after seeing the pilot; see `docs/decisions.md`)."), ""]
    return "\n".join(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--label", required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(build_report(load_traces(a.folder), a.label, a.note, a.seed),
                     encoding="utf-8", newline="\n")
