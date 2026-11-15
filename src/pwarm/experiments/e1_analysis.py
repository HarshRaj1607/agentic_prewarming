"""E1 statistics exactly as PREREG.md (prereg-v1) section 9 fixes them. Emulated results only.

Inputs are run records (one dict per run, see e1_run.py). Nothing here runs the emulator.
- Paired seed bootstrap: per seed d = p95(A) - p95(B); 10,000 resamples over seeds, seed 0.
- Win: CI of d entirely below 0, relative reduction at least 5%, and A passes the cost guardrail
  (mean total cost at most 1.10 x all_separate's in the same cell). Oracle cost is never used.
- Task-level cluster bootstrap (sensitivity only): resample the replay tasks, pool the calls.
"""
from collections import defaultdict

import numpy as np
from numpy.random import PCG64, Generator

N_RESAMPLES = 10_000
MIN_REDUCTION = 0.05
GUARDRAIL = 1.10
MIN_COLD_SHARE = 0.05
HEADLINE = (300.0, 300.0)
PRIMARY = (("plan_all", "all_separate"), ("plan_score", "all_merged"),
           ("plan_score", "plan_all"), ("plan_score", "history_only"))
HYPOTHESES = {"H1": ("plan_all vs all_separate",), "H2": ("plan_score vs all_merged",),
              "H3": ("plan_score vs plan_all", "plan_score vs history_only")}
# prereg-v2: H4 and H5 are new; R1 to R3 replicate H1 to H3 on the fresh tasks (same rules)
PRIMARY_V2 = (*PRIMARY, ("plan_width", "plan_all"), ("plan_width", "keep_warm"))
HYPOTHESES_V2 = {"H4": ("plan_width vs plan_all",), "H5": ("plan_width vs keep_warm",),
                 "R1": HYPOTHESES["H1"], "R2": HYPOTHESES["H2"], "R3": HYPOTHESES["H3"]}


def resamples(n: int, seed: int = 0, n_resamples: int = N_RESAMPLES) -> np.ndarray:
    return Generator(PCG64(seed)).integers(0, n, size=(n_resamples, n))


def ci(values: np.ndarray, level: float = 0.95) -> tuple[float, float]:
    a = (1 - level) / 2 * 100
    lo, hi = np.nanpercentile(values, [a, 100 - a])
    return float(lo), float(hi)


# ---------- records -> per-seed arrays ----------

def index_records(records: list[dict]) -> dict:
    """{(side, workload, policy, cold, keep, variant): {seed: record}}"""
    out: dict = defaultdict(dict)
    for r in records:
        out[(r["side"], r["workload"], r["policy"], r["cold_ms"], r["keep_s"], r["variant"])][
            r["seed"]] = r
    return out


def per_seed(idx: dict, key: tuple, field: str) -> np.ndarray:
    runs = idx[key]
    return np.array([runs[s][field] for s in sorted(runs)], dtype=float)


def p95_summary(idx: dict, key: tuple) -> tuple[float, float, float]:
    """Mean over seeds with a 95% bootstrap CI (PREREG section 3)."""
    x = per_seed(idx, key, "p95_ms")
    lo, hi = ci(x[resamples(len(x))].mean(axis=1))
    return float(x.mean()), lo, hi


# ---------- one paired comparison in one cell ----------

