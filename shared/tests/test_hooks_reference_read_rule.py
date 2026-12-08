"""The root instructions treat docs/hooks-and-pipeline.md as a reference to look up, not a
document to read whole first (iterate-2026-12-08-c3-hooks-doc-sections)."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HEADING = "### Hooks & Pipeline Reference"


def _rule(name: str) -> str:
    text = (REPO_ROOT / name).read_text(encoding="utf-8")
    assert text.count(HEADING) == 1, f"{name}: expected exactly one {HEADING!r}"
    return " ".join(text.split(HEADING, 1)[1].split("\n### ", 1)[0].split())


@pytest.mark.covers("FR-01.11/AC135")
@pytest.mark.parametrize("name", ["CLAUDE.md", "AGENTS.md"])
def test_the_rule_says_when_and_how_to_look_the_reference_up(name: str) -> None:
    rule = _rule(name)

    for phrase in (
        "to look up, not to read first",
        # when
        "before any change under `plugins/`, `shared/`, `scripts/` or `.github/workflows/`",
        # how
        "search it for the name of every file you change and read each section with a hit",
        "use the headings (lines starting `##`) to find sections that name no file",
        "Page through large sections",
        "a hit on a very long line shows only its number: read that line, take the nearest heading above",
        # the update duty stays
        "or changing what a plugin reads or writes means you MUST update it in the same diff",
    ):
        assert phrase in rule, f"{name}: the read rule lost {phrase!r}"


@pytest.mark.covers("FR-01.11/AC135")
@pytest.mark.parametrize("name", ["CLAUDE.md", "AGENTS.md"])
def test_nothing_tells_the_reader_to_read_the_whole_reference_first(name: str) -> None:
    flat = " ".join((REPO_ROOT / name).read_text(encoding="utf-8").split())

    assert "ALWAYS read it first" not in flat


@pytest.mark.covers("FR-01.11/AC135")
def test_claude_md_stays_within_its_line_limit() -> None:
    # The 200 comes from compliance audit F6: _CLAUDE_MD_LINE_CAP in
    # plugins/shipwright-compliance/scripts/audit/group_f.py.
    assert len((REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines()) <= 200
