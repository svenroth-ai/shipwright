"""The handover note and the triage inbox view stop being committed (agent-docs C1), against real git.

The one promise that matters in a customer project: untracking never deletes the content of the user's files,
commits nothing on its own, and the branch tooling does not undo it.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts" / "tools"))
sys.path.append(str(Path(__file__).resolve().parent))

from lib.churn_merge import DERIVED_MDS  # noqa: E402
from lib.derived_snapshots import DERIVED_SNAPSHOTS, restore_derived_to_head  # noqa: E402
from lib.local_views import (  # noqa: E402
    LOCAL_VIEWS,
    SPARE_DIR,
    untrack_local_views,
)
from lib.run_written_ledger import stash_run_written  # noqa: E402
from lib.worktree_setup_sweeps import run_canon_and_outbox_sweeps  # noqa: E402
from tools.verifiers.derived_snapshot_gate import check_no_derived_snapshots_committed  # noqa: E402
from tools.verifiers.handoff_freshness import check_session_handoff_fresh  # noqa: E402

from _local_views_fixtures import HANDOFF, INBOX, RULES, git, project, tracked, write  # noqa: E402

@pytest.fixture(autouse=True)
def _no_ci(monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.covers("FR-01.11/AC131")
def test_the_views_stay_in_the_lists_an_iterate_must_never_commit():
    assert set(LOCAL_VIEWS) <= DERIVED_SNAPSHOTS and set(LOCAL_VIEWS) <= DERIVED_MDS


@pytest.mark.covers("FR-01.11/AC130")
def test_untracking_keeps_every_byte_on_disk_and_commits_nothing(tmp_path):
    root = project(tmp_path)
    write(root, HANDOFF, "handoff with an uncommitted local edit\n")
    head = git(root, "rev-parse", "HEAD")

    result = untrack_local_views(root)

    assert result == {"staged": [HANDOFF, INBOX], "skipped": []}
    assert (root / HANDOFF).read_text(encoding="utf-8") == "handoff with an uncommitted local edit\n"
    assert (root / INBOX).read_text(encoding="utf-8") == "inbox v1\n"
    assert git(root, "rev-parse", "HEAD") == head
    assert git(root, "diff", "--cached", "--name-status").splitlines() == [f"D\t{HANDOFF}", f"D\t{INBOX}"]
    assert untrack_local_views(root) == {"staged": [], "skipped": []}  # a second run does nothing


@pytest.mark.covers("FR-01.11/AC130")
def test_nothing_is_untracked_without_the_ignore_rule_or_over_staged_work(tmp_path):
    root = project(tmp_path, ignore="")
    assert untrack_local_views(root) == {"staged": [], "skipped": []}
    assert tracked(root, HANDOFF)

    write(root, ".gitignore", f"/.shipwright/runtime/\n{RULES}")
    git(root, "add", ".gitignore")
    git(root, "commit", "-qm", "chore: ignore rules")
    write(root, "app.txt", "somebody's staged work\n")
    git(root, "add", "app.txt")
    result = untrack_local_views(root)
    assert result["staged"] == [] and len(result["skipped"]) == 2
    assert tracked(root, HANDOFF) and tracked(root, INBOX)


@pytest.mark.covers("FR-01.11/AC130")
def test_the_main_checkout_copy_survives_the_pull_that_removes_it(tmp_path):
    main = project(tmp_path)
    write(main, "other.txt", "x\n")
    worktree = tmp_path / "wt"
    git(main, "worktree", "add", "-q", "-b", "iterate/x", str(worktree))

    assert untrack_local_views(worktree, main)["staged"] == [HANDOFF, INBOX]
    git(worktree, "commit", "-qm", "chore: stop tracking the local views")
    git(main, "merge", "-q", "iterate/x")  # what a pull of the merged change does

    assert not (main / HANDOFF).exists()  # git's own behaviour, which is why the copy exists
    assert (main / SPARE_DIR / "session_handoff.md").read_text(encoding="utf-8") == "handoff v1\n"
    assert (main / SPARE_DIR / "triage_inbox.md").read_text(encoding="utf-8") == "inbox v1\n"
    assert (worktree / HANDOFF).read_text(encoding="utf-8") == "handoff v1\n"


@pytest.mark.covers("FR-01.11/AC130")
def test_an_earlier_spare_copy_is_never_overwritten(tmp_path):
    root = project(tmp_path)
    write(root, f"{SPARE_DIR}/session_handoff.md", "an earlier copy\n")
    assert HANDOFF in untrack_local_views(root)["staged"]
    spares = sorted(p.read_text(encoding="utf-8") for p in (root / SPARE_DIR).glob("session_handoff*.md"))
    assert spares == ["an earlier copy\n", "handoff v1\n"]


@pytest.mark.covers("FR-01.11/AC130")
@pytest.mark.covers("FR-01.11/AC131")
def test_a_customer_iterate_setup_stages_the_removal_and_its_commit_passes_the_finishing_check(tmp_path):
    root = project(tmp_path, ignore="")
    write(root, ".gitignore", "/.shipwright/*\n!/.shipwright/agent_docs/\n!/.shipwright/triage.jsonl\n")
    write(root, ".shipwright/triage.jsonl", "")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "chore: a project on the old ignore block")
    git(root, "update-ref", "refs/remotes/origin/main", "main")
    worktree = tmp_path / "wt"
    git(root, "worktree", "add", "-q", "-b", "iterate/x", str(worktree))
    notes: list[str] = []

    warnings = run_canon_and_outbox_sweeps(root, worktree, "main", note=notes.append)

    assert any("staged the removal from git" in w for w in warnings) and notes
    assert not tracked(worktree, HANDOFF) and (worktree / HANDOFF).is_file()
    assert git(worktree, "show", f"HEAD:{HANDOFF}") == "handoff v1"  # not committed by the setup
    git(worktree, "commit", "-qm", "feat: the iterate's own commit")
    result = check_no_derived_snapshots_committed(worktree, "r", git(worktree, "rev-parse", "HEAD"))
    assert result.ok is True, result.detail


@pytest.mark.covers("FR-01.11/AC131")
def test_without_a_resolvable_base_the_single_commit_view_still_accepts_the_removal(tmp_path):
    root = project(tmp_path)
    git(root, "update-ref", "-d", "refs/remotes/origin/main")
    git(root, "checkout", "-q", "-b", "iterate/x")
    untrack_local_views(root)
    git(root, "commit", "-qm", "chore: stop tracking")
    assert check_no_derived_snapshots_committed(root, "r", _branch_commit(root)).ok is True


def _branch_commit(root: Path) -> str:
    return git(root, "rev-parse", "HEAD")


@pytest.mark.covers("FR-01.11/AC131")
def test_the_finishing_check_still_refuses_an_edit_a_local_only_rule_and_an_unignored_removal(tmp_path):
    root = project(tmp_path, ignore="")
    git(root, "checkout", "-q", "-b", "iterate/x")
    git(root, "rm", "-q", "--cached", INBOX)
    git(root, "commit", "-qm", "feat: removal nobody ignores")
    assert check_no_derived_snapshots_committed(root, "r", _branch_commit(root)).ok is False

    with (root / ".git" / "info" / "exclude").open("a", encoding="utf-8") as handle:
        handle.write(RULES)
    assert check_no_derived_snapshots_committed(root, "r", _branch_commit(root)).ok is False

    write(root, ".gitignore", f"/.shipwright/runtime/\n{RULES}")
    git(root, "add", ".gitignore")
    git(root, "commit", "-qm", "chore: the committed rule")
    assert check_no_derived_snapshots_committed(root, "r", _branch_commit(root)).ok is True

    write(root, HANDOFF, "edited\n")
    git(root, "add", "-f", HANDOFF)
    git(root, "commit", "-qm", "feat: an edit")
    result = check_no_derived_snapshots_committed(root, "r", _branch_commit(root))
    assert result.ok is False and HANDOFF in result.detail


@pytest.mark.covers("FR-01.11/AC131")
def test_neither_the_restore_nor_the_carry_undoes_a_staged_removal(tmp_path):
    root = project(tmp_path)
    untrack_local_views(root)

    assert restore_derived_to_head(root) == []
    assert stash_run_written(root) == ({}, [])
    assert not tracked(root, HANDOFF) and not tracked(root, INBOX)
    assert (root / INBOX).read_text(encoding="utf-8") == "inbox v1\n"


@pytest.mark.covers("FR-01.11/AC130")
def test_a_fresh_checkout_without_the_note_is_a_warning_not_a_failure(tmp_path):
    result = check_session_handoff_fresh(tmp_path, "iterate-2026-01-01-x")
    assert result.ok is False and result.severity == "warning"


@pytest.mark.covers("FR-01.11/AC130")
@pytest.mark.parametrize(
    ("committed_ignore", "local_exclude", "expected"),
    [
        (RULES, "", (HANDOFF, INBOX)),
        (f"/{HANDOFF}\n", "", (HANDOFF,)),
        (f"/{INBOX}\n", "", (INBOX,)),
        ("", "", ()),
        ("", RULES, ()),
    ],
    ids=["both-covered", "only-handoff", "only-inbox", "none-covered", "local-exclude-only"],
)
def test_iterate_setup_stages_exactly_the_views_the_committed_gitignore_covers(tmp_path, committed_ignore, local_exclude, expected):
    """Pin: the staged set equals the view files the repo's own committed ``.gitignore`` covers (decision 6c-6).

    The pin is green on ``main`` (the behaviour is correct there); a mutation that drops the committed-rule
    check turns the local-exclude case red (verified by hand, recorded in the run's decision drop). The whole
    staged set is compared (no unrelated path), the files stay on disk in every case, and the pinned unit is
    the sweep stage of setup (``run_canon_and_outbox_sweeps``) on a repo the gitignore self-heal does not manage.
    """
    root = project(tmp_path, ignore=committed_ignore)
    if local_exclude:
        with (root / ".git" / "info" / "exclude").open("a", encoding="utf-8") as handle:
            handle.write(local_exclude)
    worktree = tmp_path / "wt"
    git(root, "worktree", "add", "-q", "-b", "iterate/x", str(worktree))
    assert git(worktree, "diff", "--cached", "--name-status") == ""  # a clean index at the start

    run_canon_and_outbox_sweeps(root, worktree, "main", note=lambda _text: None)

    staged = set(git(worktree, "diff", "--cached", "--name-status").splitlines())
    assert staged == {f"D\t{rel}" for rel in expected}
    for rel in LOCAL_VIEWS:
        assert (worktree / rel).is_file()
