"""Paper search server over a small synthetic abstract set (not real papers)."""
from mcp.server.fastmcp import FastMCP

from pwarm.mcp_local._common import load_papers, words

mcp = FastMCP("papers")


@mcp.tool()
def search_papers(query: str, limit: int = 3) -> list[dict]:
    """Find papers whose title or abstract share words with the query. Returns id and title."""
    q = set(words(query))
    scored = []
    for p in load_papers():
        score = len(q & set(words(p["title"] + " " + p["abstract"])))
        if score:
            scored.append((-score, p["id"], p["title"]))
    return [{"id": i, "title": t} for _, i, t in sorted(scored)[:limit]]


@mcp.tool()
def get_abstract(paper_id: str) -> str:
    """Return the abstract of a paper id such as 'syn-002'."""
    for p in load_papers():
        if p["id"] == paper_id:
            return p["abstract"]
    raise ValueError(f"unknown paper id {paper_id}")


if __name__ == "__main__":
    mcp.run()
