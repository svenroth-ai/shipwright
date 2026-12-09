"""Tests for the iterate finalization verifier.

The verifier is a deterministic checklist that runs as the last F-step of
any iterate run and confirms all mandatory finalization artifacts were
actually written. Shipwright keeps a lot of cross-artifact sync invariants
(events.jsonl ↔ iterate_history ↔ decision_log ↔ changelog ↔ session_handoff)
and the verifier is the guard that prevents "I forgot that step" regressions.
"""

import json
import os
import subprocess
from pathlib import Path

import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "testkit"))
from event_log_probe import event_log_exists  # noqa: E402



# Linked worktrees come from the shared ``make_worktree`` fixture
# (shared/tests/conftest.py).

_GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@t.invalid",
    "GIT_COMMITTER_NAME": "T", "GIT_COMMITTER_EMAIL": "t@t.invalid",
}


def _git(cwd: Path, *args: str) -> None:
    """Run ``git -C cwd <args>`` with a pinned identity (for commit tests)."""
    subprocess.run(["git", "-C", str(cwd), *args], env=_GIT_ENV,
                   capture_output=True, text=True, check=True)


def _agent_docs_root(tmp: Path) -> Path:
    """Return canonical agent_docs subdir under tmp, creating parents."""
    p = tmp / ".shipwright" / "agent_docs"
    p.mkdir(parents=True, exist_ok=True)
    return p


from tools.verify_iterate_finalization import (
    Severity,
    check_adr_in_iterate_history,
    check_changelog_unreleased,
    check_events_has_commit,
    check_iterate_history_has_run_id,
    check_session_handoff_fresh,
    run_all_checks,
)
from tools.verifiers.iterate_checks import (
    check_build_dashboard_has_run_id,
    check_architecture_documented,
    check_spec_impact_recorded,
    check_surface_verification,
)


# ──────────────────────────────────────────────────────────────────────
# Helper: seed a minimally-valid project
# ──────────────────────────────────────────────────────────────────────

def seed_project(root: Path, run_id: str, commit_hash: str, adr: str = "ADR-999") -> None:
    """Create a tmp project state that would pass every check."""
    (root / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)

    (root / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": run_id, "adr": adr, "type": "bug"},
        ],
    }))

    (root / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": commit_hash}) + "\n"
    )

    (root / ".shipwright" / "agent_docs" / "decision_log.md").write_text(
        f"# Decision Log\n\n### {adr}: Test decision\n- **Date:** 2026-04-13\n"
    )

    (root.parent / "CHANGELOG.md").write_text(
        "## [Unreleased]\n\n### Fixed\n- Something ([ADR-999])\n"
    )

    # A canon marker naming THIS run — what F5b writes on a happy path. Was the
    # literal "fresh", which passed the old mtime check while naming no run.
    (root / ".shipwright" / "agent_docs" / "session_handoff.md").write_text(
        f'---\ncanon_generated: true\nrun_id: "{run_id}"\n---\n\n# Session Handoff\n'
    )

    (root / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text(
        f"# Build Dashboard\nrun_id: {run_id}\n"
    )


# ──────────────────────────────────────────────────────────────────────
# check_iterate_history_has_run_id
# ──────────────────────────────────────────────────────────────────────

def test_iterate_history_passes_when_run_id_present(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "iterate-2026-04-13-foo"}],
    }))
    result = check_iterate_history_has_run_id(proj, "iterate-2026-04-13-foo")
    assert result.ok is True
    assert "iterate_history" in result.name


def test_iterate_history_fails_when_run_id_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "iterate-2026-04-13-other"}],
    }))
    result = check_iterate_history_has_run_id(proj, "iterate-2026-04-13-foo")
    assert result.ok is False


def test_iterate_history_fails_when_file_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_iterate_history_has_run_id(proj, "iterate-foo")
    assert result.ok is False


# ──────────────────────────────────────────────────────────────────────
# check_events_has_commit
# ──────────────────────────────────────────────────────────────────────

def test_events_passes_when_commit_present(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "task_created", "commit": "abcd1234"}) + "\n"
    )
    result = check_events_has_commit(proj, "abcd1234")
    assert result.ok is True


def test_events_fails_when_commit_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "task_created", "commit": "wrong"}) + "\n"
    )
    result = check_events_has_commit(proj, "abcd1234")
    assert result.ok is False


def test_events_fails_when_file_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_events_has_commit(proj, "abcd1234")
    assert result.ok is False


def test_events_check_reads_worktree_committed_log(git_origin_repo, make_worktree):
    """check_events_has_commit reads the WORKTREE's own log — the per-tree,
    PR-committed model. A tracked + committed event passes.

    Replaces the old main-repo-redirect test
    (iterate-2026-05-29-events-jsonl-worktree-commit)."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "probe")
    evt = {"v": 1, "id": "evt-wt000001", "ts": "T", "type": "work_completed",
           "source": "iterate", "commit": "wtc0mm1t", "adr_id": "iterate-wt"}
    (wt / "shipwright_events.jsonl").write_text(json.dumps(evt) + "\n", encoding="utf-8")
    _git(wt, "add", "shipwright_events.jsonl")
    _git(wt, "commit", "-m", "chore(events): record evt-wt000001")
    result = check_events_has_commit(wt, "wtc0mm1t", run_id="iterate-wt")
    assert result.ok is True


def test_events_fails_when_tracked_but_only_in_working_copy(git_origin_repo, make_worktree):
    """AC4: when events.jsonl is TRACKED, an event present ONLY in the working
    copy (F6 forgot to ``git add`` it) FAILS — it would never ship in the PR."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "probe")
    # Commit a baseline events.jsonl so the file is tracked in HEAD...
    (wt / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "phase_started", "phase": "p"}) + "\n", encoding="utf-8")
    _git(wt, "add", "shipwright_events.jsonl")
    _git(wt, "commit", "-m", "chore(events): baseline")
    # ...then append the iterate's event but DO NOT commit it (the bug).
    with (wt / "shipwright_events.jsonl").open("a", encoding="utf-8") as fp:
        fp.write(json.dumps({"v": 1, "id": "evt-uncommit", "type": "work_completed",
                             "source": "iterate", "commit": "n0tc0mm1t",
                             "adr_id": "iterate-unc"}) + "\n")
    result = check_events_has_commit(wt, "n0tc0mm1t", run_id="iterate-unc")
    assert result.ok is False
    assert "commit" in result.detail.lower()


