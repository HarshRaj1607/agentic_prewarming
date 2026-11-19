"""POST-HOC, no verdict: how concentrated is plan_width's gain over plan_all, task by task?

    python scripts/post_hoc_width_tasks.py reports/e1_v2.md --out reports/e1_v2_post_hoc.md

Reads only the per-task tables "plan_width vs plan_all, <workload>" of the E1-v2 report (headline cell,
calls pooled over the 30 seeds, p95 in ms, rounded to whole milliseconds as printed there). For each
workload: the tasks whose p95 changed by 50 ms or more, and the share of the total gain they carry.
Gain of a task = p95(plan_all) - p95(plan_width) = minus the printed difference; the total gain is the
sum over all tasks that have calls (a task whose p95 got worse counts negatively). EMULATED.
Not part of PREREG_v2.md, not part of any verdict."""
import argparse
import re
from pathlib import Path

THRESHOLD_MS = 50
WORKLOADS = ("steady", "sparse", "bursty")
HEADER = re.compile(r"^### plan_width vs plan_all, (\w+)\s*$")

INTRO = ("**POST-HOC.** Added after the E1-v2 report was written, at Harsh's request. It is not part "
         "of `PREREG_v2.md`, enters no hypothesis and no verdict, and does not change "
         "`reports/e1_v2.md`. Everything is emulated.")
METHOD = ("Source: the per-task tables of `{source}` for plan_width vs plan_all at the headline cell "
          "(cold start 300 ms, keep-alive 300 s), calls pooled over the 30 seeds, p95 in whole "
          "milliseconds as printed there. Difference = p95(plan_width) - p95(plan_all). A task's gain "
          "is minus its difference; the total gain is the sum over all tasks that have calls (a task "
          "that got worse counts negatively). A task 'changed by 50 ms or more' has a difference of "
          "at least 50 in absolute value. Rounding to whole milliseconds is the report's.")
SUMMARY_HEAD = ("| workload | tasks with calls | changed by 50 ms or more | of which better / worse | "
                "total gain (ms, summed over tasks) | gain carried by those tasks (ms) | share of the "
                "total gain |")


def parse_tables(text: str) -> dict[str, list[dict]]:
    """{workload: [{task, share, a, b, diff}]} from the 'plan_width vs plan_all' per-task tables.
    Rows without numbers (a task with no calls, printed as nan) are left out."""
    out: dict[str, list[dict]] = {}
    current = None
    in_per_task = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_per_task = line.startswith("## Per-task breakdown")
            current = None
        if not in_per_task:
            continue
        m = HEADER.match(line)
        if m:
            current = m.group(1)
            out[current] = []
            continue
        if line.startswith("### "):
            current = None
        if current and line.startswith("| ") and not line.startswith("| task") \
                and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            task, share, a, b, diff = cells
            if "nan" in (a, b, diff):
                continue
            out[current].append({"task": task, "share": share, "a": int(a.replace(",", "")),
                                 "b": int(b.replace(",", "")), "diff": int(diff.replace(",", ""))})
    return out


def summarise(rows: list[dict], threshold: float = THRESHOLD_MS) -> dict:
    big = [r for r in rows if abs(r["diff"]) >= threshold]
    total = -sum(r["diff"] for r in rows)
    carried = -sum(r["diff"] for r in big)
    return {"n_tasks": len(rows), "big": big, "n_better": sum(r["diff"] <= -threshold for r in big),
            "n_worse": sum(r["diff"] >= threshold for r in big), "total_gain": total,
            "big_gain": carried, "share": (carried / total) if total > 0 else None}


def render(tables: dict[str, list[dict]], source: str) -> str:
    out = ["# E1-v2 post-hoc: concentration of the plan_width gain (POST-HOC, no verdict)", "",
           INTRO, "", METHOD.format(source=source), "", "## Summary", "", SUMMARY_HEAD,
           "|---|---|---|---|---|---|---|"]
    sums = {w: summarise(tables[w]) for w in WORKLOADS}
    for w in WORKLOADS:
        s = sums[w]
        share = "n/a (total gain not positive)" if s["share"] is None else f"{s['share'] * 100:.1f}%"
        out.append(f"| {w} | {s['n_tasks']} | {len(s['big'])} | {s['n_better']} / {s['n_worse']} | "
                   f"{s['total_gain']:,} | {s['big_gain']:,} | {share} |")
    for w in WORKLOADS:
        s = sums[w]
        out += ["", f"## {w}: tasks changed by 50 ms or more", ""]
        if not s["big"]:
            out.append("None.")
            continue
        out += ["| task | parallel share | p95 plan_width | p95 plan_all | difference |",
                "|---|---|---|---|---|"]
        out += [f"| {r['task']} | {r['share']} | {r['a']:,} | {r['b']:,} | {r['diff']:,} |"
                for r in sorted(s["big"], key=lambda r: r["diff"])]
    return "\n".join(out) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("report")
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    tables = parse_tables(Path(args.report).read_text(encoding="utf-8"))
    missing = [w for w in WORKLOADS if not tables.get(w)]
    if missing:
        raise SystemExit(f"no per-task table for plan_width vs plan_all in: {missing}")
    Path(args.out).write_text(render(tables, Path(args.report).as_posix()), encoding="utf-8",
                              newline="\n")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
