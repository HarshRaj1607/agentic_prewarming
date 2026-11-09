"""Layout helper: one function per tool server (the FAME default, used by all_separate)."""
from pwarm.emu.types import FunctionSpec, Layout


def all_separate_layout(tools: list[str], server_memory_mb: dict[str, int]) -> Layout:
    """Tools are written server.tool; the function id is the server name."""
    by_server: dict[str, set[str]] = {}
    for t in tools:
        by_server.setdefault(t.split(".", 1)[0], set()).add(t)
    return {s: FunctionSpec(s, frozenset(ts), server_memory_mb[s])
            for s, ts in sorted(by_server.items())}


def merged_function(fid: str, tools: list[str], server_memory_mb: dict[str, int],
                    app: str | None = None) -> FunctionSpec:
    """One function holding several tools. Memory is the largest member server's (SPEC 2.4).
    Pass app to tie it to one application (all_merged keeps one function per app)."""
    return FunctionSpec(fid, frozenset(tools),
                        max(server_memory_mb[t.split(".", 1)[0]] for t in tools), app)