@pytest.mark.covers("FR-01.11")
def test_uncommitted_event_message_names_both_layouts_fix(git_origin_repo, make_worktree):
    """The fix hint must not send a drops-layout run to ``git add shipwright_events.jsonl`` only."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "probe")
    (wt / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "phase_started", "phase": "p"}) + "\n", encoding="utf-8")
    _git(wt, "add", "shipwright_events.jsonl")
    _git(wt, "commit", "-m", "chore(events): baseline")
    with (wt / "shipwright_events.jsonl").open("a", encoding="utf-8") as fp:
        fp.write(json.dumps({"v": 1, "id": "evt-hint", "type": "work_completed", "source": "iterate",
                             "commit": "h1nt0001", "adr_id": "iterate-hint"}) + "\n")
    result = check_events_has_commit(wt, "h1nt0001", run_id="iterate-hint")
    assert result.ok is False
    assert "git add shipwright_events.jsonl" in result.detail
    assert "stage_event_drops.py" in result.detail


def test_events_working_copy_sufficient_when_untracked(git_origin_repo, make_worktree):
    """No regression for gitignored/untracked logs: an uncommitted event still
    passes when events.jsonl is NOT tracked (committed-assertion is skipped)."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "probe")
    # Present but never `git add`-ed → untracked. (Mirrors a gitignored log.)
    (wt / "shipwright_events.jsonl").write_text(
        json.dumps({"v": 1, "id": "evt-untrk", "type": "work_completed",
                    "source": "iterate", "commit": "untrk001",
                    "adr_id": "iterate-unt"}) + "\n", encoding="utf-8")
    result = check_events_has_commit(wt, "untrk001", run_id="iterate-unt")
    assert result.ok is True


@pytest.mark.covers("FR-01.11")
def test_boundary_roundtrip_worktree_producer_to_verifier(git_origin_repo, make_worktree):
    """AC-6 boundary round-trip: an event WRITTEN from a worktree via
    record_event lands in that worktree's OWN log and is READ BACK by the F11
    verifier from the same worktree — producer and consumer share the per-tree
    path. (Updated for the worktree-commit model.)"""
    from tools.record_event import append_event

    work, _ = git_origin_repo
    wt = make_worktree(work, "probe")
    append_event(wt, {"v": 1, "id": "evt-rt000001", "ts": "T",
                      "type": "work_completed", "source": "iterate",
                      "commit": "r0undtr1p", "adr_id": "iterate-rt"})
    # Producer wrote the WORKTREE's own copy (legacy log or a drop), NOT the main tree.
    assert event_log_exists(wt) and not event_log_exists(work)
    # Legacy: the untracked log is not judged (committed-assertion only applies to TRACKED logs).
    # Drops: an unstaged drop FAILS, so F6 (here: the commit) must carry it.
    if (wt / ".shipwright/events/drops").is_dir():
        assert check_events_has_commit(wt, "r0undtr1p", run_id="iterate-rt").ok is False
        _git(wt, "add", ".shipwright/events/drops")
        _git(wt, "commit", "-q", "-m", "F6")
    assert check_events_has_commit(wt, "r0undtr1p", run_id="iterate-rt").ok is True


# ──────────────────────────────────────────────────────────────────────
# check_adr_in_iterate_history
# ──────────────────────────────────────────────────────────────────────

def test_adr_check_passes_when_both_config_and_log_align(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "r1", "adr": "ADR-042"}],
    }))
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text(
        "# Decision Log\n\n### ADR-042: Some decision\n- **Date:** 2026-04-13\n"
    )
    result = check_adr_in_iterate_history(proj, "r1")
    assert result.ok is True


def test_adr_check_fails_when_adr_not_in_decision_log(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "r1", "adr": "ADR-042"}],
    }))
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text("# Decision Log\n")
    result = check_adr_in_iterate_history(proj, "r1")
    assert result.ok is False


def test_adr_check_fails_when_iterate_history_has_no_adr_for_run(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "r1"}],
    }))
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text("# Decision Log\n")
    result = check_adr_in_iterate_history(proj, "r1")
    assert result.ok is False


# ----- H decision-drop pattern: run-id ADR identity ------------------

def test_adr_check_passes_with_pending_decision_drop(tmp_path):
    """entry.adr is a run-id; the ADR lives as a decision-drop awaiting
    aggregation at /shipwright-changelog time."""
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": "iterate-20260515-x", "adr": "iterate-20260515-x"},
        ],
    }))
    drops = proj / ".shipwright" / "agent_docs" / "decision-drops"
    drops.mkdir(parents=True)
    (drops / "iterate-20260515-x_001.json").write_text('{"run_id":"iterate-20260515-x","decision":"d"}')
    result = check_adr_in_iterate_history(proj, "iterate-20260515-x")
    assert result.ok is True
    assert "decision-drop" in result.detail


@pytest.mark.covers("FR-01.11")
def test_adr_check_finds_decision_drop_in_main_repo_from_worktree(
    git_origin_repo, make_worktree
):
    """F11 reality: check_adr_in_iterate_history runs with project_root = the
    iterate worktree, but write_decision_drop writes the drop next to the
    MAIN repo. The verifier must resolve the drop dir against the main repo
    too — otherwise a freshly-written ADR is reported missing at F11."""
    from tools.write_decision_drop import write_decision_drop

    work, _ = git_origin_repo
    run_id = "iterate-20260519-wt-adr"
    wt = make_worktree(work, "wt-adr")
    (wt / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    # F5c writes the iterate_history entry into the worktree (project_root).
    (wt / "shipwright_run_config.json").write_text(
        json.dumps({"iterate_history": [{"run_id": run_id, "adr": run_id}]}),
        encoding="utf-8",
    )
    # F3 writes the decision-drop — worktree-aware, lands next to the MAIN repo.
    write_decision_drop(
        wt, run_id=run_id, section="Iterate — bug: x", title="x",
        context="c", decision="d", consequences="k",
        supersedes="none", kind="decision",
    )
    result = check_adr_in_iterate_history(wt, run_id)
    assert result.ok is True
    assert "decision-drop" in result.detail


def test_adr_check_passes_when_runid_aggregated_into_log(tmp_path):
    """Post-aggregation: the ADR is in decision_log.md with a Run-ID: line
    linking it to the run-id used as entry.adr."""
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": "iterate-20260515-x", "adr": "iterate-20260515-x"},
        ],
    }))
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text(
        "# Decision Log\n\n### ADR-050: A decision\n"
        "- **Date:** 2026-05-15\n- **Run-ID:** iterate-20260515-x\n"
    )
    result = check_adr_in_iterate_history(proj, "iterate-20260515-x")
    assert result.ok is True


def test_adr_check_fails_when_runid_has_no_drop_and_not_in_log(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": "iterate-20260515-x", "adr": "iterate-20260515-x"},
        ],
    }))
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text("# Decision Log\n")
    result = check_adr_in_iterate_history(proj, "iterate-20260515-x")
    assert result.ok is False


