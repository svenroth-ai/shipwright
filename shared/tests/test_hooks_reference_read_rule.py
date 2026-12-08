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
        "before changing a hook, a pipeline phase, a phase validator or between-phase action, "
        "or what a plugin reads or writes",
        # how
        "list its headings (search for lines starting `##`)",
        "read every section the change touches",
        "search it for the changed file's name",
        "page through very large sections",
        # the update duty stays
        "MUST update it in the same diff",
    ):
        assert phrase in rule, f"{name}: the read rule lost {phrase!r}"


@pytest.mark.covers("FR-01.11/AC135")
@pytest.mark.parametrize("name", ["CLAUDE.md", "AGENTS.md"])
def test_nothing_tells_the_reader_to_read_the_whole_reference_first(name: str) -> None:
    flat = " ".join((REPO_ROOT / name).read_text(encoding="utf-8").split())

    assert "ALWAYS read it first" not in flat


@pytest.mark.covers("FR-01.11/AC135")
def test_the_headings_the_rule_tells_a_reader_to_search_for_exist() -> None:
    doc = (REPO_ROOT / "docs" / "hooks-and-pipeline.md").read_text(encoding="utf-8")

    assert sum(line.startswith("##") for line in doc.splitlines()) > 50


@pytest.mark.covers("FR-01.11/AC135")
def test_claude_md_stays_within_its_line_limit() -> None:
    assert len((REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8").splitlines()) <= 200
