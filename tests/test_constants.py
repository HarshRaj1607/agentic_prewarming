"""Every constant must say where it came from, and guesses must be swept."""
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parents[1] / "config" / "constants.yaml"
EVIDENCE = {"published_number", "vendor_doc", "assumption"}
REQUIRED = ("unit", "source_url", "accessed", "evidence")


def load_rows():
    return yaml.safe_load(PATH.read_text(encoding="utf-8"))["constants"]


def test_rows_exist():
    assert len(load_rows()) > 0


def test_every_row_has_required_fields():
    for name, row in load_rows().items():
        assert ("value" in row) != ("range" in row), f"{name}: need exactly one of value/range"
        for key in REQUIRED:
            assert row.get(key), f"{name}: missing {key}"
        assert row["evidence"] in EVIDENCE, f"{name}: bad evidence {row['evidence']!r}"


def test_assumptions_are_swept():
    for name, row in load_rows().items():
        if row["evidence"] == "assumption":
            assert row.get("swept") is True, f"{name}: assumption not marked swept"
            assert "range" in row, f"{name}: swept assumption needs a range"


def test_grid_sizes():
    rows = load_rows()
    assert len(rows["cold_start_ms"]["range"]) >= 4
    assert len(rows["keep_alive_s"]["range"]) >= 3