# ──────────────────────────────────────────────────────────────────────
# check_changelog_unreleased
# ──────────────────────────────────────────────────────────────────────

def test_changelog_passes_when_unreleased_has_bullets(tmp_path):
    # CHANGELOG.md lives at the repo root, one level above the project dir
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n### Fixed\n- Bug 1\n- Bug 2\n"
    )
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj)
    assert result.ok is True


def test_changelog_fails_when_unreleased_is_empty(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- old\n"
    )
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj)
    assert result.ok is False


def test_changelog_warns_when_file_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj)
    assert result.ok is False


# ----- drop-directory model (post-aggregate_changelog refactor) ------

def test_changelog_passes_with_drop_file_for_run_id(tmp_path):
    """Drop-directory model: CHANGELOG-unreleased.d/<category>/<run_id>_NNN.md
    is the canonical place for entries between releases. The check must
    accept this as valid even when CHANGELOG.md [Unreleased] is empty.
    """
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- old\n"
    )
    drop_dir = tmp_path / "CHANGELOG-unreleased.d" / "Fixed"
    drop_dir.mkdir(parents=True)
    (drop_dir / "iter-foo_001.md").write_text("- something fixed\n")
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj, run_id="iter-foo")
    assert result.ok is True


def test_changelog_passes_with_any_drop_file_when_no_run_id(tmp_path):
    """Backward-compat: when run_id is not provided (legacy callers),
    presence of any non-.gitkeep drop file still satisfies the check.
    """
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- old\n"
    )
    drop_dir = tmp_path / "CHANGELOG-unreleased.d" / "Added"
    drop_dir.mkdir(parents=True)
    (drop_dir / "some-iterate_001.md").write_text("- new feature\n")
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj)
    assert result.ok is True


def test_changelog_ignores_gitkeep_only_drop_dir(tmp_path):
    """A scaffolded drop-dir with only .gitkeep files must NOT count as
    having entries — that's the empty state shipped by adopt.
    """
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- old\n"
    )
    for cat in ("Added", "Fixed", "Changed"):
        d = tmp_path / "CHANGELOG-unreleased.d" / cat
        d.mkdir(parents=True)
        (d / ".gitkeep").write_text("")
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj)
    assert result.ok is False


def test_changelog_drop_file_for_other_run_id_does_not_satisfy(tmp_path):
    """When a specific run_id is requested, a drop file from a DIFFERENT
    iterate must not count — otherwise we'd accept the previous iterate's
    entry as proof for the current one.
    """
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- old\n"
    )
    drop_dir = tmp_path / "CHANGELOG-unreleased.d" / "Fixed"
    drop_dir.mkdir(parents=True)
    (drop_dir / "other-iterate_001.md").write_text("- something else\n")
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_changelog_unreleased(proj, run_id="iter-foo")
    assert result.ok is False


# ──────────────────────────────────────────────────────────────────────
# check_session_handoff_fresh
# ──────────────────────────────────────────────────────────────────────

# Freshness means "names this run", not "written recently" — mtime fired on any
# run that waited on CI (iterate-2026-07-27-name-the-blocker). Behaviour lives in
# `test_handoff_freshness.py`; HERE we pin the `iterate_checks` re-export.

def test_session_handoff_fresh_keys_on_the_run_it_names(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    handoff = proj / ".shipwright" / "agent_docs" / "session_handoff.md"
    marker = '---\ncanon_generated: true\nrun_id: "%s"\n---\n\n# Session Handoff\n'

    handoff.write_text(marker % "iterate-x")
    assert check_session_handoff_fresh(proj, "iterate-x").ok is True

    handoff.write_text(marker % "iterate-previous")
    stale = check_session_handoff_fresh(proj, "iterate-x")
    assert stale.ok is False and "iterate-previous" in stale.detail


def test_session_handoff_missing_is_a_warning(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    result = check_session_handoff_fresh(proj, "iterate-x")
    assert result.ok is False


# ──────────────────────────────────────────────────────────────────────
# run_all_checks orchestrator
# ──────────────────────────────────────────────────────────────────────

@pytest.mark.covers("FR-01.11")
def test_run_all_checks_returns_green_on_happy_path(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    seed_project(proj, "iterate-foo", "abcd1234", adr="ADR-999")
    results = run_all_checks(proj, run_id="iterate-foo", commit_hash="abcd1234")
    red = [f"{r.name}: {r.detail}" for r in results if r.ok is False]  # None = deliberate skip, not red
    # Only the two diff-reading gates' non-git STOPs may be red (U1: an unobtainable diff never SKIPs).
    assert len(red) == 2 and red[0].startswith("test tag binding") and red[1].startswith("classed test set") and all("not a git work tree" in r for r in red), red


def test_run_all_checks_returns_red_when_run_id_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    seed_project(proj, "iterate-foo", "abcd1234")
    results = run_all_checks(proj, run_id="iterate-MISSING", commit_hash="abcd1234")
    red = [r for r in results if not r.ok]
    assert len(red) >= 1


def test_run_all_checks_returns_red_when_commit_not_in_events(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    seed_project(proj, "iterate-foo", "abcd1234")
    results = run_all_checks(proj, run_id="iterate-foo", commit_hash="WRONG")
    red = [r for r in results if not r.ok]
    assert any("events" in r.name for r in red)


@pytest.mark.covers("FR-01.11")
def test_run_all_checks_green_under_drop_directory_model(tmp_path):
    """End-to-end: drop-dir-only project (CHANGELOG.md [Unreleased] empty,
    drop file present, dashboard shows commit hash but no run_id literal)
    must pass run_all_checks. This is the post-aggregate_changelog steady
    state — the bug this iterate fixes.
    """
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)

    # Empty [Unreleased] in CHANGELOG.md (drop-dir takes over)
    (tmp_path / "CHANGELOG.md").write_text(
        "# Changelog\n\n## [Unreleased]\n\n## [v0.1.0]\n- prior\n"
    )
    # Drop file naming convention matches write_changelog_drop.py output
    drop_dir = tmp_path / "CHANGELOG-unreleased.d" / "Fixed"
    drop_dir.mkdir(parents=True)
    (drop_dir / "iterate-foo_001.md").write_text("- something fixed\n")

    # Dashboard shows short SHA only, no run_id literal
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text(
        "# Project Activity Dashboard\n\n"
        "| Type | Description | Commit |\n"
        "|------|-------------|--------|\n"
        "| bug  | desc        | abcd123 |\n"
    )

    # Other artifacts seeded normally
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "iterate-foo", "adr": "ADR-999", "type": "bug"}],
    }))
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": "abcd1234"}) + "\n"
    )
    (proj / ".shipwright" / "agent_docs" / "decision_log.md").write_text(
        "### ADR-999: Test\n"
    )
    (proj / ".shipwright" / "agent_docs" / "session_handoff.md").write_text(
        '---\ncanon_generated: true\nrun_id: "iterate-foo"\n---\n\n# Session Handoff\n'
    )

    results = run_all_checks(proj, run_id="iterate-foo", commit_hash="abcd1234")
    failures = [f"{r.name}: {r.detail}" for r in results if r.ok is False]  # None = deliberate skip
    # Only the two diff-reading gates' non-git STOPs may be red (U1).
    assert len(failures) == 2 and failures[0].startswith("test tag binding"), failures
    assert failures[1].startswith("classed test set") and all("not a git work tree" in f for f in failures), failures


