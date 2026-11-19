"""Three conceptual diagrams for the paper (rough drafts; content first, restyle later).

    python scripts/make_diagrams.py --out paper/generated/diagrams

1. system_overview: plan, Actor, MCP functions on FaaS, and where prewarming acts (double column).
2. timeline_policies: one task under all_separate, plan_all and plan_width (double column).
3. emulator_pipeline: traces, workload, emulator, policies, metrics (single column).

Only what SPEC.md and the code define is drawn. There are no numbers: the only digits allowed in any
text are inside the metric name "p95" and in values marked "illustrative" (a test enforces it).
Output: PDF and PNG per diagram, sized for an IEEE two-column page (about 3.5 in and 7 in wide)."""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

SINGLE, DOUBLE = 3.5, 7.0   # inches: IEEE column and page width
COLORS = {"llm": "#d9e6f5", "tool": "#e8e8e8", "faas": "#e3f1df", "policy": "#fbe5c8",
          "cold": "#f2b5b5", "prewarm": "#f7d28b", "warm": "#9ccf9a", "plan": "#fff2b3",
          "data": "#ececf7"}
ORANGE = "#b25b00"


def box(ax, x, y, w, h, text, color="#ffffff", size=5.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.005,rounding_size=0.012",
                                fc=color, ec="#333333", lw=0.6))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal")


def arrow(ax, p, q, text="", color="#333333", size=5, rad=0.0, dx=0.0, dy=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.7, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((p[0] + q[0]) / 2 + dx, (p[1] + q[1]) / 2 + dy, text, ha="center", va="center",
                fontsize=size, color=color, bbox={"fc": "white", "ec": "none", "pad": 0.4})


def canvas(width: float, height: float, top: float = 1.0, bottom: float = 0.0):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, 1)
    ax.set_ylim(bottom, top)
    ax.axis("off")
    return fig, ax


# ---------- 1. system overview ----------

def system_overview():
    fig, ax = canvas(DOUBLE, 3.4, bottom=-0.12)
    box(ax, 0.01, 0.66, 0.09, 0.2, "User\ntask", COLORS["data"])
    box(ax, 0.13, 0.66, 0.11, 0.2, "Planner\n(LLM)", COLORS["llm"], bold=True)
    box(ax, 0.27, 0.66, 0.10, 0.2, "Plan:\nlist of tools\nto use", COLORS["plan"])
    box(ax, 0.40, 0.60, 0.14, 0.32, "Actor\n(LLM calls, then\ntool calls, in\na loop)", COLORS["llm"],
        bold=True)
    box(ax, 0.40, 0.30, 0.14, 0.18, "Evaluator\n(LLM)", COLORS["llm"], bold=True)
    arrow(ax, (0.10, 0.76), (0.13, 0.76))
    arrow(ax, (0.24, 0.76), (0.27, 0.76))
    arrow(ax, (0.37, 0.76), (0.40, 0.76))
    arrow(ax, (0.47, 0.60), (0.47, 0.48), "answer", dx=0.045)
    arrow(ax, (0.40, 0.39), (0.18, 0.66), "may ask for a new plan", rad=-0.2, dx=-0.02, dy=-0.05)

    ax.add_patch(Rectangle((0.60, 0.30), 0.39, 0.64, fc="#f7fbf5", ec="#2f7d32", lw=0.8, ls="--"))
    ax.text(0.795, 0.91, "FaaS: one function per MCP tool server", ha="center", fontsize=5.5,
            color="#2f7d32", fontweight="bold")
    for i, n in enumerate(["calc", "chart", "logs", "papers", "rag"]):
        y = 0.79 - i * 0.095
        box(ax, 0.62, y, 0.12, 0.075, n, COLORS["faas"], size=5.5)
        for k, (col, lab) in enumerate([(COLORS["warm"], "idle"), (COLORS["prewarm"], "starting")]):
            ax.add_patch(Rectangle((0.76 + k * 0.105, y + 0.005), 0.095, 0.065, fc=col, ec="#555555",
                                   lw=0.4))
            ax.text(0.8075 + k * 0.105, y + 0.0375, lab, ha="center", va="center", fontsize=4.5)
    ax.text(0.795, 0.325, "instances: idle (warm) or starting (a cold start or a prewarm)",
            ha="center", fontsize=4.5)
    arrow(ax, (0.54, 0.76), (0.62, 0.76), "tool call", dy=0.06)

    box(ax, 0.60, 0.04, 0.39, 0.18, "Prewarm policy\nsees the plan and what already happened,\n"
        "never the future; may ask to start an instance", COLORS["policy"], size=5.2)
    arrow(ax, (0.795, 0.22), (0.795, 0.30), "prewarm: no tool runs", color=ORANGE, dx=0.12)
    arrow(ax, (0.54, 0.36), (0.60, 0.15), "events: PLAN_READY, LLM_START,\nTOOL_CALL, TOOL_RETURN, TICK",
          color=ORANGE, rad=0.0, dx=-0.10, dy=-0.02)
    ax.text(0.01, -0.06, "Where prewarming acts: plan_all and plan_width prewarm at PLAN_READY, so instances "
            "start while the Actor's LLM call is running.   The emulator replays recorded traces; "
            "no LLM and no FaaS platform runs.", fontsize=4.8, va="center")
    return fig


