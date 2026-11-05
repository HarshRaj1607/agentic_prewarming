"""Layout helper: one function per tool server (the FAME default, used by all_separate)."""
from pwarm.emu.types import FunctionSpec, Layout


def all_separate_layout(tools: list[str], server_memory_mb: dict[str, int]) -> Layout:
    """Tools are written server.tool; the function id is the server name."""
    by_server: dict[str, set[str]] = {}
    for t in tools:
        by_server.setdefault(t.split(".", 1)[0], set()).add(t)
    return {s: FunctionSpec(s, frozenset(ts), server_memory_mb[s])
            for s, ts in sorted(by_server.items())}