# ──────────────────────────────────────────────────────────────────────
# C2: check_build_dashboard_has_run_id
# ──────────────────────────────────────────────────────────────────────

def test_dashboard_passes_when_run_id_present(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text("run_id: iter-42\n")
    result = check_build_dashboard_has_run_id(proj, "iter-42")
    assert result.ok is True


def test_dashboard_warns_when_run_id_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text("old content\n")
    result = check_build_dashboard_has_run_id(proj, "iter-42")
    assert result.ok is False
    assert result.severity == "warning"


def test_dashboard_warns_when_file_missing(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_build_dashboard_has_run_id(proj, "iter-42")
    assert result.ok is False


# ----- commit-hash fallback (dashboard renders short SHAs, not run_id) -----

def test_dashboard_passes_when_short_sha_present_and_run_id_missing(tmp_path):
    """update_build_dashboard.py renders the truncated commit hash (first
    7 chars) into the Recent Changes table, NOT the run_id. The check
    must accept the short SHA as proof the iterate row landed.
    """
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text(
        "# Build Dashboard\n\n| Type | Description | Tests | Commit |\n"
        "|------|-------------|-------|--------|\n"
        "| bug  | something   | 10/10 | abc1234 |\n"
    )
    result = check_build_dashboard_has_run_id(
        proj, "iter-42", commit_hash="abc1234deadbeef0123",
    )
    assert result.ok is True


def test_dashboard_warns_when_neither_run_id_nor_sha_present(tmp_path):
    """Legacy WARN behavior preserved when neither identifier matches."""
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text(
        "# Build Dashboard\n| Commit |\n|--------|\n| f00dbabe |\n"
    )
    result = check_build_dashboard_has_run_id(
        proj, "iter-42", commit_hash="abc1234deadbeef0123",
    )
    assert result.ok is False
    assert result.severity == "warning"


def test_dashboard_run_id_takes_precedence_over_sha_check(tmp_path):
    """When run_id literal is in the dashboard (e.g. embedded as HTML
    comment), pass without needing commit hash. Backward compat for
    dashboards that adopted the run_id-tagged format.
    """
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs" / "build_dashboard.md").write_text(
        "# Build Dashboard\nrun_id: iter-42\n"
    )
    result = check_build_dashboard_has_run_id(proj, "iter-42")
    assert result.ok is True


# ──────────────────────────────────────────────────────────────────────
# check_architecture_documented (F11 canon gate — content reconciliation)
# Replaces the dead/mtime check_architecture_reviewed
# (iterate-2026-06-06-arch-drift-detector).
# ──────────────────────────────────────────────────────────────────────

def _seed_arch_drop_for(proj, run_id, impact):
    drops = proj / ".shipwright" / "agent_docs" / "decision-drops"
    drops.mkdir(parents=True, exist_ok=True)
    (drops / f"{run_id}_001.json").write_text(
        json.dumps({"run_id": run_id, "architecture_impact": impact})
    )


def _seed_arch_md_for(proj, text):
    doc = proj / ".shipwright" / "agent_docs"
    doc.mkdir(parents=True, exist_ok=True)
    (doc / "architecture.md").write_text(text, encoding="utf-8")


def test_architecture_documented_skips_without_drop(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is True
    assert result.severity == "skipped"


def test_architecture_documented_skips_impact_none(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "none")
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is True
    assert result.severity == "skipped"


def test_architecture_documented_fails_when_undocumented(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "component")
    _seed_arch_md_for(proj, "## Architecture Updates\n")  # no entry for iter-r1
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False
    assert result.severity == "error"  # canon / blocking
    assert "iter-r1" in result.detail


def test_architecture_documented_convention_only_in_arch_fails_post_retirement(tmp_path):
    # Fallback retired (iterate-2026-06-12-compress-agent-doc-backlog): a convention
    # run_id only in architecture.md no longer satisfies the gate (must be conventions.md).
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "convention")
    _seed_arch_md_for(
        proj, "## Architecture Updates\n- iter-r1 (convention): documented.\n"
    )
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False


def test_architecture_documented_convention_in_conventions_doc_passes(tmp_path):
    # Canonical route: convention → conventions.md ## Convention Updates.
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "convention")
    _seed_arch_md_for(proj, "## Architecture Updates\n")  # empty
    doc = proj / ".shipwright" / "agent_docs"
    (doc / "conventions.md").write_text(
        "## Convention Updates\n- **ADR-001** (2026-06-12): iter-r1 — x\n",
        encoding="utf-8",
    )
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is True


def test_architecture_documented_component_not_satisfied_by_conventions_doc(tmp_path):
    # component routes to architecture.md only — documenting it in conventions.md
    # ## Convention Updates does NOT satisfy the gate.
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "component")
    _seed_arch_md_for(proj, "## Architecture Updates\n")  # empty
    doc = proj / ".shipwright" / "agent_docs"
    (doc / "conventions.md").write_text(
        "## Convention Updates\n- **ADR-001** (2026-06-12): iter-r1 — x\n",
        encoding="utf-8",
    )
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False


def test_architecture_documented_fails_when_arch_md_missing(tmp_path):
    # data-flow target doc (architecture.md) absent → run_id reads undocumented.
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "data-flow")  # no architecture.md
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False
    assert "NOT documented" in result.detail
    assert "iter-r1" in result.detail


def test_architecture_documented_fails_corrupt_drop(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    drops = proj / ".shipwright" / "agent_docs" / "decision-drops"
    drops.mkdir(parents=True)
    (drops / "iter-r1_001.json").write_text("{ not json", encoding="utf-8")
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False
    assert "failed to parse" in result.detail


def test_architecture_documented_fails_unknown_impact(tmp_path):
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "frobnicate")
    _seed_arch_md_for(proj, "## Architecture Updates\n")
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False
    assert "unrecognized" in result.detail


