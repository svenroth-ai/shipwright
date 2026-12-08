"""Design gates that read git: uploads, iteration, boundary, CLI (split from ``test_check_design_gates.py``)."""

import subprocess
import sys

import pytest

from .test_check_design_gates import (  # noqa: E402
    SCRIPT,
    _git,
    _git_init,
    run_gates,
    _problems,
)
from .test_check_design_gates import project as _project

project = _project  # the fixture, re-exported so pytest finds it in this module


# --- uploads (#8) --------------------------------------------------------------


def test_uploads_passes_without_git(project):
    assert run_gates(project, "uploads")[0] == 0


@pytest.mark.covers("FR-01.04/AC09")
def test_a_modified_upload_fails(project):
    _git_init(project)
    upload = project / ".shipwright" / "designs" / "uploads" / "brand.md"
    upload.write_text("x\n", encoding="utf-8")
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", "add upload")
    upload.write_text("changed\n", encoding="utf-8")
    code, out = run_gates(project, "uploads")
    assert code == 1
    assert "brand.md" in _problems(out, "uploads")[0]


# --- iteration (#9) --------------------------------------------------------


ROUND_FILE = (
    "# Design Feedback — Round 1\n\n"
    "## 01-auth\n\n"
    "### #1 Login — CHANGES\n\n"
    "**File:** screens/01-login.html  \n"
    "**FRs:** FR-01.01\n\n---\n\n"
)


# round-related regression tests (usage error, all-gate exemption) live in
# test_check_design_gates_tier3_review.py — kept out of this file's budget.


def test_a_flagged_screen_left_untouched_fails(project, tmp_path):
    _git_init(project)
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", "init")
    round_path = tmp_path / "design-feedback-round1.md"
    round_path.write_text(ROUND_FILE, encoding="utf-8")
    code, out = run_gates(project, "iteration", round_path=round_path)
    assert code == 1
    assert "01-login.html" in _problems(out, "iteration")[0]


def test_a_flagged_screen_actually_touched_passes(project, tmp_path):
    _git_init(project)
    _git(project, "add", "-A")
    _git(project, "commit", "-q", "-m", "init")
    (project / ".shipwright" / "designs" / "screens" / "01-login.html").write_text(
        "<!-- Requirements: FR-01.01 -->\n<html>revised</html>", encoding="utf-8"
    )
    round_path = tmp_path / "design-feedback-round1.md"
    round_path.write_text(ROUND_FILE, encoding="utf-8")
    assert run_gates(project, "iteration", round_path=round_path)[0] == 0


# --- boundary (#11) --------------------------------------------------------


def test_boundary_passes_without_git(project):
    assert run_gates(project, "boundary")[0] == 0


@pytest.mark.covers("FR-01.04/AC12")
def test_boundary_fails_on_a_production_path(project):
    _git_init(project)
    src = project / "src"
    src.mkdir()
    (src / "app.py").write_text("print('hi')\n", encoding="utf-8")
    code, out = run_gates(project, "boundary")
    assert code == 1
    assert any("src/app.py" in p for p in _problems(out, "boundary"))


def test_the_shared_verifier_import_resolves_after_the_own_lib_loader_runs(project):
    """ADR-045 regression (external plan review, e1-checks-plan-design): the
    module-level ``from tools.verifiers.design_checks import ...`` in
    check-design-gates.py must resolve the SHARED ``lib`` package (for
    ``lib.adr_headers`` etc.), not this plugin's own — verified by actually
    running the fr-coverage gate, which only succeeds if that import chain
    is intact end to end (not just import-without-crashing)."""
    code, out = run_gates(project, "fr-coverage")
    assert code == 0, out


def test_the_cli_is_independent_of_the_caller_s_working_directory(project, tmp_path):
    """External plan review flagged that review-loop.md invokes this CLI as
    part of an operator-facing workflow — confirm it does not silently rely
    on an inherited cwd (every path argument is explicit, and boundary_gate
    uses ``git -C``, not the process cwd)."""
    unrelated_cwd = tmp_path / "somewhere-else"
    unrelated_cwd.mkdir()
    cmd = [sys.executable, SCRIPT, "--project-root", str(project), "--gate", "tokens"]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(unrelated_cwd))
    assert proc.returncode == 0, proc.stderr


def test_gate_selection_runs_only_what_was_asked_for(project):
    assert [g["gate"] for g in run_gates(project, "tokens")[1]["gates"]] == ["tokens"]
    assert [g["gate"] for g in run_gates(project, "all")[1]["gates"]] == [
        "fr-coverage", "tokens", "flows", "chrome", "standalone",
        "uploads", "iteration", "boundary",
    ]
