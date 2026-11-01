"""The checker itself must fail on bad rows (SPEC S0: 'a test fails if any row lacks these')."""
import test_constants as tc


def check(row):
    """Return True if a row passes the same rules as the real tests."""
    if ("value" in row) == ("range" in row):
        return False
    if not all(row.get(k) for k in tc.REQUIRED):
        return False
    if row["evidence"] not in tc.EVIDENCE:
        return False
    return not (row["evidence"] == "assumption" and row.get("swept") is not True)


GOOD = {"value": 1, "unit": "ms", "source_url": "u", "accessed": "2026-11-01",
        "evidence": "vendor_doc"}


def test_good_row_passes():
    assert check(GOOD)


def test_missing_field_fails():
    for key in tc.REQUIRED:
        assert not check({k: v for k, v in GOOD.items() if k != key})


def test_unswept_assumption_fails():
    assert not check({**GOOD, "evidence": "assumption"})