def test_architecture_documented_prefix_run_id_not_satisfied(tmp_path):
    # A documented longer run_id must NOT satisfy a shorter prefix run_id.
    proj = tmp_path / "webui"
    proj.mkdir()
    _seed_arch_drop_for(proj, "iter-r1", "component")
    _seed_arch_md_for(
        proj, "## Architecture Updates\n- iter-r1-extended (component): x.\n"
    )
    result = check_architecture_documented(proj, "iter-r1")
    assert result.ok is False


def test_architecture_documented_reads_the_worktrees_own_drop_not_main(
    git_origin_repo, make_worktree
):
    """Decision-drops are tracked-but-worktree-local since
    iterate-2026-08-08-track-decision-drops: this run's own pending drop
    lives in ITS worktree, not main, until the PR merges."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "arch-doc-probe")
    _seed_arch_drop_for(work, "iter-main-only", "component")  # decoy, unrelated run_id
    _seed_arch_md_for(work, "## Architecture Updates\n- iter-main-only (component): x.\n")
    _seed_arch_drop_for(wt, "iter-r1", "component")  # this run's own, undocumented
    assert check_architecture_documented(wt, "iter-r1").ok is False  # main's entry doesn't satisfy it
    _seed_arch_md_for(wt, "## Architecture Updates\n- iter-r1 (component): x.\n")
    assert check_architecture_documented(wt, "iter-r1").ok is True  # worktree's own doc does


# ──────────────────────────────────────────────────────────────────────
# check_surface_verification (F0.5 audit)
# ──────────────────────────────────────────────────────────────────────


def _seed_iterate_entry(proj: Path, run_id: str, complexity: str) -> None:
    proj.mkdir(parents=True, exist_ok=True)
    (proj / ".shipwright" / "agent_docs").mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": run_id, "complexity": complexity, "type": "feature"},
        ],
    }))


def _write_test_results(proj: Path, block: dict | None, run_id: str = "r1") -> None:
    # `run_id`: the gate refuses a block not naming the run being verified.
    payload: dict = {"iterate_latest": {"run_id": run_id}}
    if block is not None:
        payload["iterate_latest"]["surface_verification"] = block
    (proj / "shipwright_test_results.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


def test_surface_verification_skipped_for_trivial(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "trivial")
    _write_test_results(proj, None)  # block intentionally absent
    result = check_surface_verification(proj, "r1")
    assert result.is_skipped
    assert "trivial" in result.detail


def test_surface_verification_skipped_for_small(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "small")
    result = check_surface_verification(proj, "r1")
    assert result.is_skipped


def test_surface_verification_fails_when_results_missing_at_medium(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "shipwright_test_results.json" in result.detail


def test_surface_verification_fails_when_block_missing_at_medium(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, None)
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "missing" in result.detail.lower()


def test_surface_verification_fails_for_unknown_surface(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "wat", "runner": "x", "exit_code": 0,
        "tests_run": 1, "evidence_path": "x", "timestamp": "now",
    })
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "not one of" in result.detail


def test_surface_verification_fails_for_none_without_justification(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "none", "runner": "", "exit_code": 0,
        "tests_run": 0, "evidence_path": "", "timestamp": "now",
    })
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "justification" in result.detail


def test_surface_verification_fails_for_blank_justification(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "none", "runner": "", "exit_code": 0,
        "tests_run": 0, "evidence_path": "", "timestamp": "now",
        "justification": "   ",
    })
    result = check_surface_verification(proj, "r1")
    assert result.ok is False


def test_surface_verification_fails_when_tests_run_zero(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "cli", "runner": "pytest -q", "exit_code": 0,
        "tests_run": 0, "evidence_path": "log.txt", "timestamp": "now",
    })
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "tests_run" in result.detail


def test_surface_verification_fails_when_runner_failed(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "web", "runner": "playwright test", "exit_code": 1,
        "tests_run": 5, "evidence_path": "report.html", "timestamp": "now",
    })
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    assert "exit_code" in result.detail


def test_surface_verification_fails_when_test_results_malformed(tmp_path):
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    (proj / "shipwright_test_results.json").write_text("{not valid json", encoding="utf-8")
    result = check_surface_verification(proj, "r1")
    assert result.ok is False
    # "malformed" -> "unreadable" via the shared reader; still fail-closed.
    assert "unreadable" in result.detail.lower()


def test_surface_verification_run_all_checks_includes_f05(tmp_path):
    """Drift guard — run_all_checks must list the F0.5 audit so a future
    refactor can't silently drop it."""
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_test_results(proj, {
        "surface": "cli", "runner": "pytest", "exit_code": 0,
        "tests_run": 1, "evidence_path": "x", "timestamp": "now",
    })
    results = run_all_checks(proj, "r1")
    names = [r.name for r in results]
    assert any("F0.5 surface_verification" in n for n in names), (
        f"F0.5 check missing from run_all_checks; got: {names}"
    )


# ──────────────────────────────────────────────────────────────────────
# check_spec_impact_recorded — spec-impact gate
# (iterate-2026-05-16-spec-impact-gate)
# ──────────────────────────────────────────────────────────────────────

def _seed_entry_with_intent(proj: Path, run_id: str, intent: str) -> None:
    """Seed an iterate_history entry with a chosen intent/type."""
    proj.mkdir(parents=True, exist_ok=True)
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [
            {"run_id": run_id, "complexity": "medium", "type": intent},
        ],
    }))


def _write_work_event(proj: Path, commit: str, **fields) -> None:
    """Write a single work_completed event referencing `commit`."""
    evt = {"type": "work_completed", "source": "iterate", "commit": commit}
    evt.update(fields)
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps(evt) + "\n", encoding="utf-8"
    )


def _git_commit(repo: Path, files: dict[str, str], message: str) -> str:
    """Init a git repo (if needed), write `files`, commit, return the SHA."""
    repo.mkdir(parents=True, exist_ok=True)

    def _g(*a: str) -> None:
        subprocess.run(["git", "-C", str(repo), *a],
                       check=True, capture_output=True, text=True)

    if not (repo / ".git").exists():
        _g("init", "-b", "main")
    for rel, content in files.items():
        fp = repo / rel
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content, encoding="utf-8")
    _g("add", "-A")
    _g("-c", "user.name=T", "-c", "user.email=t@t.invalid",
       "commit", "-m", message)
    out = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"],
                         check=True, capture_output=True, text=True)
    return out.stdout.strip()


