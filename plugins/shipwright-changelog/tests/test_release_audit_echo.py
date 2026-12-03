"""A green release shows the release audit's failure line (operator decision 2026-12-03: visible, never blocking).

``verify-evidence`` exits 0 when the audit finds failures, and ``release.py`` echoed a command's stderr only on a
non-zero exit, so the line sat unseen inside the JSON. Only the audit's own line is echoed, nothing else.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.covers("FR-01.10")

import release  # noqa: E402


def _payload(stderr: str, exit_code: int = 0, key: str = "verify-evidence") -> dict:
    return {"commands": [{"key": key, "exit": exit_code, "stderr": stderr, "stdout": ""}]}


def test_a_successful_verify_evidence_shows_only_the_audit_line(capsys):
    release._echo_stderr(_payload("uv noise\n[compliance] release audit: 2 failing finding(s); 1 item(s) written to x. The release is NOT blocked by them; fix or triage them.\nmore noise\n"))
    err = capsys.readouterr().err
    assert "2 failing finding(s)" in err and "noise" not in err


def test_other_successful_commands_stay_quiet(capsys):
    release._echo_stderr(_payload("[compliance] release audit: 2 failing finding(s)", key="verify-manifests"))
    assert capsys.readouterr().err == ""


def test_a_failed_verify_evidence_still_shows_all_of_its_stderr(capsys):
    release._echo_stderr(_payload("boom\nsecond line", exit_code=1))
    err = capsys.readouterr().err
    assert "boom" in err and "second line" in err
