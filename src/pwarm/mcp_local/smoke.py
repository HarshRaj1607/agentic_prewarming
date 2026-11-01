"""Smoke test: start each local MCP server over stdio and call every tool once.

Run with `make mcp-smoke`. Exit code 0 only if every tool in config/apps.yaml and every
tool the servers expose were called successfully.
"""
import asyncio
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVERS = ["calc", "logs", "papers", "rag", "chart"]

# One sample call per tool: (server, tool) -> arguments
SAMPLE_CALLS = {
    ("calc", "evaluate_expression"): {"expression": "(3 + 4) * 2"},
    ("calc", "statistics_summary"): {"values": [1.0, 2.0, 3.0, 10.0]},
    ("calc", "unit_convert"): {"value": 5400.0, "from_unit": "s", "to_unit": "h"},
    ("logs", "parse_log"): {},
    ("logs", "count_by_level"): {},
    ("logs", "find_errors"): {"limit": 3},
    ("papers", "search_papers"): {"query": "cold start serverless"},
    ("papers", "get_abstract"): {"paper_id": "syn-002"},
    ("rag", "retrieve_passages"): {"query": "plan tools actor"},
    ("rag", "summarize_passages"): {"text": "First one. Second one. Third one.",
                                    "max_sentences": 2},
    ("chart", "make_bar_chart"): {"title": "smoke bar", "labels": ["a", "b"], "values": [1, 2]},
    ("chart", "make_line_chart"): {"title": "smoke line", "values": [1, 3, 2]},
}


async def smoke_server(name: str) -> list[tuple[str, bool, float, str]]:
    """Return (tool, ok, ms, note) for every tool the server lists."""
    params = StdioServerParameters(command=sys.executable,
                                   args=["-m", f"pwarm.mcp_local.servers.{name}"])
    results = []
    async with (stdio_client(params) as (read, write),
                ClientSession(read, write) as session):
        await session.initialize()
        for tool in (await session.list_tools()).tools:
            args = SAMPLE_CALLS.get((name, tool.name))
            if args is None:
                results.append((tool.name, False, 0.0, "no sample call defined"))
                continue
            t0 = time.perf_counter()
            res = await session.call_tool(tool.name, args)
            ms = (time.perf_counter() - t0) * 1000
            text = res.content[0].text[:60] if res.content else ""
            results.append((tool.name, not res.isError, ms, text.replace("\n", " ")))
    return results


async def main() -> int:
    failures = total = 0
    for name in SERVERS:
        for tool, ok, ms, note in await smoke_server(name):
            total += 1
            failures += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}.{tool:<22} {ms:7.1f} ms  {note}")
    print(f"{total - failures}/{total} tools ok across {len(SERVERS)} servers")
    return 1 if failures or total < 12 else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