def test_spec_impact_skipped_when_run_id_missing(tmp_path):
    proj = tmp_path / "p"
    proj.mkdir()
    result = check_spec_impact_recorded(proj, "absent", "abc1234")
    assert result.ok is True
    assert result.severity == Severity.SKIPPED.value


def test_spec_impact_bug_without_event_skips_on_git_context_not_intent(tmp_path):
    """No event + not git: SKIPPED by git context, not by intent (U6: bugs answer too)."""
    proj = tmp_path / "p"
    _seed_entry_with_intent(proj, "r1", "bug")
    result = check_spec_impact_recorded(proj, "r1", "abc1234")
    assert result.ok is True
    assert result.severity == Severity.SKIPPED.value


def test_spec_impact_none_with_justification_passes(tmp_path):
    proj = tmp_path / "p"
    _seed_entry_with_intent(proj, "r1", "feature")
    _write_work_event(proj, "abc1234", intent="feature",
                      spec_impact="none",
                      spec_impact_justification="behavior-preserving refactor", spec_impact_reason_code="behavior-preserving")
    result = check_spec_impact_recorded(proj, "r1", "abc1234")
    assert result.ok is True


def test_spec_impact_none_without_justification_fails(tmp_path):
    proj = tmp_path / "p"
    _seed_entry_with_intent(proj, "r1", "change")
    _write_work_event(proj, "abc1234", intent="change", spec_impact="none")
    result = check_spec_impact_recorded(proj, "r1", "abc1234")
    assert result.ok is False
    assert result.severity == Severity.ERROR.value


def test_spec_impact_passes_when_commit_touches_spec(tmp_path):
    proj = tmp_path / "p"
    commit = _git_commit(proj, {
        ".shipwright/planning/01-x/spec.md": "| FR-01.01 | x | Must |\n",
        "src/app.py": "x = 1\n",
    }, "feat: add FR")
    _seed_entry_with_intent(proj, "r1", "feature")
    _write_work_event(proj, commit, intent="feature", spec_impact="modify")
    result = check_spec_impact_recorded(proj, "r1", commit)
    assert result.ok is True


def test_spec_impact_fails_when_commit_misses_spec(tmp_path):
    """spec_impact=modify recorded, but the commit touched no planning spec."""
    proj = tmp_path / "p"
    commit = _git_commit(proj, {"src/app.py": "x = 1\n"}, "feat: code only")
    _seed_entry_with_intent(proj, "r1", "feature")
    _write_work_event(proj, commit, intent="feature", spec_impact="modify")
    result = check_spec_impact_recorded(proj, "r1", commit)
    assert result.ok is False
    assert result.severity == Severity.ERROR.value


def test_spec_impact_legacy_event_passes_via_commit_diff(tmp_path):
    """A legacy event with no spec_impact still passes if the commit
    actually touched a planning spec.md (fallthrough path)."""
    proj = tmp_path / "p"
    commit = _git_commit(
        proj, {".shipwright/planning/01-x/spec.md": "x\n"}, "spec change"
    )
    _seed_entry_with_intent(proj, "r1", "feature")
    _write_work_event(proj, commit, intent="feature")  # no spec_impact
    result = check_spec_impact_recorded(proj, "r1", commit)
    assert result.ok is True


def test_spec_impact_skipped_when_git_unavailable(tmp_path):
    """Non-git dir + no spec_impact=none → SKIPPED (cannot inspect commit)."""
    proj = tmp_path / "p"
    _seed_entry_with_intent(proj, "r1", "feature")
    _write_work_event(proj, "abc1234", intent="feature")
    result = check_spec_impact_recorded(proj, "r1", "abc1234")
    assert result.ok is True
    assert result.severity == Severity.SKIPPED.value


def test_spec_impact_in_run_all_checks(tmp_path):
    """Drift guard — run_all_checks must list the spec-impact gate so a
    future refactor can't silently drop it."""
    proj = tmp_path / "p"
    _seed_entry_with_intent(proj, "r1", "feature")
    results = run_all_checks(proj, "r1", commit_hash="abc1234")
    names = [r.name for r in results]
    assert any("spec impact" in n.lower() for n in names), (
        f"spec-impact check missing from run_all_checks; got: {names}"
    )


# ──────────────────────────────────────────────────────────────────────
# Multi-commit-iterate-aware checks (iterate-2026-05-23-verifier-multi-commit-aware)
# ──────────────────────────────────────────────────────────────────────

def test_events_check_finds_event_by_run_id_when_head_differs(tmp_path):
    """Multi-commit iterate scenario: F7 recorded the event with the F6
    commit (e.g. abc1234), but a follow-up commit (def5678) advanced HEAD.
    The verifier passes HEAD as commit_hash + run_id. The run_id lookup
    finds the event with the F6 commit and reports it — no false fail."""
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({
            "type": "work_completed",
            "source": "iterate",
            "commit": "abc1234",
            "adr_id": "iterate-2026-05-23-foo",
        }) + "\n",
        encoding="utf-8",
    )
    result = check_events_has_commit(proj, "def5678", run_id="iterate-2026-05-23-foo")
    assert result.ok is True
    assert "abc1234" in result.detail
    assert "iterate-2026-05-23-foo" in result.detail


def test_events_check_falls_back_to_commit_when_run_id_event_absent(tmp_path):
    """Legacy / non-iterate events that lack adr_id: fallback to commit
    substring search keeps working."""
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": "abc1234"}) + "\n",
        encoding="utf-8",
    )
    # run_id supplied but no event matches it — falls back to commit search.
    result = check_events_has_commit(proj, "abc1234", run_id="iterate-not-recorded")
    assert result.ok is True


def test_events_check_fails_with_helpful_detail_when_both_paths_miss(tmp_path):
    """Neither the commit nor a run_id-tagged event are present — the
    failure detail names both unresolved identifiers for fast diagnosis."""
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": "wrong"}) + "\n",
        encoding="utf-8",
    )
    result = check_events_has_commit(proj, "abc1234", run_id="iterate-foo")
    assert result.ok is False
    assert "abc1234" in result.detail
    assert "iterate-foo" in result.detail


def test_events_check_passes_when_event_has_no_commit_field(tmp_path):
    """Pathological — event present for run_id but missing the commit
    field. F7 did run; treat as pass + flag in detail."""
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "adr_id": "iterate-foo"}) + "\n",
        encoding="utf-8",
    )
    result = check_events_has_commit(proj, "", run_id="iterate-foo")
    assert result.ok is True
    assert "no commit field" in result.detail


