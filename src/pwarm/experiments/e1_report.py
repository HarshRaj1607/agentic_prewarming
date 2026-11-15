"""Write reports/e1.md from a finished E1 run folder. Every number is computed here from the run
records (nothing typed by hand). EMULATED. The oracle's cost is never printed.

    python -m pwarm.experiments.e1_report runs/e1 --out reports/e1.md
"""
import argparse
import json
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


def render(records: list[dict], man: dict, calls: dict) -> str:
    idx = A.index_records(records)
    workloads = man["workloads"]
    clusters = man["main_pool_clusters"]
    tasks = sorted(set(clusters))
    task_of_pool = np.array([tasks.index(c) for c in clusters])
    counts = A.task_resamples(len(tasks))
    out = [f"# E1 report ({man['mode']} run; EMULATED)\n"]
    out.append("Every number below is emulated: recorded agent traces replayed through the emulator "
               "with assumed constants. None is a measured Lambda result. The oracle is a latency "
               "upper bound; its cost is never reported. The Actor treats the plan as guidance, not "
               "a rule. Pre-registration: `PREREG.md`, tag `prereg-v1`.\n")
    if man["mode"] != "real":
        out.append("**SYNTHETIC RUN: fake traces, a test of the code, not a result.**\n")
    out.append(f"Runs: {man['n_runs']}. Results hash: `{man['results_hash']}`. Git head: "
               f"`{man['git_head']}`. Seeds {man['seeds'][0]} to {man['seeds'][1]}, "
               f"{man['n_tasks']} tasks per replication.\n")

    v = A.verdicts(idx, "main", workloads)
    out.append("## Baseline cold share and counted workloads (headline cell, `all_separate`)\n")
    out.append(table(["workload", "cold share", "counts (>= 5%)"],
                     [[w, f"{v['cold_share'][w] * 100:.1f}%", "yes" if v["counted"][w] else "no"]
                      for w in workloads]))
    out.append("## Verdicts (headline cell cold 300 ms, keep-alive 300 s; PREREG sections 9 and 13)\n")
    rows = []
    for h in A.HYPOTHESES:
        r = v[h]
        per = ", ".join(f"{w}: {'yes' if r['per_workload'][w]['supported'] else 'no'}"
                        + ("" if v["counted"][w] else " (not counted)") for w in workloads)
        rows.append([h, " and ".join(A.HYPOTHESES[h]), per, r["status"].upper()])
    out.append(table(["hypothesis", "comparison", "supported per workload", "verdict"], rows))

    out.append("## Primary comparisons at the headline cell (main side)\n")
    out.append("d = p95(A) - p95(B) in ms, mean over seeds with a 95% seed-bootstrap CI. The "
               "task-level CI resamples the replay tasks (sensitivity only, no effect on the "
               "verdict). Cost ratios are against `all_separate` in the same cell: total (MCP + "
               "Actor), which is the guardrail, and MCP only, beside it. The total is weak: Actor "
               "cost dominates it.\n")
    for w in workloads:
        rows = []
        for a, b in A.PRIMARY:
            c = A.compare(idx, "main", w, *A.HEADLINE, a, b)
            tb = A.task_bootstrap(pooled(calls, w, a, task_of_pool),
                                  pooled(calls, w, b, task_of_pool), counts)
            rows.append(comp_row(c, tb))
        out.append(f"### {w}\n")
        out.append(table(["comparison", "p95 A", "p95 B", "d [seed CI]", "rel. reduction",
                          "d [task CI]", "total cost ratio", "MCP cost ratio", "guardrail",
                          "status"], rows))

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
    for a, b in A.PRIMARY:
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
            for a, b in A.PRIMARY:
                rows.append([w] + comp_row(A.compare(idx, side, w, *A.HEADLINE, a, b)))
        out.append(table(["workload", "comparison", "p95 A", "p95 B", "d [seed CI]",
                          "rel. reduction", "total cost ratio", "MCP cost ratio", "guardrail",
                          "status"], rows))
        out.append("Baseline cold share: " + ", ".join(
            f"{w} {A.cold_share(idx, side, w) * 100:.1f}%" for w in workloads) + "\n")

    out.append("## Sensitivity to the non-grid assumptions (headline cell, one change at a time)\n")
    rows = []
    for w in workloads:
        for a, b in A.PRIMARY:
            row = [w, f"{a} vs {b}"]
            for var, _ in VARIANT_COLUMNS:
                c = A.compare(idx, "main", w, *A.HEADLINE, a, b, variant=var)
                row.append(f"{pct(c['rel_reduction'])} {c['status']}")
            rows.append(row)
    out.append(table(["workload", "comparison"] + [name for _, name in VARIANT_COLUMNS], rows))

    out.append("## Per-task breakdown (headline cell, calls pooled over seeds, p95 in ms)\n")
    for w in workloads:
        for a, b in A.PRIMARY:
            pa = A.per_task_p95(pooled(calls, w, a, task_of_pool), len(tasks))
            pb = A.per_task_p95(pooled(calls, w, b, task_of_pool), len(tasks))
            out.append(f"### {a} vs {b}, {w}\n")
            out.append(table(["task", f"p95 {a}", f"p95 {b}", "difference"],
                             [[t, ms(x), ms(y), ms(x - y)]
                              for t, x, y in zip(tasks, pa, pb, strict=True)]))
    return "\n".join(out)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    records, man, calls = load_run(Path(args.folder))
    Path(args.out).write_text(render(records, man, calls), encoding="utf-8", newline="\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
