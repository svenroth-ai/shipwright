"""U2d: ``intent_confirm_run`` prepare and deliver against a real local origin: ownership, resume after a failed delivery, cleanup, the F11 intent check."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _intent_confirm_helpers import _answered, _doc, _git, _write_intent, make_repo  # noqa: E402

from lib import intent_confirm_run as run  # noqa: E402
from lib.intent_parser import format_intent, parse_intent  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC164", "FR-01.11/AC165")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):      # CI has no global git identity; the command commits in the worktree
        monkeypatch.setenv(f"GIT_{who}_NAME", "t")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "t@example.invalid")
    return make_repo(tmp_path)


def test_prepare_gives_the_session_its_own_worktree_and_resumes_it(repo):
    first = run.prepare(repo, "sess-a")
    assert first["status"] == "ready" and first["open"][0] == "INT-01" and first["branch"].startswith("iterate/intent-confirm-")
    assert (Path(first["project_root"]) / ".shipwright/planning/intent.md").is_file()
    assert run.prepare(repo, "sess-a")["run_id"] == first["run_id"]      # same session: resumed, no second worktree


def test_prepare_with_nothing_open_removes_the_worktree_again(repo):
    _write_intent(repo, _doc(("INT-01", "SCN-01", "CAP-01", "CAP-02", "CAP-03")))
    _git(repo, "commit", "-q", "-am", "all confirmed")
    _git(repo, "push", "-q", "origin", "main")
    assert run.prepare(repo, "sess-b") == {"status": "nothing_open"}
    assert ".worktrees" not in _git(repo, "worktree", "list")      # the pytest folder name itself may contain the slug
    assert run.live_run(repo, "sess-b") is None


def test_prepare_refuses_a_session_inside_another_unfinished_run(repo):
    other = subprocess.run([sys.executable, str(Path(run.__file__).resolve().parent.parent / "tools" / "setup_iterate_worktree.py"), "--project-root", str(repo),
                            "--slug", "other-change", "--run-id", "iterate-2026-12-15-other-change", "--session-id", "sess-c"], capture_output=True, check=False)
    assert other.returncode == 0
    refused = run.prepare(repo, "sess-c")
    assert refused["status"] == "refused" and "iterate-2026-12-15-other-change" in refused["reason"]


def test_deliver_refuses_a_tree_that_is_not_an_intent_confirm_worktree(repo):
    assert run.deliver(repo, "iterate-2026-12-15-x", "s")["status"] == "refused"


def test_deliver_refuses_when_other_files_changed(repo):
    ready = run.prepare(repo, "sess-d")
    root = Path(ready["project_root"])
    (root / "notes.txt").write_text("stray", encoding="utf-8")
    refused = run.deliver(root, ready["run_id"], "sess-d")
    assert refused["status"] == "refused" and refused["paths"] == ["notes.txt"]


def test_deliver_commits_only_intent_and_records_then_hands_the_pr_to_deliver_pr(repo, monkeypatch):
    ready = run.prepare(repo, "sess-e")
    root = Path(ready["project_root"])
    doc = parse_intent((root / ".shipwright/planning/intent.md").read_text(encoding="utf-8"))
    _answered(root, doc)
    calls = {}

    def fake_push(r, run_id, branch, report, resume=False):
        calls["files"] = _git(r, "status", "--porcelain").split("\n")
        return {"status": "pr_open", "pr": "https://example.invalid/pr/1", "head": "abc", "repo": "o/r"}

    class Done:
        returncode, stdout, stderr = 0, "MERGED", ""
    seen, real = [], subprocess.run
    monkeypatch.setattr(run, "commit_push_pr", fake_push)
    monkeypatch.setattr(run.subprocess, "run", lambda argv, **kw: real(argv, **kw) if argv[0] == "git" else (seen.append(argv), Done())[1])
    done = run.deliver(root, ready["run_id"], "sess-e")
    assert done["status"] == "delivered" and "CAP-01" in done["report"]["confirmed"]
    assert any("deliver_pr.py" in str(a) for a in seen[0]) and "--verified-commit" in seen[0]
    assert any(".shipwright/planning/intent.md" in ln for ln in calls["files"])


# ---- review findings: exact ownership, resume after a failed delivery, cleanup ---------------------------------------------------
def test_an_ordinary_iterate_with_the_same_prefix_is_neither_resumed_nor_delivered(repo):
    setup = Path(run.__file__).resolve().parent.parent / "tools" / "setup_iterate_worktree.py"
    made = subprocess.run([sys.executable, str(setup), "--project-root", str(repo), "--slug", "intent-confirm-command", "--run-id",
                           "iterate-2026-12-15-intent-confirm-command", "--session-id", "sess-f"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    root = Path(json.loads(made.stdout)["project_root"])
    refused = run.prepare(repo, "sess-f")
    assert refused["status"] == "refused" and "iterate-2026-12-15-intent-confirm-command" in refused["reason"]
    assert run.deliver(root, "iterate-2026-12-15-intent-confirm-command", "sess-f")["status"] == "refused"


def test_deliver_refuses_when_the_session_pointer_names_another_worktree(repo):
    ready = run.prepare(repo, "sess-g")
    other = run.prepare(repo, "sess-h")
    refused = run.deliver(Path(other["project_root"]), other["run_id"], "sess-g")
    assert refused["status"] == "refused" and "does not name" in refused["reason"] and ready["status"] == "ready"


def test_a_second_deliver_after_a_failed_push_resumes_and_never_tears_the_commit_down(repo, monkeypatch):
    ready = run.prepare(repo, "sess-i")
    root = Path(ready["project_root"])
    _answered(root, parse_intent((root / ".shipwright/planning/intent.md").read_text(encoding="utf-8")))
    _git(root, "update-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    real = subprocess.run

    def fail_push(argv, **kw):
        if argv[0] == "git" and "push" in argv:
            return subprocess.CompletedProcess(argv, 1, "", "network down")
        return real(argv, **kw)
    monkeypatch.setattr(run.subprocess, "run", fail_push)
    first = run.deliver(root, ready["run_id"], "sess-i")
    assert first["status"] == "refused" and "push failed" in first["reason"] and first["head"]
    monkeypatch.setattr(run.subprocess, "run", real)
    seen = {}
    monkeypatch.setattr(run, "commit_push_pr", lambda r, rid, br, rep, resume=False: (seen.update(resume=resume), {"status": "refused", "reason": "stop here"})[1])
    second = run.deliver(root, ready["run_id"], "sess-i")
    assert seen["resume"] is True and second["reason"] == "stop here"      # carried on from the commit, did not report nothing_confirmed
    assert root.is_dir() and ".worktrees" in _git(repo, "worktree", "list")


def test_teardown_keeps_the_pointer_when_the_worktree_cannot_be_removed(repo, monkeypatch):
    ready = run.prepare(repo, "sess-j")
    real = run._git
    monkeypatch.setattr(run, "_git", lambda root, *a, **k: subprocess.CompletedProcess(a, 1, "", "locked") if a[:2] == ("worktree", "remove") else real(root, *a, **k))
    monkeypatch.setattr(run.shutil, "rmtree", lambda *a, **k: None)      # the fallback cannot remove it either
    problems = run.teardown(repo, Path(ready["project_root"]), ready["branch"], "sess-j")
    assert problems and run.live_run(repo, "sess-j") is not None


def test_teardown_falls_back_to_deleting_the_folder_when_git_cannot(repo, monkeypatch):
    ready = run.prepare(repo, "sess-j2")
    real = run._git
    monkeypatch.setattr(run, "_git", lambda root, *a, **k: subprocess.CompletedProcess(a, 1, "", "locked") if a[:2] == ("worktree", "remove") else real(root, *a, **k))
    assert run.teardown(repo, Path(ready["project_root"]), ready["branch"], "sess-j2") == []
    assert run.live_run(repo, "sess-j2") is None


def test_stray_paths_survive_a_rename_entry(repo):
    ready = run.prepare(repo, "sess-k")
    root = Path(ready["project_root"])
    (root / "a.txt").write_text("a", encoding="utf-8")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "x")
    _git(root, "mv", "a.txt", "b.txt")
    assert run.stray_paths(root) == ["b.txt"]


# ---- doubt-review findings ----------------------------------------------------------------------------------------------------
def _prepared(repo, session):
    ready = run.prepare(repo, session)
    root = Path(ready["project_root"])
    return ready, root, parse_intent((root / ".shipwright/planning/intent.md").read_text(encoding="utf-8"))


def test_the_triage_sweep_commit_every_new_branch_starts_with_is_not_a_resume(repo, monkeypatch):
    ready, root, doc = _prepared(repo, "sess-l")
    (root / "triage.log").write_text("x", encoding="utf-8")
    _git(root, "add", "triage.log")
    _git(root, "commit", "-q", "-m", "chore(triage): sweep 2 outbox append(s) into branch")
    _answered(root, doc)
    seen = {}
    monkeypatch.setattr(run, "commit_push_pr", lambda r, rid, br, rep, resume=False: (seen.update(resume=resume, ids=rep["confirmed"]), {"status": "refused", "reason": "stop"})[1])
    run.deliver(root, ready["run_id"], "sess-l")
    assert seen["resume"] is False and "CAP-01" in seen["ids"]      # confirm ran: the operator's answers are committed, not skipped


def test_a_foreign_commit_on_the_branch_refuses_before_anything_is_pushed(repo):
    ready, root, doc = _prepared(repo, "sess-m")
    (root / "other.txt").write_text("x", encoding="utf-8")
    _git(root, "add", "other.txt")
    _git(root, "commit", "-q", "-m", "feat: something else")
    _answered(root, doc)
    refused = run.deliver(root, ready["run_id"], "sess-m")
    assert refused["status"] == "refused" and refused["commits"] == ["feat: something else"]


def test_resume_with_new_uncommitted_answers_refuses_instead_of_losing_them(repo, monkeypatch):
    ready, root, doc = _prepared(repo, "sess-n")
    _answered(root, doc)
    real = subprocess.run
    monkeypatch.setattr(run.subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "", "down") if argv[0] == "git" and "push" in argv else real(argv, **kw))
    assert run.deliver(root, ready["run_id"], "sess-n")["status"] == "refused"
    monkeypatch.setattr(run.subprocess, "run", real)
    (root / ".shipwright/planning/intent.md").write_text("changed again", encoding="utf-8")
    again = run.deliver(root, ready["run_id"], "sess-n")
    assert again["status"] == "refused" and again["paths"] == [".shipwright/planning/intent.md"] and root.is_dir()


def test_the_intent_check_refuses_a_hidden_confirmed_element_removed_before_the_push(repo):
    confirmed = _doc(("SCN-01",))
    _write_intent(repo, confirmed)
    _git(repo, "commit", "-q", "-am", "scenario confirmed earlier")
    _git(repo, "push", "-q", "origin", "main")
    ready, root, doc = _prepared(repo, "sess-o")
    doc["scenarios"] = []      # the open-only dialog never shows SCN-01, so nobody would notice it vanish
    (root / ".shipwright/planning/intent.md").write_text(format_intent(doc), encoding="utf-8", newline="\n")
    _answered(root, doc)
    refused = run.deliver(root, ready["run_id"], "sess-o")
    assert refused["status"] == "refused" and "SCN-01" in refused["reason"] and "nothing was pushed" in refused["reason"]


def test_a_session_without_a_pointer_cannot_deliver_another_sessions_worktree(repo):
    ready, root, _doc_ = _prepared(repo, "sess-p")
    assert run.deliver(root, ready["run_id"], "session-without-pointer")["status"] == "refused"


def test_a_surviving_pointer_of_a_finished_but_unmerged_run_is_never_overwritten(repo):
    setup = Path(run.__file__).resolve().parent.parent / "tools" / "setup_iterate_worktree.py"
    made = subprocess.run([sys.executable, str(setup), "--project-root", str(repo), "--slug", "later-change", "--run-id", "iterate-2026-12-15-later-change",
                           "--session-id", "sess-q"], capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    root = Path(json.loads(made.stdout)["project_root"])
    entry = root / ".shipwright" / "agent_docs" / "iterates" / "iterate-2026-12-15-later-change.json"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("{}", encoding="utf-8")      # F5c wrote the entry, F11 has not retired the pointer yet
    assert run.prepare(repo, "sess-q")["status"] == "refused"