# ---------- 2. timeline of one task under three policies ----------

def timeline_policies():
    fig, axes = plt.subplots(3, 1, figsize=(DOUBLE, 3.6), sharex=True)
    t_plan, t_llm_end = 0.22, 0.62          # illustrative positions on the time axis
    cold, exe = 0.2, 0.10                   # illustrative widths: a cold start, a tool run
    panels = ["all_separate: nothing is prewarmed",
              "plan_all: one prewarm for the function (one instance)",
              "plan_width: one prewarm per planned call to the function (two instances)"]
    for ax, (title, n_pre) in zip(axes, zip(panels, (0, 1, 2), strict=True), strict=True):
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")
        ax.set_title(title, fontsize=6, loc="left", pad=2)
        ax.add_patch(Rectangle((0.0, 0.78), t_plan, 0.17, fc=COLORS["llm"], ec="#333", lw=0.5))
        ax.text(t_plan / 2, 0.865, "Planner LLM", ha="center", va="center", fontsize=5)
        ax.add_patch(Rectangle((t_plan, 0.78), t_llm_end - t_plan, 0.17, fc=COLORS["llm"], ec="#333",
                               lw=0.5))
        ax.text((t_plan + t_llm_end) / 2, 0.865, "Actor LLM call (decides the tool calls)", ha="center",
                va="center", fontsize=5)
        ax.axvline(t_plan, color=ORANGE, lw=0.8, ls="--", ymin=0.05, ymax=0.97)
        ax.text(t_plan + 0.005, 0.02, "PLAN_READY", fontsize=4.8, color=ORANGE, va="bottom")
        ax.axvline(t_llm_end, color="#333", lw=0.6, ls=":", ymin=0.05, ymax=0.75)
        ax.text(t_llm_end + 0.005, 0.02, "TOOL_CALL twice (both calls go to the same function)",
                fontsize=4.8, va="bottom")
        for k, y in enumerate((0.50, 0.26)):
            if k < n_pre:  # a prewarm starts at PLAN_READY and finishes while the Actor LLM runs
                ax.add_patch(Rectangle((t_plan, y), cold, 0.17, fc=COLORS["prewarm"], ec="#333", lw=0.5))
                ax.text(t_plan + cold / 2, y + 0.085, "prewarm ping: instance starts", ha="center",
                        va="center", fontsize=4.5)
                ax.add_patch(Rectangle((t_llm_end, y), exe, 0.17, fc=COLORS["warm"], ec="#333", lw=0.5))
                ax.text(t_llm_end + exe / 2, y + 0.085, "warm call", ha="center", va="center",
                        fontsize=4.5)
            else:
                ax.add_patch(Rectangle((t_llm_end, y), cold, 0.17, fc=COLORS["cold"], ec="#333", lw=0.5))
                ax.text(t_llm_end + cold / 2, y + 0.085, "cold start", ha="center", va="center",
                        fontsize=4.5)
                ax.add_patch(Rectangle((t_llm_end + cold, y), exe, 0.17, fc=COLORS["tool"], ec="#333",
                                       lw=0.5))
                ax.text(t_llm_end + cold + exe / 2, y + 0.085, "tool runs", ha="center", va="center",
                        fontsize=4.5)
            ax.text(-0.005, y + 0.085, f"call {'AB'[k]}", ha="right", va="center", fontsize=5)
        end = t_llm_end + (cold + exe if n_pre < 2 else exe)
        ax.annotate("", xy=(end, 0.99), xytext=(t_llm_end, 0.99),
                    arrowprops={"arrowstyle": "<->", "lw": 0.5}, annotation_clip=False)
        ax.text((end + t_llm_end) / 2, 1.03, "wait for the slower call", ha="center", fontsize=4.5)
    axes[-1].text(0.99, -0.12, "time, illustrative durations, not to scale", ha="right", fontsize=5,
                  transform=axes[-1].transAxes)
    fig.text(0.01, 0.005, "Orange: an instance started ahead of the call. Red: a cold start paid inside the "
             "call. A call that finds no idle instance starts a new one.", fontsize=4.8)
    fig.subplots_adjust(left=0.07, right=0.99, top=0.95, bottom=0.07, hspace=0.55)
    return fig