def compare(idx: dict, side: str, workload: str, cold: float, keep: float, a: str, b: str,
            variant: str = "base") -> dict:
    """A versus B in one cell: paired difference, relative reduction, guardrail, classification."""
    def key(p):
        return (side, workload, p, cold, keep, variant)

    pa, pb = per_seed(idx, key(a), "p95_ms"), per_seed(idx, key(b), "p95_ms")
    if len(pa) != len(pb):
        raise ValueError("A and B have different seeds")
    n = len(pa)
    rs = resamples(n)
    d = pa - pb
    d_res = d[rs].mean(axis=1)
    b_res = pb[rs].mean(axis=1)
    rel = -d.mean() / pb.mean()
    rel_lo, rel_hi = ci(-d_res / b_res)
    d_lo, d_hi = ci(d_res)
    out = {"a": a, "b": b, "workload": workload, "cold_ms": cold, "keep_s": keep, "n_seeds": n,
           "mean_a": float(pa.mean()), "mean_b": float(pb.mean()), "mean_d": float(d.mean()),
           "d_lo": d_lo, "d_hi": d_hi, "rel_reduction": float(rel), "rel_lo": rel_lo,
           "rel_hi": rel_hi}
    out.update(cost_check(idx, key(a), key("all_separate"), rs))
    out["win"] = bool(d_hi < 0 and rel >= MIN_REDUCTION and out["guardrail_ok"])
    out["win_ignoring_guardrail"] = bool(d_hi < 0 and rel >= MIN_REDUCTION)
    out["loss"] = bool(d_lo > 0 and -rel >= MIN_REDUCTION)
    # H2 "matches": the upper end of the CI of the relative difference is below +5%
    out["non_inferior"] = bool(-rel_lo < MIN_REDUCTION)
    ca = idx[key(a)]
    cb = idx[key(b)]
    out["cost_a"] = _mean_or_none(ca, "total_usd")
    out["cost_b"] = _mean_or_none(cb, "total_usd")
    out["cheaper_or_equal"] = (out["cost_a"] is not None and out["cost_b"] is not None
                               and out["cost_a"] <= out["cost_b"])
    out["status"] = ("win" if out["win"] else "loss" if out["loss"]
                     else "win_but_guardrail" if out["win_ignoring_guardrail"] else "none")
    return out


def _mean_or_none(runs: dict, field: str):
    vals = [r[field] for r in runs.values()]
    return None if any(v is None for v in vals) else float(np.mean(vals))


def cost_check(idx: dict, key_a: tuple, key_base: tuple, rs: np.ndarray) -> dict:
    """Guardrail on total cost (P1, P6: point estimate of the mean ratio at most 1.10), with the MCP-only
    ratio beside it and bootstrap CIs of both ratios. Policies without a cost (oracle) give None."""
    out = {"guardrail_ok": False, "total_ratio": None, "total_lo": None, "total_hi": None,
           "mcp_ratio": None, "mcp_lo": None, "mcp_hi": None}
    if any(r["total_usd"] is None for r in idx[key_a].values()):
        return out
    for tag, field in (("total", "total_usd"), ("mcp", "mcp_usd")):
        ca, cb = per_seed(idx, key_a, field), per_seed(idx, key_base, field)
        ratio = ca.mean() / cb.mean()
        lo, hi = ci(ca[rs].mean(axis=1) / cb[rs].mean(axis=1))
        out[f"{tag}_ratio"], out[f"{tag}_lo"], out[f"{tag}_hi"] = float(ratio), lo, hi
    out["guardrail_ok"] = bool(out["total_ratio"] <= GUARDRAIL)
    return out


# ---------- baseline cold share and verdicts ----------

def cold_share(idx: dict, side: str, workload: str, cold=HEADLINE[0], keep=HEADLINE[1]) -> float:
    """Mean over seeds of (cold calls / calls) under all_separate (PREREG section 7, P9)."""
    key = (side, workload, "all_separate", cold, keep, "base")
    return float(np.mean([r["n_cold_calls"] / r["n_calls"] for r in idx[key].values()]))


def hypothesis_at(idx: dict, side: str, workload: str, h: str) -> dict:
    """Is hypothesis h supported at this workload's headline cell?"""
    c, k = HEADLINE
    h = {"R1": "H1", "R2": "H2", "R3": "H3"}.get(h, h)
    if h == "H4" or h == "H5":
        other = "plan_all" if h == "H4" else "keep_warm"
        x = compare(idx, side, workload, c, k, "plan_width", other)
        return {"supported": x["win"], "comparisons": [x]}
    if h == "H1":
        cmp = [compare(idx, side, workload, c, k, "plan_all", "all_separate")]
        return {"supported": cmp[0]["win"], "comparisons": cmp}
    if h == "H2":
        cmp = [compare(idx, side, workload, c, k, "plan_score", "all_merged")]
        x = cmp[0]
        # PREREG section 9: "matches" = non-inferior and mean total cost no higher than all_merged's
        return {"supported": bool(x["win"] or (x["non_inferior"] and x["cheaper_or_equal"])),
                "comparisons": cmp}
    cmp = [compare(idx, side, workload, c, k, "plan_score", "plan_all"),
           compare(idx, side, workload, c, k, "plan_score", "history_only")]
    return {"supported": bool(all(x["win"] for x in cmp)), "comparisons": cmp}


