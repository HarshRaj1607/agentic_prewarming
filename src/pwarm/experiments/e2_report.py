"""Write reports/e2.md (PREREG.md section 10). EMULATED. Descriptive: no win rule, no verdict.

    python -m pwarm.experiments.e2_report runs/e2 --e1 runs/e1 --out reports/e2.md [--causes FILE]

Sections: sanity checks (the report is not written if one fails), ablations A1 to A8 against
plan_score, the drift split and the long-chain split (exploratory in PREREG, no verdict), and two
EXPLORATORY POST-HOC tables added after E2 (keep_warm cost next to plan_all; causes of cold calls).
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from pwarm.experiments import e1_analysis as A
from pwarm.experiments.e1_report import ci_text, load_run, ms, pct, ratio_text, table
from pwarm.experiments.e2_run import variants

WORKLOAD_ORDER = ("steady", "sparse", "bursty")
SUBGROUPS = (("drift traces", "pool_drift", True), ("non-drift traces", "pool_drift", False),
             ("long traces (>= 4 calls)", "pool_long", True),
             ("other traces (< 4 calls)", "pool_long", False))
SPLIT_POLICIES = ("all_separate", "plan_all", "plan_score", "history_only")
CAUSE_ROWS = (("cold: no instance existed", "cold_no_instance"),
              ("cold: a parallel call needed a second instance", "cold_parallel"),
              ("waited for a prewarm that arrived late", "prewarm_wait"),
              ("served warm", "warm"))


def load_results(folder: Path):
    records = [json.loads(line) for line in
               (folder / "results.jsonl").read_text(encoding="utf-8").splitlines() if line]
    return records, json.loads((folder / "manifest.json").read_text(encoding="utf-8"))


def headline(records: list[dict]) -> dict:
    """{(workload, policy): {seed: record}} for the main side, headline cell, base variant."""
    out: dict = defaultdict(dict)
    for r in records:
        if (r["side"], r["cold_ms"], r["keep_s"], r["variant"]) == ("main", *A.HEADLINE, "base"):
            out[(r["workload"], r["policy"])][r["seed"]] = r
    return out


def sanity_checks(e2: list[dict], e1: list[dict], man2: dict) -> list[dict]:
    """(1) E2 replayed the same arrivals as E1; (2) the reference runs reproduce E1's run hashes;
    (3) the variants that equal the reference reproduce it; (4) the expected number of runs."""
    h1, h2 = headline(e1), headline(e2)
    out = []
    bad = [(w, s) for (w, p), runs in h2.items() for s, r in runs.items()
           if r["arrivals_hash"] != h1[(w, "all_separate")][s]["arrivals_hash"]]
    out.append({"name": "1. same arrivals as E1 for every workload and seed", "ok": not bad,
                "detail": f"{len({(w, s) for (w, _), rs in h2.items() for s in rs})} (workload, seed) "
                          f"groups" if not bad else f"differ: {bad[:5]}"})
    pairs = [("plan_score", "plan_score"), ("all_separate", "all_separate"),
             ("A8 merged x1", "all_merged")]
    bad = [(w, s, a) for w in man2["workloads"] for a, b in pairs for s in h2[(w, a)]
           if h2[(w, a)][s]["hash"] != h1[(w, b)][s]["hash"]]
    out.append({"name": "2. reference runs reproduce the E1 run hashes (plan_score, all_separate, "
                        "all_merged x1)", "ok": not bad,
                "detail": (f"{len(pairs)} policies checked in every workload and seed" if not bad
                           else f"differ: {bad[:5]}")})
    same = [("A5 noise 0", "plan_score"), ("A6 k=3", "plan_score"), ("A7 c_ms=100", "plan_score"),
            ("A7 c_ms=0", "A4 c_ms=0")]
    bad = [(w, s, a) for w in man2["workloads"] for a, b in same for s in h2[(w, a)]
           if h2[(w, a)][s]["hash"] != h2[(w, b)][s]["hash"]]
    out.append({"name": "3. variants that equal the reference give identical runs (noise 0, k = 3, "
                        "c_ms = 100, A4 = A7 c_ms = 0)", "ok": not bad,
                "detail": "all equal" if not bad else f"differ: {bad[:5]}"})
    expect = len(variants()) * len(man2["workloads"]) * (man2["seeds"][1] - man2["seeds"][0] + 1)
    out.append({"name": "4. number of runs", "ok": len(e2) == expect,
                "detail": f"{len(e2)} runs, expected {expect}"})
    return out


def ablation_rows(idx: dict, w: str) -> list[list[str]]:
    rows = []
    for v in variants():
        if v.label == "plan_score":
            continue
        c = A.compare(idx, "main", w, *A.HEADLINE, v.label, "plan_score")
        m, lo, hi = A.p95_summary(idx, ("main", w, v.label, *A.HEADLINE, "base"))
        pre = float(np.mean([r["prewarms"] for r in idx[("main", w, v.label, *A.HEADLINE,
                                                         "base")].values()]))
        rows.append([v.label, f"{ms(m)} {ci_text(lo, hi)}",
                     f"{ms(c['mean_d'])} {ci_text(c['d_lo'], c['d_hi'])}", pct(c["rel_reduction"]),
                     ratio_text(c["total_ratio"], c["total_lo"], c["total_hi"]),
                     ratio_text(c["mcp_ratio"], c["mcp_lo"], c["mcp_hi"]), f"{pre:,.0f}"])
    return rows


def subgroup_p95(calls: dict, w: str, policy: str, flags: np.ndarray) -> np.ndarray:
    """p95 of the calls whose trace has flag True, one value per seed (nan if a seed has none)."""
    per_seed = calls[(w, policy)]
    out = []
    for s in sorted(per_seed):
        lat, pool = per_seed[s]["lat"], per_seed[s]["pool"].astype(int)
        keep = flags[pool]
        out.append(float(np.percentile(lat[keep], 95, method="linear")) if keep.any() else np.nan)
    return np.array(out)


def boot_mean(x: np.ndarray) -> tuple[float, float, float, int]:
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return float("nan"), float("nan"), float("nan"), 0
    lo, hi = A.ci(x[A.resamples(len(x))].mean(axis=1))
    return float(x.mean()), lo, hi, len(x)


def boot_diff(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float, int]:
    ok = ~(np.isnan(a) | np.isnan(b))
    return boot_mean((a - b)[ok]) if ok.any() else (float("nan"),) * 3 + (0,)


def split_tables(calls: dict, man: dict, workloads: list[str]) -> list[str]:
    out = []
    for label, key, value in SUBGROUPS:
        flags = np.array(man[key]) == value
        share = float(flags.mean())
        out.append(f"### {label} ({share * 100:.0f}% of the replay traces)\n")
        rows = []
        for w in workloads:
            row = [w]
            for p in SPLIT_POLICIES:
                m, lo, hi, n = boot_mean(subgroup_p95(calls, w, p, flags))
                row.append(f"{ms(m)} {ci_text(lo, hi)}" if n else "no calls")
            rows.append(row)
        out.append(table(["workload"] + list(SPLIT_POLICIES), rows))
        rows = []
        for w in workloads:
            for a, b in A.PRIMARY:
                d, lo, hi, n = boot_diff(subgroup_p95(calls, w, a, flags),
                                         subgroup_p95(calls, w, b, flags))
                rows.append([w, f"{a} vs {b}", f"{ms(d)} {ci_text(lo, hi)}" if n else "n/a", str(n)])
        out.append(table(["workload", "comparison", "d = p95(A) - p95(B) [seed CI]",
                          "seeds with calls"], rows))
    return out


def cost_table(e1: list[dict], workloads: list[str]) -> str:
    """EXPLORATORY table 1: the cost of keep_warm next to plan_all, headline cell, from E1 runs."""
    h = headline(e1)
    idx = A.index_records([r for r in e1 if r["side"] == "main"])
    rows = []
    for w in workloads:
        base = np.array([h[(w, "all_separate")][s]["mcp_usd"] for s in sorted(h[(w, "all_separate")])])
        for p in ("all_separate", "plan_all", "keep_warm"):
            runs = h[(w, p)]
            seeds = sorted(runs)
            mcp = np.array([runs[s]["mcp_usd"] for s in seeds])
            tot = np.array([runs[s]["total_usd"] for s in seeds])
            rs = A.resamples(len(seeds))
            lo, hi = A.ci(mcp[rs].mean(axis=1) / base[rs].mean(axis=1))
            p95 = A.p95_summary(idx, ("main", w, p, *A.HEADLINE, "base"))[0]
            ratio = f"{mcp.mean() / base.mean():.2f} [{lo:.2f}, {hi:.2f}]"
            pre = np.mean([runs[s]["prewarms"] for s in seeds])
            cs = np.mean([runs[s]["cold_starts"] for s in seeds])
            rows.append([w, p, ms(p95), f"{mcp.mean() * 1e6:,.2f}", ratio,
                         f"{tot.mean() * 1e6:,.1f}", f"{pre:,.0f}", f"{cs:,.0f}"])
        kw = np.array([h[(w, "keep_warm")][s]["mcp_usd"] for s in sorted(h[(w, "keep_warm")])])
        pa = np.array([h[(w, "plan_all")][s]["mcp_usd"] for s in sorted(h[(w, "plan_all")])])
        rs = A.resamples(len(kw))
        lo, hi = A.ci(kw[rs].mean(axis=1) / pa[rs].mean(axis=1))
        ratio = f"{kw.mean() / pa.mean():.2f} [{lo:.2f}, {hi:.2f}]"
        rows.append([w, "keep_warm / plan_all", "", "", ratio, "", "", ""])
    return table(["workload", "policy", "p95 (ms)", "MCP cost per replication (micro-USD)",
                  "MCP cost ratio [seed CI] (vs all_separate; last row vs plan_all)",
                  "total cost per replication (micro-USD)", "prewarms", "cold starts"], rows)


def cause_table(causes: dict) -> str:
    """EXPLORATORY table 2: cold calls by cause, sparse workload, headline cell."""
    policies = list(causes["policies"])
    rows = []
    for label, key in CAUSE_ROWS:
        row = [label]
        for p in policies:
            c = causes["policies"][p]
            row.append(f"{c['mean'][key]:,.1f} ({c['share'][key] * 100:.1f}%)")
        rows.append(row)
    rows.append(["all calls"] + [f"{causes['policies'][p]['mean']['calls']:,.1f}" for p in policies])
    return table(["calls per replication (share of all calls)"] + policies, rows)


def render(e2: list[dict], man2: dict, e1: list[dict], man1: dict, calls: dict,
           causes: dict | None = None) -> str:
    idx = A.index_records(e2)
    workloads = man2["workloads"]
    checks = sanity_checks(e2, e1, man2)
    out = [f"# E2 report ({man2['mode']} run; EMULATED)\n"]
    out.append("Every number below is emulated: recorded agent traces replayed through the emulator "
               "with assumed constants. None is a measured Lambda result. The Actor treats the plan "
               "as guidance, not a rule. E2 is descriptive: no win rule and no verdict "
               "(`PREREG.md` section 10, tag `prereg-v1`). Headline cell: cold start 300 ms, "
               "keep-alive 300 s; Haiku traces, main side (fit on train, replay test).\n")
    if man2["mode"] != "real":
        out.append("**SYNTHETIC RUN: fake traces, a test of the code, not a result.**\n")
    out.append("## Sanity checks (all must pass before any result is read)\n")
    out.append(table(["check", "result", "detail"],
                     [[c["name"], "PASS" if c["ok"] else "FAIL", c["detail"]] for c in checks]))
    out.append(f"Runs: {man2['n_runs']}. Results hash: `{man2['results_hash']}`. Git head: "
               f"`{man2['git_head']}`. Seeds {man2['seeds'][0]} to {man2['seeds'][1]}.\n")
    out.append("## Ablations of plan_score (A1 to A8)\n")
    out.append("d = p95(variant) - p95(plan_score) in ms, mean over seeds with a 95% seed-bootstrap "
               "CI; a negative d means the variant is faster. 'rel.' is -d / p95(plan_score). Cost "
               "ratios are against `all_separate` in the same cell (total, then MCP only); they are "
               "reported, not tested against a margin. Prewarms are per replication. A4 is the same "
               "run as A7 c_ms=0; A6 k=3, A7 c_ms=100, A5 noise 0 and A8 x1 equal the references "
               "(sanity check 3).\n")
    for w in workloads:
        out.append(f"### {w}\n")
        out.append(table(["variant", "p95 (ms)", "d vs plan_score [seed CI]", "rel.",
                          "total cost ratio", "MCP cost ratio", "prewarms"], ablation_rows(idx, w)))
    out.append("## Drift split and long-chain split (exploratory in PREREG; no verdict)\n")
    out.append("p95 of the calls of one group of replay traces, per replication, then mean over "
               "seeds [95% CI], from the E1 headline-cell runs. A drift trace has at least one call "
               "not covered by its plan under the multiset rule (E0's definition); a long trace has "
               "at least 4 tool calls. Paired differences use the seeds in which both policies have "
               "calls of that group.\n")
    out += split_tables(calls, man2, workloads)
    out.append("## EXPLORATORY, POST-HOC (added after E2 at Harsh's request; not part of any "
               "verdict; logged in `docs/decisions.md`)\n")
    out.append("### Table 1. Cost of keep_warm next to plan_all (headline cell, from the E1 runs)\n")
    out.append("MCP cost counts function requests, billed duration (including init time) and pings. "
               "The Actor's LLM cost is the same for every policy and is not in the MCP column. "
               "keep_warm's cost stops when the last task ends (the engine sends no more ticks), so "
               "its idle cost after the replay is not counted (`PREREG.md` section 11).\n")
    out.append(cost_table(e1, workloads))
    out.append("### Table 2. Why calls were not warm, sparse workload, headline cell\n")
    if causes is None:
        out.append("Not computed: run `exploratory_causes` first.\n")
    else:
        out.append("Counts are calls per replication (mean over 30 seeds). Each run was replayed again "
                   "with the same arrivals and its run hash checked against E1's. Causes are "
                   "derived from the recorded calls; the emulator was not changed. 'Cold: a parallel "
                   "call needed a second instance' = another call to the same function was still "
                   "in flight when this call was issued; 'cold: no instance existed' = otherwise; "
                   "'waited for a prewarm' = the call joined an instance a prewarm was still "
                   "starting (not counted as cold in E1's cold share, but slower than warm).\n")
        out.append(cause_table(causes))
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--e1", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--causes", default=None)
    args = ap.parse_args(argv)
    e2, man2 = load_results(Path(args.folder))
    e1, man1 = load_results(Path(args.e1))
    _, _, calls = load_run(Path(args.e1))
    if man1["main_pool_clusters"] != man2["main_pool_clusters"]:
        sys.exit("E1 and E2 replay pools differ")
    failed = [c for c in sanity_checks(e2, e1, man2) if not c["ok"]]
    if failed:
        sys.exit("SANITY CHECK FAILED, no report written:\n" + "\n".join(
            f"  {c['name']}: {c['detail']}" for c in failed))
    causes = json.loads(Path(args.causes).read_text(encoding="utf-8")) if args.causes else None
    Path(args.out).write_text(render(e2, man2, e1, man1, calls, causes), encoding="utf-8",
                              newline="\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
