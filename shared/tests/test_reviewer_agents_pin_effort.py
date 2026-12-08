"""The five Claude reviewer agents pin their effort (harness audit 2026-12-08, M1).

A subagent on another model than the session does not inherit the session's level.
The pin is a default: a per-call effort or ``CLAUDE_CODE_EFFORT_LEVEL`` still wins.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
REVIEWERS = (
    "plugins/shipwright-build/agents/spec-reviewer.md",
    "plugins/shipwright-build/agents/code-reviewer.md",
    "plugins/shipwright-build/agents/doubt-reviewer.md",
    "plugins/shipwright-plan/agents/opus-plan-reviewer.md",
    "plugins/shipwright-plan/agents/architecture-internal-reviewer.md",
)


@pytest.mark.covers("FR-01.11/AC143")
@pytest.mark.parametrize("agent", REVIEWERS)
def test_reviewer_frontmatter_pins_medium_effort(agent):
    text = (REPO / agent).read_text(encoding="utf-8")
    frontmatter = text.split("---", 2)[1]
    assert re.findall(r"^effort:\s*(\S+)\s*$", frontmatter, re.M) == ["medium"]
