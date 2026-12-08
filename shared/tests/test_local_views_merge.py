"""Bringing a branch up to date neither re-adds nor deletes a staged removal of a local view (agent-docs C1)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))

from _local_views_fixtures import HANDOFF, INBOX, git, project, tracked, write  # noqa: E402
from lib.local_views import hold_staged_untracks, restage_untracks, untrack_local_views  # noqa: E402
from tools import ensure_current, integrate_main, resolve_churn_conflicts  # noqa: E402


@pytest.fixture(autouse=True)
def _no_ci(monkeypatch):
    for name in ("CI", "GITHUB_ACTIONS"):
        monkeypatch.delenv(name, raising=False)


def _diverged(tmp_path: Path, *, main_removes: bool = False) -> Path:
    """An iterate branch with a staged removal while main moved on."""
    root = project(tmp_path)
    git(root, "checkout", "-q", "-b", "iterate/x")
    write(root, "feature.txt", "f\n")
    git(root, "add", "feature.txt")
    git(root, "commit", "-qm", "feat: x")
    git(root, "checkout", "-q", "main")
    if main_removes:
        git(root, "rm", "-q", "--cached", HANDOFF, INBOX)
    else:
        write(root, "app.txt", "moved\n")
        git(root, "add", "app.txt")
    git(root, "commit", "-qm", "chore: main moves")
    git(root, "checkout", "-q", "-f", "iterate/x")
    write(root, HANDOFF, "this run's note\n")
    write(root, INBOX, "this run's inbox\n")
    assert untrack_local_views(root)["staged"] == [HANDOFF, INBOX]
    return root


@pytest.mark.covers("FR-01.11/AC131")
@pytest.mark.parametrize("main_removes", [False, True], ids=["main-moved", "main-removed-them-too"])
@pytest.mark.parametrize("entry", ["integrate_main", "ensure_current"])
def test_bringing_the_branch_current_keeps_the_staged_removal_and_the_bytes(tmp_path, monkeypatch, entry, main_removes):
    monkeypatch.setenv("SHIPWRIGHT_ITERATE_NO_FETCH", "1")
    root = _diverged(tmp_path, main_removes=main_removes)

    run = integrate_main.integrate if entry == "integrate_main" else ensure_current.ensure_current
    result = run(root, "iterate-2026-01-01-x", merge_ref="main", default_branch="main", regenerate=False)

    assert git(root, "rev-list", "--count", "HEAD..main") == "0", result
    assert not tracked(root, HANDOFF) and not tracked(root, INBOX), result
    assert (root / HANDOFF).read_text(encoding="utf-8") == "this run's note\n"
    assert (root / INBOX).read_text(encoding="utf-8") == "this run's inbox\n"


@pytest.mark.covers("FR-01.11/AC131")
@pytest.mark.parametrize("raising", ["stash_run_written", "restore_derived_to_head", "_git_merge_state"])
def test_a_failure_inside_the_integration_keeps_the_removal_and_the_bytes(tmp_path, monkeypatch, raising):
    monkeypatch.setenv("SHIPWRIGHT_ITERATE_NO_FETCH", "1")
    root = _diverged(tmp_path)

    def boom(*_args, **_kwargs):
        raise RuntimeError("injected")

    if raising == "_git_merge_state":
        write(root, "app.txt", "branch side\n")
        git(root, "commit", "-qm", "feat: conflicting", "--", "app.txt")  # a conflict the integration cannot resolve
    else:
        monkeypatch.setattr(integrate_main, raising, boom)
    try:
        integrate_main.integrate(root, "iterate-2026-01-01-x", merge_ref="main", default_branch="main", regenerate=False)
    except RuntimeError:
        pass

    assert not tracked(root, HANDOFF) and not tracked(root, INBOX)
    assert (root / HANDOFF).read_text(encoding="utf-8") == "this run's note\n"
    assert (root / INBOX).read_text(encoding="utf-8") == "this run's inbox\n"


@pytest.mark.covers("FR-01.11/AC131")
def test_an_aborted_merge_leaves_the_removal_staged(tmp_path):
    root = _diverged(tmp_path)
    held = hold_staged_untracks(root)
    assert set(held) == {HANDOFF, INBOX} and tracked(root, HANDOFF)
    assert restage_untracks(root, held) == []
    assert not tracked(root, HANDOFF)
    assert (root / HANDOFF).read_text(encoding="utf-8") == "this run's note\n"


@pytest.mark.covers("FR-01.11/AC131")
@pytest.mark.parametrize("removed_on", ["branch", "main"])
def test_a_modify_delete_conflict_on_a_view_resolves_as_untracked(tmp_path, removed_on):
    root = project(tmp_path)
    git(root, "checkout", "-q", "-b", "iterate/x")
    for branch in ("iterate/x", "main"):
        git(root, "checkout", "-q", "-f", branch)
        if (branch == "main") == (removed_on == "main"):
            git(root, "rm", "-q", "--cached", INBOX)
        else:
            write(root, INBOX, f"changed on {branch}\n")
            git(root, "add", "-f", INBOX)
        git(root, "commit", "-qm", f"chore: {branch}")
    git(root, "checkout", "-q", "-f", "iterate/x")
    git(root, "merge", "main", check=False)
    assert git(root, "diff", "--name-only", "--diff-filter=U") == INBOX

    result = resolve_churn_conflicts.complete_merge(root)

    assert result.status == "resolved", result
    assert not tracked(root, INBOX)
    # The bytes that stay are the version of the side that still tracked it.
    kept = "iterate/x" if removed_on == "main" else "main"
    assert (root / INBOX).read_text(encoding="utf-8") == f"changed on {kept}\n"
