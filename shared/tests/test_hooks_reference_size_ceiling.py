"""docs/hooks-and-pipeline.md has a size ceiling, so it stays a reference of what is in force
(iterate-2026-12-08-c4-hooks-doc-shorten)."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
REFERENCE = REPO_ROOT / "docs" / "hooks-and-pipeline.md"
# 3 to 4% above the size after both halves were cut (596,309 before the second cut, 452,085 after). Do not
# raise it to make room for history or reasons: those belong in decision records and git.
CEILING_BYTES = 465_000


def _over_ceiling(path: Path) -> str | None:
    """The failure message, or None. Line endings are normalised so every platform measures alike."""
    size = len(path.read_text(encoding="utf-8").encode("utf-8"))
    if size <= CEILING_BYTES:
        return None
    return (
        f"{path.name} is {size} bytes, over its ceiling of {CEILING_BYTES}. State what is in force; "
        "history and reasons belong in the decision records and git. Remove those first; raise the "
        "ceiling only with a stated reason in the same diff, after shortening nearby text first."
    )


@pytest.mark.covers("FR-01.11/AC144")
def test_the_reference_stays_under_its_ceiling() -> None:
    assert _over_ceiling(REFERENCE) is None


@pytest.mark.covers("FR-01.11/AC144")
def test_an_over_long_reference_is_reported(tmp_path: Path) -> None:
    too_long = tmp_path / "hooks-and-pipeline.md"
    too_long.write_bytes(b"x" * (CEILING_BYTES + 1))

    message = _over_ceiling(too_long)

    assert message is not None
    assert str(CEILING_BYTES + 1) in message and str(CEILING_BYTES) in message
    assert "decision records" in message


@pytest.mark.covers("FR-01.11/AC144")
def test_windows_line_endings_do_not_count_twice(tmp_path: Path) -> None:
    crlf = tmp_path / "hooks-and-pipeline.md"
    crlf.write_bytes(b"x\r\n" * (CEILING_BYTES // 2))

    assert _over_ceiling(crlf) is None
