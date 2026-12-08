"""`scripts/commit_checks.py` — the Conventional Commit rule (agent-docs K2).

The legitimate subjects are the shapes this repository's own automation and history produce.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from commit_checks_repo import commit_checks, git, init_repo, run_check  # noqa: E402

LEGITIMATE = [
    "feat(build): guard git reset --hard (agent-docs K1) (#1257)",
    "fix!: drop the old flag",
    "chore(triage): sweep 3 outbox append(s) into branch",
    "chore(triage): absorb background triage writes",
    "chore(events): fold 32 event files older than 14 days into the archive",
    "chore(release): v0.38.0",
    "chore(release): record changelog event for v0.38.0",
    "chore(review): record the delegated cascade for K2",
    "chore: scaffold append-log union merge driver into .gitattributes",
    "chore(ci): Bump the github-actions-minor-patch group across 2 directories with 1 update",
    'Revert "docs(shared): note the merge lane (#801)"',
    'Reapply "fix: x"',
    "fixup! feat: x",
    "squash! feat: x",
    "amend! feat: x",
    "Release v0.38.0",
    "Release v0.38.0 (#1192)",
    "Release v1.0.0-rc.1",
    "Release v1.0.0-beta-2 (#1200)",
]
VIOLATIONS = [
    "wip: hook reads utf-8",
    "spec(adopt): derived as assumptions",
    "Update README.md",
    "feat:no space",
    "feat: ",
    "Feat: capital type",
    "feat (build): space before scope",
    "feat(): empty scope",
    "Release notes",
    "Merge origin/main into iterate/x",
]


@pytest.mark.covers("FR-01.17/AC11")
@pytest.mark.parametrize("subject", LEGITIMATE)
def test_legitimate_subjects_pass(subject: str) -> None:
    assert commit_checks.subject_ok(subject)


@pytest.mark.covers("FR-01.17/AC11")
@pytest.mark.parametrize("subject", VIOLATIONS)
def test_violations_are_refused(subject: str) -> None:
    assert not commit_checks.subject_ok(subject)


def _message(repo: Path, text: bytes) -> int:
    msg = repo / "MSG"
    msg.write_bytes(text)
    return run_check(repo, "message", str(msg)).returncode


@pytest.mark.covers("FR-01.17/AC11")
def test_message_file_reads_the_first_line_git_would_keep(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    assert _message(repo, b"# Please enter the message\n\nfeat: x\n\nbody\n") == 0
    assert _message(repo, "\ufefffix: byte order mark\r\n".encode("utf-8")) == 0
    assert _message(repo, "docs: Umlaute äöü\n".encode("utf-8")) == 0
    assert _message(repo, b"\n# only comments\n") == 0  # git refuses an empty message itself
    assert _message(repo, b"quick fix\n") == 1


@pytest.mark.covers("FR-01.17/AC11")
def test_a_merge_in_progress_keeps_gits_own_subject(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    assert _message(repo, b"Merge branch 'side'\n") == 1
    head = git(repo, "rev-parse", "HEAD").stdout
    (repo / ".git" / "MERGE_HEAD").write_text(head, encoding="utf-8")
    assert _message(repo, b"Merge branch 'side'\n") == 0
