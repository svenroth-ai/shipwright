"""Shared fixtures of the U2d tests (``test_intent_confirm_run*.py``): documents, answered dialogs, a real local origin."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from _intent_question_helpers import make_doc, records_for  # noqa: E402

from lib import intent_confirmation as ic  # noqa: E402
from lib.intent_parser import format_intent  # noqa: E402
from lib.intent_question import group_questions, open_only  # noqa: E402


def _doc(confirmed: tuple[str, ...] = ()) -> dict:
    doc = make_doc(caps=("Do the first thing.", "Do the second thing.", "Do the third thing."))
    for key in ("intent", "non_goals", "capabilities", "scenarios"):
        for e in doc[key]:
            if e["id"] in confirmed:
                e["status"] = "confirmed"
    return doc


def _stand(doc: dict) -> str:
    return "Stand v1 · " + ic.short_digest(doc)


def _write_intent(root: Path, doc: dict) -> None:
    target = root / ".shipwright" / "planning" / "intent.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(format_intent(doc), encoding="utf-8", newline="\n")


def _answered(root: Path, doc: dict, accept: bool = True) -> None:
    """What the hook would write after a real dialog about the open elements of ``doc`` in ``root``."""
    view = open_only(doc)
    qs = [q for g in ("intent", "non_goals", "capabilities", "scenarios") if view[g] for q in group_questions(view, _stand(doc), g, None, "en", None)]
    recs = records_for(qs, format_intent(doc), {q["question"]: "Accept" if accept else "Reject" for q in qs})
    assert all(r["verified"] for r in recs)
    assert ic.append_records(root, "s", "u", recs, slug="wt") == len(recs)


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid", *argv], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=True)
    return done.stdout


def make_repo(tmp_path):
    origin, main = tmp_path / "origin.git", tmp_path / "main"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(main)], check=True, capture_output=True)
    _git(main, "checkout", "-q", "-B", "main")
    _write_intent(main, _doc())
    (main / ".gitignore").write_text(".worktrees/\n.shipwright/iterate_active/\n.shipwright/runs/\n.shipwright/runtime/\n", encoding="utf-8")
    _git(main, "add", "-A")
    _git(main, "commit", "-q", "-m", "init")
    _git(main, "push", "-q", "-u", "origin", "main")
    return main
