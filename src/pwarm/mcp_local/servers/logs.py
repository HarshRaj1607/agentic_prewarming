"""Log analyzer server over the bundled sample log (synthetic, deterministic)."""
from collections import Counter

from mcp.server.fastmcp import FastMCP

from pwarm.mcp_local._common import DATA

mcp = FastMCP("logs")


def _rows() -> list[list[str]]:
    lines = (DATA / "sample.log").read_text(encoding="utf-8").splitlines()
    return [ln.split(" ", 2) for ln in lines if ln.strip()]


@mcp.tool()
def parse_log() -> dict:
    """Report line count and the first and last timestamps of the log."""
    rows = _rows()
    return {"lines": len(rows), "first": rows[0][0], "last": rows[-1][0]}


@mcp.tool()
def count_by_level() -> dict:
    """Count log lines per level (INFO, WARN, ERROR)."""
    return dict(Counter(r[1] for r in _rows()))


@mcp.tool()
def find_errors(limit: int = 5) -> list[str]:
    """Return up to `limit` ERROR lines, oldest first."""
    return [" ".join(r) for r in _rows() if r[1] == "ERROR"][:limit]


if __name__ == "__main__":
    mcp.run()
