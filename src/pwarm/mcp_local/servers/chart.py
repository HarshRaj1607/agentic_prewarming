"""Visualization server: writes simple SVG charts under runs/charts, returns the path."""
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("chart")
OUT = Path("runs") / "charts"  # runs/ is git-ignored
W, H, PAD = 400, 240, 30


def _save(title: str, body: str) -> str:
    name = "".join(c if c.isalnum() else "_" for c in title.lower())[:40] or "chart"
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.svg"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">'
           f'<text x="{PAD}" y="15">{title}</text>{body}</svg>')
    path.write_text(svg, encoding="utf-8")
    return str(path)


@mcp.tool()
def make_bar_chart(title: str, labels: list[str], values: list[float]) -> str:
    """Draw a bar chart as an SVG file and return its path."""
    if len(labels) != len(values) or not values:
        raise ValueError("labels and values must be the same non-zero length")
    top = max(values) or 1.0
    step = (W - 2 * PAD) / len(values)
    bars = ""
    for i, (label, v) in enumerate(zip(labels, values)):
        h = v / top * (H - 2 * PAD)
        bars += (f'<rect x="{PAD + i * step:.1f}" y="{H - PAD - h:.1f}" '
                 f'width="{step * 0.8:.1f}" height="{h:.1f}"/>'
                 f'<text x="{PAD + i * step:.1f}" y="{H - 10}" font-size="9">{label}</text>')
    return _save(title, bars)


@mcp.tool()
def make_line_chart(title: str, values: list[float]) -> str:
    """Draw a line chart of values in order as an SVG file and return its path."""
    if len(values) < 2:
        raise ValueError("need at least two values")
    lo, span = min(values), (max(values) - min(values)) or 1.0
    pts = " ".join(f"{PAD + i * (W - 2 * PAD) / (len(values) - 1):.1f},"
                   f"{H - PAD - (v - lo) / span * (H - 2 * PAD):.1f}"
                   for i, v in enumerate(values))
    return _save(title, f'<polyline fill="none" stroke="black" points="{pts}"/>')


if __name__ == "__main__":
    mcp.run()
