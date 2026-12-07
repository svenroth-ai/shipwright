"""The release and the doc inbox: waiting notes never hold a release, and what routing wrote ships with it."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from lib import release_aggregate, release_commit, release_concurrent, release_verify
from lib.release_runner import CmdResult, Recorder

pytestmark = pytest.mark.covers("FR-01.11")

_PLUGIN = Path(__file__).resolve().parents[1]
_TRIAGE = ".shipwright/triage.jsonl"


def _run(tmp_path: Path, stdout: str, *, dry_run: bool) -> tuple[int, dict]:
    def runner(key, argv, cwd, **opts):
        return CmdResult(key, tuple(argv), 0, stdout if key.startswith("decisions") else "{}")

    return release_aggregate.aggregate(Recorder(runner, tmp_path), _PLUGIN, version="1.3.0", dry_run=dry_run)


@pytest.mark.covers("FR-01.11/AC119")
@pytest.mark.parametrize("dry_run, slot", [(False, "decisions"), (True, "decisions_preview")])
def test_waiting_notes_are_announced_and_do_not_fail_the_release(tmp_path, dry_run, slot):
    line = "ROUTING: " + json.dumps({"applied": [], "pending": ["a.md", "b.md"], "commit_paths": [], "dry_run": dry_run})
    code, out = _run(tmp_path, line, dry_run=dry_run)
    assert code == 0 and slot in out and out["inbox"]["pending"] == 2
    [notice] = out["notices"]
    assert "2 note(s) wait" in notice and "route_bullets.py" in notice


def test_a_routing_warning_reaches_the_release_output(tmp_path):
    line = "ROUTING: " + json.dumps({"applied": [], "pending": [], "commit_paths": [],
                                     "warnings": ["bullets/a.md: answer it again"], "dry_run": False})
    code, out = _run(tmp_path, line, dry_run=False)
    assert code == 0 and out["notices"] == ["doc inbox: bullets/a.md: answer it again"]


def test_an_empty_inbox_adds_nothing(tmp_path):
    code, out = _run(tmp_path, "aggregated 0", dry_run=False)
    assert code == 0 and "inbox" not in out and not out.get("notices")


def test_a_card_file_written_by_routing_is_part_of_the_release_commit(tmp_path):
    (tmp_path / ".shipwright").mkdir()
    (tmp_path / _TRIAGE).write_text("{}\n", encoding="utf-8")
    state = {"routing_paths": [_TRIAGE]}
    assert _TRIAGE in release_commit.release_paths_of(tmp_path, state)
    assert _TRIAGE in release_commit.commit_pathspec(tmp_path, state)[2]
    assert "routing_paths" in release_concurrent.CARRIED


def test_the_inbox_folders_are_not_unconsumed_decision_drops():
    assert release_verify.INBOX_DIRS == ("bullets", "routing")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


@pytest.mark.covers("FR-01.11/AC120")
def test_a_real_routing_leaves_nothing_outside_the_release_pathspec(tmp_path, monkeypatch):
    """The real aggregate_decisions run on a real inbox: what it wrote is what the release commits."""
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    shared = _PLUGIN.parents[1] / "shared" / "scripts"
    root = tmp_path / "repo"
    docs = root / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "conventions.md").write_text("# Conventions\n\n## Learnings\n", encoding="utf-8")
    (root / ".gitignore").write_text(".shipwright/locks/\n*.lock\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "work")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")

    def tool(name: str, *args: str) -> str:
        return subprocess.run(["uv", "run", str(shared / "tools" / name), "--project-root", str(root), *args],
                              capture_output=True, text=True, encoding="utf-8", check=True).stdout

    notes = [tool("write_doc_bullet.py", "--target", "learnings", "--run-id", f"build-{n}",
                  "--text", f"- (2026-11-06) build \u2014 lesson {n}.").strip() for n in ("one", "two")]
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    tool("route_bullets.py", "--answer", Path(notes[0]).name, "check")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "answered")

    out = release_aggregate._routing(tool("aggregate_decisions.py"), shared.parent)
    assert out["inbox"]["pending"] == 1 and out["inbox"]["commit_paths"] == [_TRIAGE]
    paths = release_commit.commit_pathspec(root, {"routing_paths": out["inbox"]["commit_paths"]})[2]
    dirty = [line[3:] for line in _git(root, "status", "--porcelain", "-uall").splitlines()]
    assert dirty and all(any(d == p or d.startswith(p.rstrip("/") + "/") for p in paths) for d in dirty), (dirty, paths)


def _waiting_note(root: Path) -> None:
    bullets = root / ".shipwright/agent_docs/decision-drops/bullets"
    bullets.mkdir(parents=True)
    (bullets / "conventions--x--00000000--00000000.md").write_text("- x\n", encoding="utf-8")


def _release_with_reviewers(root: Path, reply: str, *, exit_code: int = 0, dry_run: bool = False, applied=("r.md",)):
    calls: list[str] = []
    routing = "ROUTING: " + json.dumps({"applied": [{"file": f, "answer": "rule"} for f in applied], "pending": ["a.md"],
                                        "commit_paths": [], "dry_run": dry_run})

    def runner(key, argv, cwd, **opts):
        calls.append(key)
        if key == "note-panel-status":
            assert "--status" in argv
            return CmdResult(key, tuple(argv), exit_code, reply)
        if key == "note-panel":
            assert opts["timeout"] == release_aggregate.PANEL_TIMEOUT and "judge_doc_notes.py" in argv[2]
            return CmdResult(key, tuple(argv), exit_code, reply)
        return CmdResult(key, tuple(argv), 0, routing if key.startswith("decisions") else "{}")

    code, out = release_aggregate.aggregate(Recorder(runner, root), _PLUGIN, version="1.3.0", dry_run=dry_run)
    return code, out, calls


@pytest.mark.covers("FR-01.11/AC123")
def test_an_unattended_release_asks_reviewers_first_and_names_only_what_needs_the_operator(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "unit")
    _waiting_note(tmp_path)
    reply = json.dumps({"enabled": True, "voices": ["claude", "gpt", "glm"], "ruled": ["r.md"], "removed": [],
                        "operator": ["a.md"], "undecided": [], "problems": []})
    code, out, calls = _release_with_reviewers(tmp_path, reply)
    assert code == 0 and calls.index("note-panel") < calls.index("decisions")
    assert any("1 doc note(s) need your decision" in n and "--needs-me" in n for n in out["notices"])
    assert any("1 new rule(s) [r.md]" in n and "decided.jsonl" in n for n in out["notices"])
    assert not any("wait in the doc inbox" in n for n in out["notices"])


@pytest.mark.covers("FR-01.11/AC124")
@pytest.mark.parametrize("reply, exit_code, said", [
    ("", 124, "did not run (exit 124)"),
    ("not json", 0, "did not run (exit 0)"),
    (json.dumps({"enabled": True, "undecided": ["a.md"], "problems": ["reviewer glm: error"]}), 0, "not decided"),
])
def test_reviewers_that_fail_never_fail_the_release(tmp_path, reply, exit_code, said):
    _waiting_note(tmp_path)
    code, out, _calls = _release_with_reviewers(tmp_path, reply, exit_code=exit_code)
    assert code == 0 and out["status"] == "ok" and any(said in n for n in out["notices"])


@pytest.mark.parametrize("enabled", [True, False])
def test_the_preview_asks_no_reviewer_and_respects_the_switch(tmp_path, enabled):
    _waiting_note(tmp_path)
    code, out, calls = _release_with_reviewers(tmp_path, json.dumps({"enabled": enabled}), dry_run=True)
    assert code == 0 and "note-panel" not in calls and "note-panel-status" in calls
    assert any("wait in the doc inbox" in n for n in out["notices"])
    assert any("the real run asks reviewers" in n for n in out["notices"]) is enabled


def test_an_agreed_note_that_routing_did_not_apply_is_not_reported_as_done(tmp_path):
    _waiting_note(tmp_path)
    reply = json.dumps({"enabled": True, "voices": ["claude"], "ruled": ["r.md"], "removed": ["d.md"]})
    _code, out, _calls = _release_with_reviewers(tmp_path, reply, applied=())
    assert any("2 doc note(s) the reviewers agreed on were not applied" in n for n in out["notices"])
    assert not any("new rule(s)" in n for n in out["notices"])
