"""Fixtures of the golden tests: each scenario is played once per test module run."""

from __future__ import annotations

import pytest

from .scenarios import SCENARIOS, Outcome, play


@pytest.fixture(scope="module")
def outcome_of(tmp_path_factory):
    """``outcome_of("S1")`` plays the scenario in its own fresh world and keeps the result."""
    played: dict[str, Outcome] = {}

    def get(sid: str) -> Outcome:
        if sid not in played:
            played[sid] = play(SCENARIOS[sid], tmp_path_factory.mktemp(sid) / "world")
        return played[sid]

    return get
