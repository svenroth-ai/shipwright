"""A refused evidence shrink leaves a tree the operator-approved rerun can release (#1346), on real git."""

# ruff: noqa: F811 - `work` is the imported fixture, requested by name
from __future__ import annotations

import json
from pathlib import Path

import pytest

import release
from lib import release_concurrent, release_runstate, release_sync
from lib.release_runner import CmdResult, Recorder, subprocess_runner

from .test_release_stop3_commit import (  # noqa: F401 - `work` is the fixture
    EVIDENCE, GRADE, PLUGIN, VERSION, commit_and_tag, git, passing_tools, state, work, write,
)


def sync_tools(script):
    """The real manifest sync and git; the event fold and the evidence refresh answer what ``script`` says, in turn."""
    def tools(key, argv, cwd, **opts):
        if key == "fold-events":
            return CmdResult(key, tuple(argv), 0, json.dumps({"status": "not_applicable"}))
        if key == "evidence":
            answer = script.pop(0)
            if answer["status"] != "ok":
                write(Path(cwd), GRADE, '{"type":"grade_snapshot"}\n')  # the refresh never takes an event back
            return CmdResult(key, tuple(argv), 0 if answer["status"] == "ok" else 1, json.dumps(answer))
        return passing_tools(key, argv, cwd, **opts) if key.startswith("verify") else subprocess_runner(key, argv, cwd, **opts)
    return tools


@pytest.mark.covers("FR-01.09/AC17")
def test_a_refused_shrink_leaves_a_tree_the_approved_rerun_can_release(work):
    write(work, "package.json", '{\n  "name": "x",\n  "version": "1.2.0"\n}\n')
    write(work, ".shipwright/config/shipwright_changelog_config.json", json.dumps({"published_manifests": [{"path": "package.json", "format": "package_json"}]}))
    git(work, "add", "package.json", ".shipwright/config")
    git(work, "commit", "-q", "-m", "chore: manifest", "--", "package.json", ".shipwright/config")
    refused = {"status": "content_floor", "violations": {EVIDENCE: "under 50%"}}
    script = [refused, {"status": "ok", "evidence_pathspec": [EVIDENCE], "allow_shrink": {"waived": [EVIDENCE]}}]
    runner = Recorder(sync_tools(script), work)

    code, out = release_sync.sync(runner, PLUGIN, version=VERSION)
    assert "evidence" in out, out
    assert code == 1 and out["evidence"]["violations"] == refused["violations"] and out["manifests"]["restored"] is True
    assert git(work, "status", "--porcelain", "--", "package.json") == ""
    assert release_runstate.stored(work, VERSION) is None or "evidence_pathspec" not in release_runstate.stored(work, VERSION)

    code, out = release_sync.sync(Recorder(sync_tools(script), work), PLUGIN, version=VERSION, allow_shrink=(EVIDENCE,))
    assert code == 0 and out["evidence"]["waived"] == [EVIDENCE] and out["events"]["pathspec"] == [GRADE]
    code, out = commit_and_tag(work)
    assert code == 0, out
    assert {"package.json", GRADE} <= set(git(work, "show", "--name-only", "--format=", "HEAD").splitlines())


@pytest.mark.covers("FR-01.09/AC17")
@pytest.mark.parametrize("approved", [(), (EVIDENCE, "b.md")])
def test_the_override_reaches_the_refresh_only_for_the_named_documents(work, approved):
    seen: list[str] = []

    def tools(key, argv, cwd, **opts):
        if key == "evidence":
            seen.extend(argv)
        return CmdResult(key, tuple(argv), 0, json.dumps({"status": "ok", "manifest_pathspec": [], "evidence_pathspec": []}))

    release_sync.sync(Recorder(tools, work), PLUGIN, version=VERSION, allow_shrink=approved)
    assert [seen[i + 1] for i, a in enumerate(seen) if a == "--allow-shrink-only"] == list(approved) and "--allow-shrink" not in seen


@pytest.mark.covers("FR-01.09/AC17")
def test_a_manifest_edited_during_the_refresh_is_left_alone_and_named(work):
    write(work, "package.json", '{\n  "name": "x",\n  "version": "1.2.0"\n}\n')
    write(work, ".shipwright/config/shipwright_changelog_config.json", json.dumps({"published_manifests": [{"path": "package.json", "format": "package_json"}]}))
    git(work, "add", "package.json", ".shipwright/config")
    git(work, "commit", "-q", "-m", "chore: manifest", "--", "package.json", ".shipwright/config")
    refused = sync_tools([{"status": "content_floor", "violations": {EVIDENCE: "under 50%"}}])

    def tools(key, argv, cwd, **opts):
        if key == "evidence":
            write(Path(cwd), "package.json", "somebody's edit\n")
        return refused(key, argv, cwd, **opts)

    code, out = release_sync.sync(Recorder(tools, work), PLUGIN, version=VERSION)
    assert code == 1 and out["manifests"]["restored"] is False and out["manifests"]["edited_meanwhile"] == ["package.json"]
    assert (work / "package.json").read_text(encoding="utf-8") == "somebody's edit\n"


@pytest.mark.covers("FR-01.09/AC17")
def test_a_take_over_keeps_the_event_file_of_the_refused_sync():
    new: dict = {}
    release_concurrent.carry({"version": VERSION, "events_pathspec": [GRADE]}, new, version=VERSION, tag_exists=False, released=False)
    assert new["events_pathspec"] == [GRADE]


@pytest.mark.covers("FR-01.09/AC17")
def test_the_command_line_hands_each_named_document_to_sync(monkeypatch, tmp_path):
    seen: dict = {}
    monkeypatch.setattr(release_sync, "sync", lambda rec, plugin_root, **kw: (seen.update(kw), (0, {"status": "ok"}))[1])
    release.main(["sync", "--project-root", str(tmp_path), "--version", VERSION, "--allow-shrink", "a.md", "--allow-shrink", "b.md"])
    assert seen["allow_shrink"] == ("a.md", "b.md")
