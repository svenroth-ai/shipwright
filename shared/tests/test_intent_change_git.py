"""U2c: the F11 check and F12 report against REAL git in tmp repos (git is the only subprocess).

Green side: a repo with no remote must not go red for work that has nothing to verify. Red side: the same repo must still
refuse a removed or demoted confirmed element, and "not applicable" must come from history, never from the commit's own tree.
"""

from __future__ import annotations

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, never shadowing scripts/tools)
from _intent_question_helpers import load_cli, make_doc, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_parser import format_intent
from lib.intent_question import group_questions

pytestmark = pytest.mark.covers("FR-01.11/AC69")  # the confirmation check joins the one set of finishing checks

_LEAK = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
_CAP = "Take a description to a deployed app."


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch):
    """Neither the operator's git settings nor a hook-provided repository may reach the verifier or these helpers."""
    for name in _LEAK:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=",
                           "-C", str(root), *argv], capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout.strip()


def _repo(root: Path, trunk: str = "main") -> Path:
    _git(root, "init", "-q", "-b", trunk)
    (root / "README.md").write_text("x\n", encoding="utf-8")
    _git(root, "add", "README.md")
    _git(root, "commit", "-q", "-m", "base")
    return root


def _doc(status: str, *, caps=(_CAP,)):
    doc = make_doc(caps=caps)
    for key in ("intent", "non_goals", "capabilities", "scenarios"):
        for el in doc[key]:
            el["status"] = status
    return doc


def _write_intent(root: Path, doc: dict) -> None:
    path = root / ic.INTENT_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_intent(doc), encoding="utf-8", newline="\n")


def _answer(root: Path, doc: dict) -> None:
    """A real, verified record of an accept for every capability question of ``doc`` (what the hook would write)."""
    qs = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "capabilities")
    recs = records_for(qs, format_intent(doc), {q["question"]: "Accept" for q in qs})
    assert recs and all(r["verified"] for r in recs)
    ic.append_records(root, "s1", "t1", recs)


def _commit(root: Path, msg: str) -> str:
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "--allow-empty", "-m", msg)
    return _git(root, "rev-parse", "HEAD")


def _check(root: Path, sha: str):
    from tools.verifiers import intent_confirmation_check as chk
    return chk.check_intent_confirmation(root, "r", sha)


def test_a_remoteless_repo_with_only_assumption_elements_stays_green(tmp_path):
    root = _repo(tmp_path)
    _git(root, "checkout", "-q", "-b", "feature")
    _write_intent(root, _doc("assumption"))
    res = _check(root, _commit(root, "intent as assumption"))
    assert res.ok is True, res.detail


def test_a_remoteless_empty_commit_without_intent_stays_green_and_f12_says_not_applicable(tmp_path):
    root = _repo(tmp_path)
    _git(root, "checkout", "-q", "-b", "feature")
    assert _check(root, _commit(root, "nothing")).ok is not False
    out = io.BytesIO()
    assert load_cli("intent_change_report").main(["level", "--base-ref", "origin/main", "--project-root", str(root)], out=out) == 0      # no origin, no intent.md
    assert '"base": "unresolved"' in out.getvalue().decode() and "not applicable" in out.getvalue().decode()


def test_red_a_remoteless_branch_that_removes_a_confirmed_cap_is_refused(tmp_path):
    root = _repo(tmp_path)
    base = _doc("confirmed")
    _write_intent(root, base)
    _answer(root, base)
    _commit(root, "confirmed intent and its record")
    _git(root, "checkout", "-q", "-b", "feature")
    gone = _doc("confirmed")
    gone["capabilities"] = []
    _write_intent(root, gone)
    res = _check(root, _commit(root, "remove the capability"))
    assert res.ok is False and "CAP-01" in res.detail


def test_red_a_commit_made_directly_on_the_remoteless_trunk_that_demotes_a_cap_is_refused(tmp_path):
    root = _repo(tmp_path)
    base = _doc("confirmed")
    _write_intent(root, base)
    _answer(root, base)
    _commit(root, "confirmed intent and its record")
    demoted = _doc("confirmed")
    demoted["capabilities"][0]["status"] = "assumption"
    _write_intent(root, demoted)
    res = _check(root, _commit(root, "demote on main"))              # merge-base(main, HEAD) is HEAD itself: the parent is the base
    assert res.ok is False and "CAP-01" in res.detail


def test_red_deleting_intent_and_every_record_with_no_resolvable_base_is_not_a_clean_repo(tmp_path):
    root = _repo(tmp_path, trunk="trunk")                           # neither main nor master: no base resolves
    base = _doc("confirmed")
    _write_intent(root, base)
    _answer(root, base)
    _commit(root, "confirmed intent and its record")
    _git(root, "checkout", "-q", "-b", "feature")
    _git(root, "rm", "-q", "-r", ic.INTENT_REL, ic.CONFIRM_DIR_REL)
    res = _check(root, _commit(root, "delete the intent and its records"))
    assert res.ok is False and "cannot verify" in res.detail
