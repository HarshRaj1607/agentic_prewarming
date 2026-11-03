"""Keeps one stdio session open per local MCP server and routes tool calls to them.

The LLM sees tool names as `server__tool` (the API forbids dots). Traces use `server.tool`,
the same spelling as config/apps.yaml.
"""
import sys
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from pwarm.mcp_local.smoke import SERVERS

MAX_RESULT_CHARS = 4000  # keeps a runaway tool result from inflating LLM input cost


def to_api_name(dotted: str) -> str:
    return dotted.replace(".", "__")


def to_trace_name(api_name: str) -> str:
    return api_name.replace("__", ".", 1)


class McpPool:
    async def __aenter__(self):
        self._stack = AsyncExitStack()
        self._sessions: dict[str, ClientSession] = {}
        self._tools: dict[str, dict] = {}  # api_name -> Anthropic tool definition
        for name in SERVERS:
            params = StdioServerParameters(command=sys.executable,
                                           args=["-m", f"pwarm.mcp_local.servers.{name}"])
            read, write = await self._stack.enter_async_context(stdio_client(params))
            session = await self._stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self._sessions[name] = session
            for t in (await session.list_tools()).tools:
                api_name = f"{name}__{t.name}"
                self._tools[api_name] = {"name": api_name, "description": t.description or "",
                                         "input_schema": t.inputSchema}
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    def tools_for(self, dotted_names: list[str]) -> list[dict]:
        return [self._tools[to_api_name(n)] for n in dotted_names]

    async def call(self, api_name: str, args: dict) -> tuple[str, bool]:
        """Return (result text, ok). Errors become ok=False text, never exceptions."""
        server = api_name.split("__", 1)[0]
        session = self._sessions.get(server)
        if session is None or api_name not in self._tools:
            return f"unknown tool {api_name}", False
        try:
            res = await session.call_tool(api_name.split("__", 1)[1], args)
        except Exception as e:  # noqa: BLE001  protocol-level failure, e.g. bad arguments
            return f"tool error: {e}", False
        text = "\n".join(c.text for c in res.content if getattr(c, "text", None))
        return text[:MAX_RESULT_CHARS], not res.isError
