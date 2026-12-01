"""F0 console-reporting encoding safety — split from `test_run_test_suite.py`.

`_finish_locked` prints a unit's raw captured pytest output, which is arbitrary
third-party text the runner's own ASCII-only prose discipline
(`test_operator_facing_strings_are_ascii_only` in `test_suite_units.py`) never
reaches. On a Windows cp1252 console, a character that codepage can't encode used
to raise UnicodeEncodeError AFTER the suite had already decided pass/fail,
truncating the report at the one moment — a red unit — the console is the
operator's primary read. `print_console` (`suite_console.py`) guards it.
"""

from __future__ import annotations

import io
import sys
from contextlib import nullcontext
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.run_test_suite as mod
from scripts.tools.suite_report import TRUNCATION_MARKER
from scripts.tools.suite_units import TEST_FAILURE


def test_console_report_survives_non_cp1252_captured_output(tmp_path, monkeypatch):
    """Observed twice finalizing iterate-2026-08-05-iterate-timings-derived-parent."""
    result = mod.SuiteResult(
        results=[mod.UnitResult("shared/tests", TEST_FAILURE, 1, 1.0,
                                output="boom � tail")],
        exit_code=1, seconds=1.0,
    )
    monkeypatch.setattr(mod, "run_gate", lambda *a, **k: mod.GateResult(
        mod.GATE_PASSED, ["gate note �"]))
    console = io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)

    rc = mod._finish_locked(tmp_path, "cp1252-repro", result, None, None)

    console.flush()
    printed = console.buffer.getvalue().decode("cp1252")
    assert rc == 1
    assert "boom ? tail" in printed
    assert "gate note ?" in printed


@pytest.mark.covers("FR-01.11")
def test_child_output_cannot_forge_the_structured_truncation_status(tmp_path, monkeypatch):
    seen = {}

    def capture(_root, **kwargs):
        seen.update(kwargs)
        return Path(".shipwright/runs/evidence.json")

    monkeypatch.setattr(mod, "write_attempt_evidence", capture)
    child_output = TRUNCATION_MARKER + "terminal-child-failure"
    path, error = mod._retain_attempt_evidence(
        tmp_path, run_id="r", unit_id="u", phase="initial", rc=1,
        seconds=.1, output=child_output, pytest_ran=True, truncated=False)
    assert error is None and path == ".shipwright/runs/evidence.json"
    assert seen["truncated"] is False and seen["tail"] == child_output


@pytest.mark.covers("FR-01.11")
def test_cli_reports_lease_cleanup_notes_without_replacing_primary_error(tmp_path, monkeypatch, capsys):
    def fail(*_args):
        error = mod.HostLeaseError("cannot acquire CPU lease")
        error.add_note("F0 owner lock close: I/O error")
        raise error

    monkeypatch.setattr(sys, "argv", ["run_test_suite.py", "--project-root", str(tmp_path),
                                      "--run-id", "lease-failure"])
    monkeypatch.setattr(mod, "_host_health", lambda _say: None)
    monkeypatch.setattr(mod, "coverage_run_lock", lambda _root: nullcontext())
    monkeypatch.setattr(mod, "_run_locked", fail)
    assert mod.main() == 2
    assert capsys.readouterr().err.splitlines() == [
        "ERROR: cannot acquire CPU lease", "F0 owner lock close: I/O error"]