def verdicts(idx: dict, side: str, workloads: list[str], hypotheses: dict = HYPOTHESES) -> dict:
    """PREREG section 9: only workloads with baseline cold share >= 5% at the headline cell count;
    supported if it holds in at least 2 counted workloads; 'not testable' if fewer than 2 count."""
    counted = {w: cold_share(idx, side, w) >= MIN_COLD_SHARE for w in workloads}
    out = {"counted": counted, "cold_share": {w: cold_share(idx, side, w) for w in workloads}}
    for h in hypotheses:
        per_w = {w: hypothesis_at(idx, side, w, h) for w in workloads}
        n_counted = sum(counted.values())
        n_supported = sum(per_w[w]["supported"] for w in workloads if counted[w])
        status = ("not testable" if n_counted < 2
                  else "supported" if n_supported >= 2 else "not supported")
        out[h] = {"status": status, "n_counted": n_counted, "n_supported": n_supported,
                  "per_workload": per_w}
    return out


def cell_map(idx: dict, side: str, workload: str, a: str, b: str, colds, keeps) -> dict:
    """Every cell of the grid for one comparison: the 'map of where the effect holds'."""
    return {(c, k): compare(idx, side, workload, c, k, a, b) for c in colds for k in keeps}


# ---------- task-level cluster bootstrap (sensitivity) ----------

def weighted_p95(sorted_lat: np.ndarray, cum_w: np.ndarray, q: float = 95.0) -> float:
    """Linear-interpolation percentile of a sample where call i is repeated w_i times. Equal to
    np.percentile(np.repeat(lat, w), q) without building the repeated array. cum_w is the
    cumulative weight of the sorted latencies."""
    total = int(cum_w[-1])
    if total == 0:
        return float("nan")
    h = q / 100.0 * (total - 1)
    k = int(np.floor(h))
    x_k = sorted_lat[np.searchsorted(cum_w, k + 1)]
    x_k1 = sorted_lat[np.searchsorted(cum_w, min(k + 2, total))]
    return float(x_k + (h - k) * (x_k1 - x_k))


def task_resamples(n_tasks: int, seed: int = 0, n_resamples: int = N_RESAMPLES) -> np.ndarray:
    """(n_resamples, n_tasks) counts: how many times each task is drawn. Same for every policy."""
    draws = Generator(PCG64(seed)).integers(0, n_tasks, size=(n_resamples, n_tasks))
    return np.stack([np.bincount(row, minlength=n_tasks) for row in draws])


def resampled_p95(lat: np.ndarray, task: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """Pooled p95 of one policy in every task-level resample. lat and task are per call (all seeds)."""
    order = np.argsort(lat, kind="stable")
    lat_s, task_s = lat[order], task[order]
    out = np.empty(len(counts))
    for i, w in enumerate(counts):
        out[i] = weighted_p95(lat_s, np.cumsum(w[task_s]))
    return out


def task_bootstrap(calls_a: tuple, calls_b: tuple, counts: np.ndarray) -> dict:
    """calls_x = (latency array, task index array). Paired: the same task resamples for A and B."""
    pa = resampled_p95(*calls_a, counts)
    pb = resampled_p95(*calls_b, counts)
    d_lo, d_hi = ci(pa - pb)
    rel_lo, rel_hi = ci(-(pa - pb) / pb)
    return {"d_lo": d_lo, "d_hi": d_hi, "rel_lo": rel_lo, "rel_hi": rel_hi,
            "robust_win": bool(d_hi < 0)}


def per_task_p95(calls: tuple, n_tasks: int) -> np.ndarray:
    """p95 of the calls of each task, pooled over seeds (nan for a task with no call)."""
    lat, task = calls
    return np.array([np.percentile(lat[task == t], 95, method="linear") if (task == t).any()
                     else np.nan for t in range(n_tasks)])
