"""The skill text asks no optional questions in a session (FR-01.18/AC01, finding F-13).

The grading script has no input that takes the answer to an extra question (no flag, no stdin), so
a question on top of the run had nowhere to put its answer. The skill text drops the two optional
questions and the promise of stamped answers and of an override mode, and says so.
"""

from __future__ import annotations

import argparse
import inspect
from pathlib import Path

import pytest

import grade

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_SKILL = Path(__file__).resolve().parents[1] / "skills/grade/SKILL.md"


def _section(heading: str) -> str:
    text = _SKILL.read_text(encoding="utf-8")
    start = text.index(f"\n## {heading}")
    end = text.find("\n## ", start + 1)
    return " ".join((text[start:] if end == -1 else text[start:end]).split())


def test_session_asks_no_optional_questions():
    section = _section("Interactive vs standalone")
    assert "asks **no optional questions**" in section, "the interactive paragraph no longer says a session asks no optional questions"


def test_no_optional_question_or_answer_stamp_is_offered_anywhere_in_the_skill_text():
    flat = " ".join(_SKILL.read_text(encoding="utf-8").split()).lower()
    for gone in ("at most two", "clarifying", "provenance-stamped", "override mode", "run-tests", "point at?"):
        assert gone not in flat, f"the skill text still offers an optional question or its answer stamp: {gone!r}"


def test_the_command_has_no_input_for_an_answer(monkeypatch):
    seen = []
    real = argparse.ArgumentParser.parse_args

    def record(self, *args, **kwargs):
        seen.append(self)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", record)
    grade._parse_args(["."])
    options = {flag for action in seen[0]._actions for flag in action.option_strings}
    assert options == {"-h", "--help", "--format", "--allow-network", "--allow-network-private", "--no-clone"}, (
        "the command has a new input: decide whether a session may ask a question for it, then change this test")
    source = inspect.getsource(grade)
    assert "stdin" not in source and "input(" not in source, "the command now reads input: the questions can come back"
