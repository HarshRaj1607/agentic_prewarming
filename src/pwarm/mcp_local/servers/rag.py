"""Retrieval server: term-overlap passage search and extractive shortening."""
import re

from mcp.server.fastmcp import FastMCP

from pwarm.mcp_local._common import load_papers, words

mcp = FastMCP("rag")


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text.strip())


def _passages() -> list[tuple[str, str]]:
    """One passage per sentence of each abstract, tagged with the paper id."""
    return [(p["id"], s) for p in load_papers() for s in _sentences(p["abstract"])]


@mcp.tool()
def retrieve_passages(query: str, top_k: int = 3) -> list[dict]:
    """Return the top_k sentences that best overlap the query words."""
    q = set(words(query))
    scored = sorted((-len(q & set(words(s))), pid, s) for pid, s in _passages())
    return [{"paper_id": pid, "text": s} for score, pid, s in scored[:top_k] if score]


@mcp.tool()
def summarize_passages(text: str, max_sentences: int = 2) -> str:
    """Shorten text by keeping its first max_sentences sentences (extractive, no LLM)."""
    return " ".join(_sentences(text)[:max_sentences])


if __name__ == "__main__":
    mcp.run()
