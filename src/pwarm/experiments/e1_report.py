"""Write reports/e1.md from a finished E1 run folder. Every number is computed here from the run
records (nothing typed by hand). EMULATED. The oracle's cost is never printed.

    python -m pwarm.experiments.e1_report runs/e1 --out reports/e1.md
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from pwarm.experiments import e1_analysis as A

SIDE_NOTE = {
    "swapped": "fit on test, replay train (secondary sensitivity, no verdict)",
    "sonnet": "Sonnet traces, headline cell only (secondary robustness, no verdict)",
}
VARIANT_COLUMNS = (("base", "base (12.5 / 5.5 ms)"), ("warm5", "warm 5 ms"),
                   ("warm20", "warm 20 ms"), ("ping1", "ping 1 ms"), ("ping10", "ping 10 ms"))


def load_run(folder: Path):
    records = [json.loads(line) for line in
               (folder / "results.jsonl").read_text(encoding="utf-8").splitlines() if line]
    man = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    npz = np.load(folder / "calls_main.npz")
    calls: dict = {}
    for name in npz.files:
        w, p, s, kind = name.split("|")
        calls.setdefault((w, p), {}).setdefault(int(s), {})[kind] = npz[name]
    return records, man, calls


def pooled(calls: dict, workload: str, policy: str, task_of_pool: np.ndarray) -> tuple:
    """(latency, task index) of every call of one policy over all seeds, in seed order."""
    per_seed = calls[(workload, policy)]
    seeds = sorted(per_seed)
    lat = np.concatenate([per_seed[s]["lat"] for s in seeds])
    pool = np.concatenate([per_seed[s]["pool"] for s in seeds]).astype(int)
    return lat, task_of_pool[pool]


def pct(x) -> str:
    return "n/a" if x is None else f"{x * 100:+.1f}%"


def ms(x: float) -> str:
    return f"{x:,.0f}"


def ci_text(lo, hi) -> str:
    return f"[{ms(lo)}, {ms(hi)}]"


def ratio_text(r, lo, hi) -> str:
    return "n/a" if r is None else f"{r:.2f} [{lo:.2f}, {hi:.2f}]"


def comp_row(c: dict, task_ci: dict | None = None) -> list[str]:
    cells = [f"{c['a']} vs {c['b']}", ms(c["mean_a"]), ms(c["mean_b"]),
             f"{ms(c['mean_d'])} {ci_text(c['d_lo'], c['d_hi'])}", pct(c["rel_reduction"])]
    if task_ci is not None:
        cells.append(ci_text(task_ci["d_lo"], task_ci["d_hi"])
                     + (" (excludes 0)" if task_ci["robust_win"] else ""))
    cells += [ratio_text(c["total_ratio"], c["total_lo"], c["total_hi"]),
              ratio_text(c["mcp_ratio"], c["mcp_lo"], c["mcp_hi"]),
              "ok" if c["guardrail_ok"] else "FAILS", c["status"]]
    return cells


def table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines) + "\n"


PREREG_ROW = re.compile(r"^\| (steady|sparse|bursty) \| ([\d.]+)% \| \*\*([\d.]+)%\*\* "
                        r"\(([\d.]+) to ([\d.]+)\) \| ([\d.]+)% \|", re.MULTILINE)
PREREG_PATH = Path(__file__).resolve().parents[3] / "PREREG.md"
PREREG_V2_PATH = PREREG_PATH.with_name("PREREG_v2.md")
CAUSE_LABELS = (("cold: no instance existed", "cold_no_instance"),
                ("cold: a parallel call needed a second instance", "cold_parallel"),
                ("waited for a prewarm that arrived late", "prewarm_wait"),
                ("served warm", "warm"))


def sanity_checks(records: list[dict], man: dict, prereg_text: str) -> list[dict]:
    """Three checks that must pass before any result is read (Harsh's instruction):
    (1) baseline cold share per workload against the frozen PREREG section 7 table;
    (2) oracle p95 is at most every other policy's, in every run and so in every cell;
    (3) every policy replayed identical arrivals for a given side, workload and seed."""
    idx = A.index_records(records)
    name1 = "1. cold share equals the frozen PREREG section 7 table"
    out = []
    if man["mode"] != "real":
        out.append({"name": name1, "ok": True,
                    "detail": "skipped: synthetic run (the frozen table describes the real test split)"})
    else:
        want = {m[1]: m.groups()[1:] for m in PREREG_ROW.finditer(prereg_text)}
        bad, lines = [], []
        for w in man["workloads"]:
            if w not in want:
                bad.append(f"{w}: no row in PREREG")
                continue
            k60, head, lo, hi, k900 = want[w]
            shares = [r["n_cold_calls"] / r["n_calls"]
                      for r in idx[("main", w, "all_separate", 300.0, 300.0, "base")].values()]
            got = {"60": f"{A.cold_share(idx, 'main', w, 300.0, 60.0) * 100:.1f}",
                   "300": f"{np.mean(shares) * 100:.1f}", "min": f"{min(shares) * 100:.1f}",
                   "max": f"{max(shares) * 100:.1f}",
                   "900": f"{A.cold_share(idx, 'main', w, 300.0, 900.0) * 100:.1f}"}
            exp = {"60": k60, "300": head, "min": lo, "max": hi, "900": k900}
            lines.append(f"{w}: " + ", ".join(f"{k} {got[k]} (frozen {exp[k]})" for k in exp))
            bad += [f"{w} {k}: {got[k]} != {exp[k]}" for k in exp if got[k] != exp[k]]
        out.append({"name": name1, "ok": not bad,
                    "detail": "; ".join(bad) if bad else "; ".join(lines)})
    worst, n_cmp, bad = 0.0, 0, []
    for key, runs in idx.items():
        if key[2] != "oracle":
            continue
        for other_key, other in idx.items():
            same_cell = (other_key[0], other_key[1], *other_key[3:]) == (key[0], key[1], *key[3:])
            if other_key[2] == "oracle" or not same_cell:
                continue
            for seed, r in runs.items():
                n_cmp += 1
                gap = r["p95_ms"] - other[seed]["p95_ms"]
                worst = max(worst, gap)
                if gap > 1e-9:
                    bad.append(f"{key[:2]} cold {key[3]:g} keep {key[4]:g} {other_key[2]} seed {seed}")
    out.append({"name": "2. oracle p95 <= every other policy, in every run of every cell",
                "ok": not bad,
                "detail": (f"{n_cmp} comparisons, largest (oracle minus other) = {worst:.3g} ms"
                           if not bad else f"fails: {bad[:5]}")})
    seen: dict = defaultdict(set)
    for r in records:
        seen[(r["side"], r["workload"], r["seed"])].add(r["arrivals_hash"])
    bad = [k for k, v in seen.items() if len(v) != 1]
    out.append({"name": "3. identical arrivals for every policy and cell, per seed",
                "ok": not bad,
                "detail": (f"{len(seen)} (side, workload, seed) groups, one arrival hash each"
                           if not bad else f"differ: {bad[:5]}")})
    return out


def share_cost_tables(records: list[dict], workloads: list[str]) -> list[str]:
    """prereg-v2 section 8: cold-call share beside p95, and the cost of plan_width, plan_all and
    keep_warm. Descriptive, no verdict."""
    idx = A.index_records([r for r in records if r["side"] == "main"])
    rows = []
    for p in sorted({r["policy"] for r in records}):
        row = [p + (" (descriptive only)" if p.startswith("specbox_style") else "")]
        for w in workloads:
            key = ("main", w, p, *A.HEADLINE, "base")
            m, lo, hi = A.p95_summary(idx, key)
            share = np.mean([r["n_cold_calls"] / r["n_calls"] for r in idx[key].values()])
            row.append(f"{ms(m)} {ci_text(lo, hi)}; cold {share * 100:.1f}%")
        rows.append(row)
    note = ("p95 (ms, mean over seeds, 95% CI); cold = share of calls that were cold, mean over "
            "seeds. p95 can only move while more than 5% of the calls are cold, so a policy whose "
            "cold share is within 2 points of 5% has a p95 that is sensitive to small changes "
            "(`PREREG_v2.md` section 8).\n")
    out = ["## p95 with cold-call share beside it (headline cell; descriptive)\n", note,
           table(["policy"] + workloads, rows)]
    rows = []
    for w in workloads:
        base = np.array([idx[("main", w, "all_separate", *A.HEADLINE, "base")][s]["mcp_usd"]
                         for s in sorted(idx[("main", w, "all_separate", *A.HEADLINE, "base")])])
        for p in ("all_separate", "plan_all", "plan_width", "keep_warm", "specbox_style_tool",
                  "specbox_style_server"):
            runs = idx[("main", w, p, *A.HEADLINE, "base")]
            seeds = sorted(runs)
            mcp = np.array([runs[s]["mcp_usd"] for s in seeds])
            tot = np.array([runs[s]["total_usd"] for s in seeds])
            rs = A.resamples(len(seeds))
            lo, hi = A.ci(mcp[rs].mean(axis=1) / base[rs].mean(axis=1))
            ratio = f"{mcp.mean() / base.mean():.2f} [{lo:.2f}, {hi:.2f}]"
            pre = np.mean([runs[s]["prewarms"] for s in seeds])
            cs = np.mean([runs[s]["cold_starts"] for s in seeds])
            rows.append([w, p, f"{mcp.mean() * 1e6:,.1f}", ratio, f"{tot.mean() * 1e6:,.1f}",
                         f"{pre:,.0f}", f"{cs:,.0f}"])
    cost_title = ("## Cost of the extra instances (headline cell; descriptive; the specbox_style "
                  "variants have no hypothesis and no verdict)\n")
    out += [cost_title,
            table(["workload", "policy", "MCP cost (micro-USD per replication)",
                   "MCP cost ratio vs all_separate [seed CI]", "total cost (micro-USD)",
                   "prewarms", "cold starts"], rows)]
    return out


def cause_tables(causes: dict) -> list[str]:
    note = ("Calls per replication (share of all calls), mean over seeds. Derived from each run's "
            "recorded calls; every replay was checked against its run hash. 'Parallel' = another "
            "call to the same function, issued earlier, was still in flight. 'Waited for a prewarm' "
            "= the call joined an instance a prewarm was still starting.\n")
    out = ["## Why calls were not warm (headline cell; descriptive)\n", note]
    for w, per in causes["workloads"].items():
        policies = list(per)
        rows = [[label] + [f"{per[p]['mean'][key]:,.1f} ({per[p]['share'][key] * 100:.1f}%)"
                           for p in policies] for label, key in CAUSE_LABELS]
        rows.append(["all calls"] + [f"{per[p]['mean']['calls']:,.1f}" for p in policies])
        out += [f"### {w}\n", table(["calls per replication"] + policies, rows)]
    return out


def render(records: list[dict], man: dict, calls: dict, prereg_text: str = "",
           causes: dict | None = None) -> str:
    v2 = man.get("design") == "v2"
    primary = A.PRIMARY_V2 if v2 else A.PRIMARY
    hypotheses = A.HYPOTHESES_V2 if v2 else A.HYPOTHESES
    idx = A.index_records(records)
    workloads = man["workloads"]
    clusters = man["main_pool_clusters"]
    tasks = sorted(set(clusters))
    task_of_pool = np.array([tasks.index(c) for c in clusters])
    counts = A.task_resamples(len(tasks))
    title = "E1-v2 report (fresh tasks, prereg-v2)" if v2 else "E1 report"
    out = [f"# {title} ({man['mode']} run; EMULATED)\n"]
    out.append("Every number below is emulated: recorded agent traces replayed through the emulator "
               "with assumed constants. None is a measured Lambda result. The oracle is a latency "
               "upper bound; its cost is never reported. The Actor treats the plan as guidance, not "
               "a rule. Pre-registration: " + ("`PREREG_v2.md`, tag `prereg-v2`" if v2
                                                  else "`PREREG.md`, tag `prereg-v1`") + ".\n")
    if man["mode"] != "real":
        out.append("**SYNTHETIC RUN: fake traces, a test of the code, not a result.**\n")
    checks = sanity_checks(records, man, prereg_text)
    out.append("## Sanity checks (all must pass before any result is read)\n")
    out.append(table(["check", "result", "detail"],
                     [[c["name"], "PASS" if c["ok"] else "FAIL", c["detail"]] for c in checks]))
    out.append(f"Runs: {man['n_runs']}. Results hash: `{man['results_hash']}`. Git head: "
               f"`{man['git_head']}`. Seeds {man['seeds'][0]} to {man['seeds'][1]}, "
               f"{man['n_tasks']} tasks per replication.\n")

    v = A.verdicts(idx, "main", workloads, hypotheses)
    out.append("## Baseline cold share and counted workloads (headline cell, `all_separate`)\n")
    out.append(table(["workload", "cold share", "counts (>= 5%)"],
                     [[w, f"{v['cold_share'][w] * 100:.1f}%", "yes" if v["counted"][w] else "no"]
                      for w in workloads]))
    out.append("## Verdicts (headline cell cold 300 ms, keep-alive 300 s; PREREG sections 9 and 13"
               + ("; R1 to R3 replicate the v1 hypotheses on the fresh tasks)\n" if v2 else ")\n"))
    rows = []
    for h in hypotheses:
        r = v[h]
        per = ", ".join(f"{w}: {'yes' if r['per_workload'][w]['supported'] else 'no'}"
                        + ("" if v["counted"][w] else " (not counted)") for w in workloads)
        rows.append([h, " and ".join(hypotheses[h]), per, r["status"].upper()])
    out.append(table(["hypothesis", "comparison", "supported per workload", "verdict"], rows))

    out.append("## Primary comparisons at the headline cell (main side)\n")
    out.append("d = p95(A) - p95(B) in ms, mean over seeds with a 95% seed-bootstrap CI. The "
               "task-level CI resamples the replay tasks (sensitivity only, no effect on the "
               "verdict). Cost ratios are against `all_separate` in the same cell: total (MCP + "
               "Actor), which is the guardrail, and MCP only, beside it. The total is weak: Actor "
               "cost dominates it.\n")
    for w in workloads:
        rows = []
        for a, b in primary:
            c = A.compare(idx, "main", w, *A.HEADLINE, a, b)
            tb = A.task_bootstrap(pooled(calls, w, a, task_of_pool),
                                  pooled(calls, w, b, task_of_pool), counts)
            rows.append(comp_row(c, tb))
        out.append(f"### {w}\n")
        out.append(table(["comparison", "p95 A", "p95 B", "d [seed CI]", "rel. reduction",
                          "d [task CI]", "total cost ratio", "MCP cost ratio", "guardrail",
                          "status"], rows))

    if v2:
        out += share_cost_tables(records, workloads)
        if causes is not None:
            out += cause_tables(causes)
    out.append("## p95 by policy at the headline cell (ms, mean over seeds, 95% CI)\n")
    rows = []
    for p in sorted({r["policy"] for r in records}):
        row = [p]
        for w in workloads:
            m, lo, hi = A.p95_summary(idx, ("main", w, p, *A.HEADLINE, "base"))
            row.append(f"{ms(m)} {ci_text(lo, hi)}")
        rows.append(row)
    out.append(table(["policy"] + workloads, rows))

    out.append("## Map over the grid (every cell; relative reduction and status; not part of the "
               "verdict)\n")
    for a, b in primary:
        for w in workloads:
            m = A.cell_map(idx, "main", w, a, b, man["colds"], man["keeps"])
            rows = [[f"cold {c:g} ms"] + [f"{pct(m[(c, k)]['rel_reduction'])} {m[(c, k)]['status']}"
                                          for k in man["keeps"]] for c in man["colds"]]
            out.append(f"### {a} vs {b}, {w}\n")
            out.append(table([""] + [f"keep-alive {k:g} s" for k in man["keeps"]], rows))

    for side in ("swapped", "sonnet"):
        if not any(r["side"] == side for r in records):
            continue
        out.append(f"## Secondary: {side} ({SIDE_NOTE[side]})\n")
        rows = []
        for w in workloads:
            for a, b in primary:
                rows.append([w] + comp_row(A.compare(idx, side, w, *A.HEADLINE, a, b)))
        out.append(table(["workload", "comparison", "p95 A", "p95 B", "d [seed CI]",
                          "rel. reduction", "total cost ratio", "MCP cost ratio", "guardrail",
                          "status"], rows))
        out.append("Baseline cold share: " + ", ".join(
            f"{w} {A.cold_share(idx, side, w) * 100:.1f}%" for w in workloads) + "\n")

    out.append("## Sensitivity to the non-grid assumptions (headline cell, one change at a time)\n")
    rows = []
    for w in workloads:
        for a, b in primary:
            row = [w, f"{a} vs {b}"]
            for var, _ in VARIANT_COLUMNS:
                c = A.compare(idx, "main", w, *A.HEADLINE, a, b, variant=var)
                row.append(f"{pct(c['rel_reduction'])} {c['status']}")
            rows.append(row)
    out.append(table(["workload", "comparison"] + [name for _, name in VARIANT_COLUMNS], rows))

    parallel = man.get("main_pool_parallel")
    share = {}
    if parallel is not None:  # each task's share of tool calls that overlap another call of its task
        for t in tasks:
            idx_t = [i for i, c in enumerate(clusters) if c == t]
            calls_t = sum(parallel[i][1] for i in idx_t)
            share[t] = (sum(parallel[i][0] for i in idx_t) / calls_t) if calls_t else None
    out.append("## Per-task breakdown (headline cell, calls pooled over seeds, p95 in ms)\n")
    if parallel is not None:
        out.append("Each row shows the task's parallel share (tool calls that start while another tool "
                   "call of the same trace is running, over all tool calls of the task's replay traces) "
                   "beside the difference in p95, so the effect can be read against how parallel the "
                   "task is. Descriptive, no verdict.\n")
    for w in workloads:
        for a, b in primary:
            pa = A.per_task_p95(pooled(calls, w, a, task_of_pool), len(tasks))
            pb = A.per_task_p95(pooled(calls, w, b, task_of_pool), len(tasks))
            out.append(f"### {a} vs {b}, {w}\n")
            head = ["task"] + (["parallel share"] if parallel is not None else [])
            rows = [[t] + ([("n/a" if share[t] is None else f"{share[t] * 100:.0f}%")]
                           if parallel is not None else []) + [ms(x), ms(y), ms(x - y)]
                    for t, x, y in zip(tasks, pa, pb, strict=True)]
            out.append(table(head + [f"p95 {a}", f"p95 {b}", "difference"], rows))
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    records, man, calls = load_run(Path(args.folder))
    v2 = man.get("design") == "v2"
    prereg = (PREREG_V2_PATH if v2 else PREREG_PATH).read_text(encoding="utf-8")
    causes_file = Path(args.folder) / "causes.json"
    causes = json.loads(causes_file.read_text(encoding="utf-8")) if v2 and causes_file.exists() \
        else None
    failed = [c for c in sanity_checks(records, man, prereg) if not c["ok"]]
    if failed:  # stop: no report is written when a sanity check fails
        sys.exit("SANITY CHECK FAILED, no report written:\n" + "\n".join(
            f"  {c['name']}: {c['detail']}" for c in failed))
    Path(args.out).write_text(render(records, man, calls, prereg, causes), encoding="utf-8",
                              newline="\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