# ---------- 3. emulator pipeline ----------

def emulator_pipeline():
    fig, ax = canvas(SINGLE, 4.4, top=1.04)
    x, w = 0.20, 0.52
    ax.text(0.5, 1.03, "Everything downstream of the traces is emulated", ha="center", va="top",
            fontsize=4.8)
    box(ax, x, 0.87, w, 0.10, "Recorded agent traces\n(real LLM runs; local\ntool timings)",
        COLORS["data"], size=4.8)
    box(ax, x, 0.71, w, 0.10, "Workload: arrival times\n(steady, sparse, bursty;\nseed)", COLORS["data"],
        size=4.8)
    box(ax, x, 0.43, w, 0.19, "Emulator\ninstances, cold start,\nkeep-alive, billing;\na delayed call delays\nwhat follows",
        COLORS["faas"], size=4.8, bold=True)
    box(ax, 0.01, 0.49, 0.15, 0.08, "Constants\n(config)", COLORS["data"], size=4.6)
    box(ax, 0.82, 0.46, 0.17, 0.13, "Policy:\nlayout and\nprewarm\nactions", COLORS["policy"], size=4.6,
        bold=True)
    box(ax, x, 0.27, w, 0.09, "Call records and cost\n(latency, cold or warm)", COLORS["tool"], size=4.8)
    box(ax, x, 0.14, w, 0.09, "Metrics: p95 latency,\ncold-call share, cost", COLORS["tool"], size=4.8)
    box(ax, x, 0.01, w, 0.09, "Statistics: paired bootstrap,\nwin rule, sanity checks",
        COLORS["plan"], size=4.8)
    arrow(ax, (0.46, 0.87), (0.46, 0.81))
    arrow(ax, (0.46, 0.71), (0.46, 0.62))
    arrow(ax, (0.16, 0.53), (0.20, 0.53))
    arrow(ax, (0.72, 0.575), (0.82, 0.575), "events", dy=0.035, size=4.5)
    arrow(ax, (0.82, 0.48), (0.72, 0.48), "prewarm", dy=-0.035, size=4.5)
    arrow(ax, (0.46, 0.43), (0.46, 0.36))
    arrow(ax, (0.46, 0.27), (0.46, 0.23))
    arrow(ax, (0.46, 0.14), (0.46, 0.10))
    return fig


DIAGRAMS = {"system_overview": system_overview, "timeline_policies": timeline_policies,
            "emulator_pipeline": emulator_pipeline}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="paper/generated/diagrams")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, build in DIAGRAMS.items():
        fig = build()
        for ext in ("pdf", "png"):
            fig.savefig(out / f"{name}.{ext}", dpi=200, bbox_inches="tight")
            print(f"wrote {out / f'{name}.{ext}'}")
        plt.close(fig)


if __name__ == "__main__":
    main()
