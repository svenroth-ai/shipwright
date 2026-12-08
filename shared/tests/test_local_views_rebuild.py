"""Where the views are no longer tracked, the Stop hooks rebuild them; where they are, nothing is touched (C1).

Also the conditions around the removal itself: a committed ignore rule, the durable opt-out, and the copy on
disk while the branch is brought up to date.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))

from _local_views_fixtures import HANDOFF, INBOX, REPO_ROOT, RULES, git, project, tracked, write  # noqa: E402
from lib.campaign_wave import write_wave_aware_handoff  # noqa: E402
from lib.local_views import SPARE_DIR, hold_staged_untracks, restage_untracks, untrack_local_views  # noqa: E402
from tools.verifiers.derived_snapshot_gate import check_no_derived_snapshots_committed  # noqa: E402

CANON = "---\ncanon_generated: true\nrun_id: \"r\"\nphase: \"iterate\"\n---\nthe finalization's note\n"


def _stop_handoff(root: Path, content: str) -> None:
    runtime = root / ".shipwright" / "agent_docs" / "runtime"
    write_wave_aware_handoff(root, "s", content, None, None, runtime, runtime / "session_handoff.md")


def _stop_inbox(root: Path) -> None:
    hook = REPO_ROOT / "shared" / "scripts" / "hooks" / "aggregate_triage_on_stop.py"
    env = {k: v for k, v in os.environ.items() if not k.startswith("SHIPWRIGHT_")}
    done = subprocess.run([sys.executable, str(hook)], cwd=root, input=json.dumps({}), env=env,
                          capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr


@pytest.mark.covers("FR-01.11/AC130")
def test_stop_hooks_rebuild_a_view_git_neither_tracks_nor_sees(tmp_path):
    root = project(tmp_path)
    git(root, "rm", "-q", "--cached", HANDOFF, INBOX)
    git(root, "commit", "-qm", "chore: stop tracking")
    (root / HANDOFF).unlink()  # what a pull of the merged removal does
    (root / INBOX).unlink()

    _stop_handoff(root, "rebuilt note\n")
    _stop_inbox(root)

    assert (root / HANDOFF).read_text(encoding="utf-8").startswith("rebuilt note\n")
    assert (root / INBOX).is_file()
    assert not git(root, "status", "--porcelain", "--", HANDOFF, INBOX)

    _stop_handoff(root, "a later note\n")  # its own earlier output is refreshed
    assert (root / HANDOFF).read_text(encoding="utf-8").startswith("a later note\n")


@pytest.mark.covers("FR-01.11/AC130")
@pytest.mark.parametrize("theirs", ["my own hand-written note\n", "# Build handoff\nsection 3 of 7\n", CANON, "edited"],
                         ids=["hand-written", "build-handoff", "finalization", "edited-session-end-note"])
def test_a_session_end_leaves_everyone_elses_note_alone(tmp_path, theirs):
    root = project(tmp_path)
    git(root, "rm", "-q", "--cached", HANDOFF, INBOX)
    git(root, "commit", "-qm", "chore: stop tracking")
    if theirs == "edited":
        (root / HANDOFF).unlink()
        _stop_handoff(root, "rebuilt note\n")
        theirs = "added by hand\n" + (root / HANDOFF).read_text(encoding="utf-8")
    write(root, HANDOFF, theirs)
    write(root, INBOX, theirs)

    _stop_handoff(root, "a session-end note\n")
    _stop_inbox(root)

    assert (root / HANDOFF).read_text(encoding="utf-8") == theirs
    assert (root / INBOX).read_text(encoding="utf-8") == theirs


@pytest.mark.covers("FR-01.11/AC130")
@pytest.mark.parametrize("ignore", [RULES, ""], ids=["ignored-but-tracked", "tracked-and-not-ignored"])
def test_stop_hooks_never_write_over_a_tracked_view(tmp_path, ignore):
    root = project(tmp_path, ignore=ignore)

    _stop_handoff(root, "a session-end note\n")
    _stop_inbox(root)

    assert (root / HANDOFF).read_text(encoding="utf-8") == "handoff v1\n"
    assert (root / INBOX).read_text(encoding="utf-8") == "inbox v1\n"
    assert not git(root, "status", "--porcelain", "--", HANDOFF, INBOX)


@pytest.mark.covers("FR-01.11/AC130")
def test_an_uncommitted_ignore_rule_stages_nothing(tmp_path):
    root = project(tmp_path, ignore="")
    write(root, ".gitignore", f"/.shipwright/runtime/\n{RULES}")

    result = untrack_local_views(root)

    assert result["staged"] == [] and all("not committed" in s for s in result["skipped"]) and len(result["skipped"]) == 2
    assert tracked(root, HANDOFF) and tracked(root, INBOX)


@pytest.mark.covers("FR-01.11/AC130")
def test_a_committed_negation_keeps_a_view_tracked_for_good(tmp_path):
    root = project(tmp_path, ignore=f"{RULES}!/{HANDOFF}\n")
    assert untrack_local_views(root) == {"staged": [INBOX], "skipped": []}
    assert tracked(root, HANDOFF)


@pytest.mark.covers("FR-01.11/AC131")
def test_the_finishing_check_exempts_no_other_snapshot(tmp_path):
    root = project(tmp_path)
    other = ".shipwright/agent_docs/build_dashboard.md"
    write(root, other, "d\n")
    git(root, "add", "-f", other)
    git(root, "commit", "-qm", "chore: a dashboard")
    write(root, ".gitignore", f"/.shipwright/runtime/\n{RULES}/{other}\n")
    git(root, "add", ".gitignore")
    git(root, "commit", "-qm", "chore: ignore it")
    git(root, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(root, "checkout", "-q", "-b", "iterate/x")
    git(root, "rm", "-q", "--cached", other)
    git(root, "commit", "-qm", "feat: remove another snapshot")
    result = check_no_derived_snapshots_committed(root, "r", git(root, "rev-parse", "HEAD"))
    assert result.ok is False and other in result.detail


@pytest.mark.covers("FR-01.11/AC131")
def test_the_held_bytes_are_on_disk_before_the_checkout_replaces_them(tmp_path):
    root = project(tmp_path)
    write(root, HANDOFF, "only copy of this run's note\n")
    untrack_local_views(root)

    held = hold_staged_untracks(root)  # a process killed here leaves HEAD's version at the usual path

    assert (root / HANDOFF).read_text(encoding="utf-8") == "handoff v1\n"
    copies = [p.read_text(encoding="utf-8") for p in (root / SPARE_DIR).glob("session_handoff*.md")]
    assert "only copy of this run's note\n" in copies
    assert restage_untracks(root, held) == []
