"""Tiny .env loader. Real environment variables win over the file."""
import os
from pathlib import Path


def load_env(path: str | Path = ".env") -> None:
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        # strip spaces and one pair of quotes: `KEY= "value"` is common in hand-edited files
        value = value.strip().strip("\"'")
        os.environ.setdefault(key.strip(), value)
