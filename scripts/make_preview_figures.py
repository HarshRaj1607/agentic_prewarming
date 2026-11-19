"""PNG and PDF previews of the E1-v2 paper tables and the cold-share chart, for people who cannot
compile LaTeX.

    python scripts/make_preview_figures.py --run runs/e1v2 --out paper/generated/preview

The numbers are the ones `scripts/make_paper_assets.py` computes (its functions are reused, nothing is
retyped here), so a preview shows exactly what the LaTeX tables and figure show. Files written:
tab_verdicts, tab_p95_cold, tab_cost and fig_cold_share, each as .png and .pdf. Everything is EMULATED.
These are previews: layout is rough, the LaTeX files in paper/generated/ are the paper assets."""
import argparse
import importlib.util
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]

# Layout only (sizes in inches or points, resolution). No data value is set here.
STYLE = {"font": 5.5, "title": 6.5, "dpi": 200, "width": 7.2, "row": 0.19, "pad": 0.6,
         "chart_height": 3.4, "bar": 0.26, "scale_y": 1.15, "rotate": 45}


def load_assets():
    """The paper-assets script as a module (scripts/ is not a package)."""
    spec = importlib.util.spec_from_file_location("make_paper_assets",
                                                  ROOT / "scripts" / "make_paper_assets.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["make_paper_assets"] = module
    spec.loader.exec_module(module)
    return module


def preview_data(records: list[dict], man: dict) -> dict:
    """The rows behind every preview, from the same functions as the LaTeX tables."""
    mpa = load_assets()
    idx = mpa.A.index_records([r for r in records if r["side"] == "main"])
    workloads = man["workloads"]
    policies = sorted({r["policy"] for r in records})
    share = {w: [mpa.cell_cold(idx, ("main", w, p, *mpa.A.HEADLINE, "base")) for p in policies]
             for w in workloads}
    return {
        "mode": man["mode"], "workloads": workloads, "policies": policies,
        "verdicts": mpa.verdict_rows(idx, workloads),
        "p95": mpa.p95_rows(idx, workloads, policies),
        "cost": mpa.cost_rows(idx, workloads),
        "share": share, "line": mpa.A.MIN_COLD_SHARE * 100,
        "headline": mpa.A.HEADLINE, "hash": man["results_hash"],
    }


def banner(data: dict) -> str:
    kind = "SYNTHETIC RUN, not a result. " if data["mode"] != "real" else ""
    return f"{kind}Preview of the paper table, emulated. Results hash {data['hash'][:12]}"


def table_figure(title: str, head: list[str], rows: list[list[str]], data: dict):
    fig_h = STYLE["row"] * (len(rows) + 2) + STYLE["pad"]
    fig, ax = plt.subplots(figsize=(STYLE["width"], fig_h))
    ax.axis("off")
    table = ax.table(cellText=rows, colLabels=head, loc="upper center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(STYLE["font"])
    table.auto_set_column_width(list(range(len(head))))
    table.scale(1, STYLE["scale_y"])
    ax.set_title(f"{title}\n{banner(data)}", fontsize=STYLE["title"])
    return fig


def share_figure(data: dict):
    fig, ax = plt.subplots(figsize=(STYLE["width"], STYLE["chart_height"]))
    n = len(data["policies"])
    for j, w in enumerate(data["workloads"]):
        offset = (j - (len(data["workloads"]) - 1) / 2) * STYLE["bar"]
        ax.bar([i + offset for i in range(n)], data["share"][w], STYLE["bar"], label=w)
    ax.axhline(data["line"], color="red", linestyle="--", label=f"{data['line']:.0f}% line")
    ax.set_xticks(range(n), data["policies"], rotation=STYLE["rotate"], ha="right", fontsize=STYLE["font"])
    ax.set_ylabel("Cold calls (%)", fontsize=STYLE["title"])
    ax.legend(fontsize=STYLE["font"])
    cell = f"cold start {data['headline'][0]:.0f} ms, keep-alive {data['headline'][1]:.0f} s"
    ax.set_title(f"Share of tool calls that were cold, by policy and workload ({cell})\n"
                 f"{banner(data)}", fontsize=STYLE["title"])
    fig.tight_layout()
    return fig


def build_figures(data: dict) -> dict:
    return {
        "tab_verdicts": table_figure(
            "Verdicts on the fresh tasks (H4, H5, R1 to R3)",
            ["hypothesis", "comparison", *data["workloads"], "verdict"], data["verdicts"], data),
        "tab_p95_cold": table_figure(
            "p95 (ms, 95% CI) and cold-call share, headline cell",
            ["policy"] + [f"{w} {c}" for w in data["workloads"] for c in ("p95 (ms)", "cold")],
            data["p95"], data),
        "tab_cost": table_figure(
            "Cost per replication, headline cell (micro-USD)",
            ["workload", "policy", "MCP cost", "MCP ratio", "total cost", "prewarms",
             "cold starts"], data["cost"], data),
        "fig_cold_share": share_figure(data),
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", default="runs/e1v2")
    ap.add_argument("--out", default="paper/generated/preview")
    ap.add_argument("--allow-synthetic", action="store_true", help="for tests only")
    args = ap.parse_args(argv)
    mpa = load_assets()
    records, man = mpa.load_run(Path(args.run))
    if man.get("design") != "v2":
        raise SystemExit("not an E1-v2 run (design is not v2)")
    if man["mode"] != "real" and not args.allow_synthetic:
        raise SystemExit("this run is synthetic: no previews from it (use --allow-synthetic)")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, fig in build_figures(preview_data(records, man)).items():
        for ext in ("png", "pdf"):
            fig.savefig(out / f"{name}.{ext}", dpi=STYLE["dpi"], bbox_inches="tight")
            print(f"wrote {out / f'{name}.{ext}'}")
        plt.close(fig)


if __name__ == "__main__":
    main()
