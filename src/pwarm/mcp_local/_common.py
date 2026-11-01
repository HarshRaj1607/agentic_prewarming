"""Small helpers shared by the local MCP servers."""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data"


def load_papers() -> list[dict]:
    return json.loads((DATA / "papers.json").read_text(encoding="utf-8"))["papers"]


def words(text: str) -> list[str]:
    return "".join(c.lower() if c.isalnum() else " " for c in text).split()
