"""U2c: a repo with NO remote must not go red (real git, in-process; git is the only subprocess).

The F11 check and the F12 level report read the trunk. Without ``origin`` (a local-only ``main``) no trunk name is
corroborated: an iterate that adds only assumption elements, or touches no intent at all, must stay green.
"""

from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, never shadowing scripts/tools)
from _intent_question_helpers import load_cli, make_doc  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_parser import format_intent

pytestmark = pytest.mark.covers("FR-01.11/AC69")  # the confirmation check joins the one set of finishing checks


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-C", str(root), *argv],
                          capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout.strip()


def _repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    _git(tmp_path, "add", "README.md")
    _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feature")
    return tmp_path


def test_a_remoteless_repo_with_only_assumption_elements_stays_green(tmp_path):
    from tools.verifiers import intent_confirmation_check as chk
    root = _repo(tmp_path)
    path = root / ic.INTENT_REL
    path.parent.mkdir(parents=True)
    path.write_text(format_intent(make_doc(caps=("Take a description to a deployed app.",))), encoding="utf-8", newline="\n")
    _git(root, "add", ic.INTENT_REL)
    _git(root, "commit", "-q", "-m", "intent as assumption")
    res = chk.check_intent_confirmation(root, "r", _git(root, "rev-parse", "HEAD"))
    assert res.ok is True, res.detail


def test_a_remoteless_empty_commit_without_intent_stays_green_and_f12_says_not_applicable(tmp_path):
    from tools.verifiers import intent_confirmation_check as chk
    root = _repo(tmp_path)
    _git(root, "commit", "-q", "--allow-empty", "-m", "nothing")
    assert chk.check_intent_confirmation(root, "r", _git(root, "rev-parse", "HEAD")).ok is not False
    cli = load_cli("intent_change_report")
    out = io.BytesIO()
    assert cli.main(["level", "--base-ref", "origin/main", "--project-root", str(root)], out=out) == 0      # no origin, no intent.md
    assert "not applicable" in out.getvalue().decode()