def test_spec_impact_resolves_event_by_run_id_in_multi_commit_iterate(tmp_path):
    """Multi-commit iterate: F6 commit touched .shipwright/planning/.../spec.md,
    F7 recorded the event for the F6 commit, then a follow-up F6.5 fix
    commit advanced HEAD without touching the spec. The verifier (passing
    HEAD as commit_hash + the run_id) should find the F7 event by run_id
    and run the spec.md check against the F7 commit — not HEAD."""
    proj = tmp_path / "p"
    # F6 commit touches a spec.md (the iterate's real authored content).
    f6_commit = _git_commit(proj, {
        ".shipwright/planning/01-x/spec.md": "| FR-01.01 | x | Must |\n",
        "src/app.py": "x = 1\n",
    }, "feat: add FR")
    # F6.5 follow-up commit advances HEAD without touching the spec.
    head_commit = _git_commit(proj, {"src/app.py": "x = 2\n"}, "fix: tweak")
    assert f6_commit != head_commit

    _seed_entry_with_intent(proj, "iterate-2026-05-23-foo", "feature")
    # F7 recorded the event against the F6 commit (not HEAD).
    _write_work_event(
        proj, f6_commit, intent="feature", spec_impact="modify",
        adr_id="iterate-2026-05-23-foo",
    )

    # Verifier passes HEAD as commit_hash — but lookup is by run_id.
    result = check_spec_impact_recorded(
        proj, "iterate-2026-05-23-foo", head_commit,
    )
    assert result.ok is True
    assert "1 planning spec.md" in result.detail


def test_spec_impact_falls_back_to_commit_when_run_id_event_absent(tmp_path):
    """When no run_id-tagged event exists, the legacy by-commit lookup
    still works — pinned for back-compat."""
    proj = tmp_path / "p"
    commit = _git_commit(proj, {
        ".shipwright/planning/01-x/spec.md": "spec\n",
    }, "spec change")
    _seed_entry_with_intent(proj, "r1", "feature")
    # Event has no adr_id — the legacy shape.
    _write_work_event(proj, commit, intent="feature", spec_impact="modify")
    result = check_spec_impact_recorded(proj, "r1", commit)
    assert result.ok is True


def test_spec_impact_multi_commit_with_spec_impact_none_still_passes(tmp_path):
    """A multi-commit iterate that recorded spec_impact=none with a
    justification still passes via the run_id lookup, regardless of which
    commit HEAD points at."""
    proj = tmp_path / "p"
    f6 = _git_commit(proj, {"src/app.py": "x = 1\n"}, "feat: no-spec")
    head = _git_commit(proj, {"src/app.py": "x = 2\n"}, "fix: tweak")
    _seed_entry_with_intent(proj, "iterate-r1", "change")
    _write_work_event(
        proj, f6, intent="change", spec_impact="none",
        spec_impact_justification="behavior-preserving refactor", spec_impact_reason_code="behavior-preserving",
        adr_id="iterate-r1",
    )
    result = check_spec_impact_recorded(proj, "iterate-r1", head)
    assert result.ok is True
    assert "spec_impact=none" in result.detail


def test_find_work_event_by_run_id_returns_last_when_multiple_match(tmp_path):
    """Pathological case — two events share the same adr_id (e.g. F7
    re-recorded). The lookup returns the chronologically later one, since
    JSONL is append-ordered and the live record is the most recent."""
    from tools.verifiers.iterate_checks import _find_work_event_by_run_id

    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": "first", "adr_id": "r1"}) + "\n"
        + json.dumps({"type": "work_completed", "commit": "second", "adr_id": "r1"}) + "\n",
        encoding="utf-8",
    )
    evt = _find_work_event_by_run_id(proj, "r1")
    assert evt is not None
    assert evt["commit"] == "second"


def test_find_work_event_by_run_id_returns_none_for_unknown_run_id(tmp_path):
    """Empty / unknown run_id returns None cleanly — callers can fall
    back to other resolution strategies."""
    from tools.verifiers.iterate_checks import _find_work_event_by_run_id

    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({"type": "work_completed", "commit": "x", "adr_id": "other"}) + "\n",
        encoding="utf-8",
    )
    assert _find_work_event_by_run_id(proj, "missing") is None
    assert _find_work_event_by_run_id(proj, "") is None


def test_run_all_checks_passes_run_id_to_events_check(tmp_path):
    """Drift guard for the run_id wiring in run_all_checks: a multi-commit
    iterate where commit_hash != event's commit must pass when the F7 event
    is tagged with the run_id."""
    proj = tmp_path / "p"
    proj.mkdir()
    (proj / "shipwright_run_config.json").write_text(json.dumps({
        "iterate_history": [{"run_id": "iterate-r1", "complexity": "small", "type": "change"}],
    }))
    (proj / "shipwright_events.jsonl").write_text(
        json.dumps({
            "type": "work_completed",
            "commit": "f6abc123",
            "adr_id": "iterate-r1",
        }) + "\n",
        encoding="utf-8",
    )
    # Pass a DIFFERENT commit as HEAD — only the run_id lookup can succeed.
    results = run_all_checks(proj, "iterate-r1", commit_hash="head9999")
    events_check = next(r for r in results if "events.jsonl has commit" in r.name)
    assert events_check.ok is True
    assert "f6abc123" in events_check.detail


# ──────────────────────────────────────────────────────────────────────
# check_test_completeness_ledger — the Test Completeness gate
# (iterate-2026-05-30-test-completeness-gate)
#
# Principle: "testable ⇒ tested". Every behavior the diff introduces is
# either `tested` (with evidence) or `untestable` (with a closed-vocabulary
# structural reason). The escape hatch "could-test-but-didn't" is abolished:
# any other disposition, or untested_testable > 0, fails the gate.
# ──────────────────────────────────────────────────────────────────────


