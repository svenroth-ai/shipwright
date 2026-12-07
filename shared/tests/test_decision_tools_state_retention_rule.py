"""The tools that record a decision say what is not one (FR-01.11/AC116)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from lib.adr_retention import RETENTION_RULE
from tools import write_decision_log

pytestmark = pytest.mark.covers("FR-01.11/AC116")

_TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"


@pytest.mark.parametrize("tool", ["write_decision_drop.py", "write_decision_log.py"])
def test_the_help_states_what_is_not_a_decision(tool, tmp_path):
    run = subprocess.run([sys.executable, str(_TOOLS / tool), "--help"], cwd=tmp_path,
                         capture_output=True, text=True, encoding="utf-8",
                         env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert run.returncode == 0, run.stderr
    # argparse wraps the epilog, also inside "--rationale": compare without any whitespace.
    assert "".join(RETENTION_RULE.split()) in "".join(run.stdout.split())


def test_the_rule_names_the_finished_work_and_the_way_to_record_it():
    for phrase in ("file split", "size-check baseline", "campaign wrap-up", "wording", "is not a decision",
                   "users or callers feel", "pinning a dependency, IS a decision", "one sentence per field"):
        assert phrase in RETENTION_RULE


def test_the_log_writer_help_in_process(monkeypatch, capsys):
    # The subprocess runs above are invisible to diff coverage.
    monkeypatch.setattr(sys, "argv", ["write_decision_log.py", "--help"])
    with pytest.raises(SystemExit) as stop:
        write_decision_log.main()
    assert stop.value.code == 0
    assert "".join(RETENTION_RULE.split()) in "".join(capsys.readouterr().out.split())