def _write_completeness(proj: Path, block: dict | None, run_id: str = "r1") -> None:
    """Write iterate_latest.test_completeness (None = block absent)."""
    payload: dict = {"iterate_latest": {"run_id": run_id}}
    if block is not None:
        payload["iterate_latest"]["test_completeness"] = block
    (proj / "shipwright_test_results.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


def _complete_block(behaviors: list[dict], **extra) -> dict:
    """Build a status=complete block with derived-clean counts."""
    tested = sum(1 for b in behaviors if b.get("disposition") == "tested")
    untestable = sum(1 for b in behaviors if b.get("disposition") == "untestable")
    block = {
        "status": "complete",
        "behaviors": behaviors,
        "counts": {
            "testable": tested,
            "tested": tested,
            "untestable": untestable,
            "untested_testable": 0,
        },
    }
    block.update(extra)
    return block


def test_completeness_fails_when_the_f5c_entry_is_missing(tmp_path):
    """Was `..._skipped_when_run_id_missing`, and the skip WAS the defect: the
    complexity comes from that entry, so SKIPPED answered "not applicable" to a
    question never asked — at F11 its absence means F5c did not run."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    proj.mkdir()
    result = check_test_completeness_ledger(proj, "absent")
    assert result.is_failure
    assert "F5c" in result.detail


@pytest.mark.covers("FR-01.11")
def test_completeness_trivial_without_a_row_fails(tmp_path):
    """U3: trivial is no longer skipped — it owes the one recorded default row."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    _seed_iterate_entry(proj := tmp_path / "webui", "r1", "trivial")
    _write_completeness(proj, None)  # no block — a finding now, not an exemption
    assert (r := check_test_completeness_ledger(proj, "r1")).is_failure and "trivial-auto" in r.detail


def test_completeness_fails_when_results_missing_at_small(tmp_path):
    """Graduated coverage: enforced at SMALL (stricter than F0.5's medium+)."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "small")
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert result.severity == Severity.ERROR.value
    assert "shipwright_test_results.json" in result.detail


def test_completeness_fails_when_block_missing_at_medium(tmp_path):
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, None)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "test_completeness" in result.detail
    assert "missing" in result.detail.lower()


def test_completeness_fails_when_results_malformed(tmp_path):
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    (proj / "shipwright_test_results.json").write_text("{nope", encoding="utf-8")
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "unreadable" in result.detail.lower()


def test_completeness_fails_when_untested_testable_positive(tmp_path):
    """The core rule — a declared testable-but-untested count > 0 blocks."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    block = _complete_block([
        {"behavior": "happy path", "disposition": "tested", "evidence": "t::a PASSED"},
    ])
    block["counts"]["untested_testable"] = 2  # operator left 2 testable behaviors unprobed
    _write_completeness(proj, block)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert result.severity == Severity.ERROR.value
    assert "untested" in result.detail.lower()


def test_completeness_fails_for_escape_hatch_disposition(tmp_path):
    """Kill the escape hatch: 'deferred'/'untested'/'acceptable' are NOT
    valid dispositions. Only 'tested' or 'untestable' are allowed."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    block = _complete_block([
        {"behavior": "edge case X", "disposition": "deferred",
         "reason": "ran out of time"},
    ])
    _write_completeness(proj, block)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "disposition" in result.detail.lower() or "deferred" in result.detail.lower()


def test_completeness_fails_for_bad_reason_code(tmp_path):
    """An 'untestable' behavior must cite a reason_code from the closed
    vocabulary — a free-text excuse does not pass."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    block = _complete_block([
        {"behavior": "weird path", "disposition": "untestable",
         "reason_code": "too-hard", "reason": "meh"},
    ])
    _write_completeness(proj, block)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "reason_code" in result.detail.lower() or "too-hard" in result.detail


def test_completeness_passes_when_all_tested(tmp_path):
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, _complete_block([
        {"behavior": "happy path", "disposition": "tested", "evidence": "t::a PASSED"},
        {"behavior": "error path", "disposition": "tested", "evidence": "t::b PASSED"},
    ]))
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is True


def test_completeness_passes_with_valid_untestable(tmp_path):
    """A mix of tested + untestable-with-valid-reason and zero untested
    testable behaviors passes."""
    from tools.verifiers.iterate_checks import (
        UNTESTABLE_REASON_CODES, check_test_completeness_ledger,
    )
    assert "requires-prod-credential" in UNTESTABLE_REASON_CODES
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, _complete_block([
        {"behavior": "send live email", "disposition": "untestable",
         "reason_code": "requires-prod-credential",
         "reason": "needs the real SMTP secret, absent from CI"},
        {"behavior": "parse address", "disposition": "tested",
         "evidence": "t::parse PASSED"},
    ]))
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is True


def test_completeness_na_without_justification_fails(tmp_path):
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "small")
    _write_completeness(proj, {"status": "n/a", "behaviors": [], "counts": {}})
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "justification" in result.detail.lower()


def test_completeness_na_with_justification_passes(tmp_path):
    """status=n/a is honest only with a structural justification (e.g. a
    pure docs/markdown change with no runtime behavior)."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "small")
    _write_completeness(proj, {
        "status": "n/a", "behaviors": [], "counts": {},
        "justification": "markdown-only edit; no executable behavior changed",
    })
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is True


def test_completeness_na_forbidden_at_medium(tmp_path):
    """n/a is the 'no testable behavior' claim — forbidden at medium+ (a
    medium iterate has testable behavior by definition). Closes the residual
    escape hatch a free-text n/a would otherwise leave open."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, {
        "status": "n/a", "behaviors": [], "counts": {},
        "justification": "claims nothing testable",
    })
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "n/a" in result.detail.lower()


def test_completeness_rejects_bool_untested_testable(tmp_path):
    """`untested_testable: false` (a JSON bool) must NOT satisfy the int==0
    contract — bool is an int subclass in Python."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    block = _complete_block([
        {"behavior": "x", "disposition": "tested", "evidence": "t::x PASSED"},
    ])
    block["counts"]["untested_testable"] = False
    _write_completeness(proj, block)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "untested" in result.detail.lower()


def test_completeness_fails_on_enumeration_gap(tmp_path):
    """Under-enumeration guard: if the basis reports more ACs than the
    ledger covers, the gate fails even though every listed row is tested."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    block = _complete_block(
        [{"behavior": "ac1", "disposition": "tested", "evidence": "t::a PASSED"}],
        enumeration_basis={"acs": 5, "covered_acs": 3},
    )
    _write_completeness(proj, block)
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False
    assert "enumerat" in result.detail.lower()


def test_completeness_complete_requires_non_empty_behaviors(tmp_path):
    """status=complete with an empty behavior list is incoherent — a small+
    iterate that changed runtime behavior must enumerate at least one."""
    from tools.verifiers.iterate_checks import check_test_completeness_ledger
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, {"status": "complete", "behaviors": [],
                               "counts": {"untested_testable": 0}})
    result = check_test_completeness_ledger(proj, "r1")
    assert result.ok is False


def test_completeness_in_run_all_checks(tmp_path):
    """Drift guard — run_all_checks must list the completeness gate so a
    future refactor can't silently drop it (mirrors the spec-impact guard)."""
    proj = tmp_path / "webui"
    _seed_iterate_entry(proj, "r1", "medium")
    _write_completeness(proj, _complete_block([
        {"behavior": "x", "disposition": "tested", "evidence": "t::x PASSED"},
    ]))
    results = run_all_checks(proj, "r1", commit_hash="abc1234")
    names = [r.name.lower() for r in results]
    assert any("completeness" in n for n in names), (
        f"test-completeness check missing from run_all_checks; got: {names}"
    )
