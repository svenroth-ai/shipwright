"""Promote, slot and staging behaviour of the release audit record (agent-docs A1a), split from ``test_release_audit_record.py``.

Real git throughout: the committed slot, a fresh clone, a linked worktree and a consumer ``.gitignore``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _scripts_namespace_guard import restore_scripts_namespace  # noqa: E402,F401  (autouse: a hook leaks `scripts`)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
from lib import release_audit_record as rec  # noqa: E402
from lib import release_audit_summary as summary_lib  # noqa: E402
from tools import release_audit_flow as flow  # noqa: E402

SHA = "a" * 40
NOW = "2026-12-05T10:00:00+00:00"


def _result(ids: list[str]) -> dict:
    findings = [{"status": "fail", "check_id": i} for i in ids] + [{"status": "pass", "check_id": "Z9"}]
    return {"coverage": {"complete": True}, "findings": {"findings": findings}, "mirror": {"appended": 0}}


def _local(tmp_path, *, tag: bool = True, **over) -> dict:
    """The local record of an audited release; by default the release commit exists and carries the release's tag."""
    if not (tmp_path / ".git").exists():
        _repo(tmp_path)
    if subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=tmp_path, capture_output=True).returncode != 0:
        _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "init")
    head = _git(tmp_path, "rev-parse", "HEAD").strip()
    record, _ = rec.build(release="v1.2.3", base_commit=head, ran=True, summary=summary_lib.summarize(_result(["A1"])),
                          expected_ids=["Q7"], ran_at=NOW)
    record.update(over)
    if tag:
        _git(tmp_path, "tag", "-f", record["release"], head)
    rec.write(tmp_path, record, rec.RUNTIME_REL)
    return record


def _repo(path: Path) -> Path:
    """A git repository with an identity, one commit and the given directory as its working tree."""
    path.mkdir(parents=True, exist_ok=True)
    for cmd in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        _git(path, *cmd)
    return path


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout


@pytest.mark.covers("FR-01.10/AC07")
def test_the_next_release_producer_carries_the_local_record_into_the_committed_slot(tmp_path):
    _local(tmp_path)
    assert not (tmp_path / rec.REL).exists()
    assert flow.promote(tmp_path)[0] is True
    status, committed = rec.load(tmp_path)
    assert status == rec.VALID and committed["verified"] is False   # another clone reads this file, not the gitignored one
    assert rec.line(committed).endswith(", unverified")
    assert flow.promote(tmp_path)[0] is False                          # idempotent: the same record is not carried twice


@pytest.mark.covers("FR-01.10/AC07")
def test_an_older_local_record_never_replaces_a_newer_committed_one(tmp_path):
    _local(tmp_path, ran_at="2026-12-06T10:00:00+00:00", release="v1.2.4")
    flow.promote(tmp_path)
    _local(tmp_path, ran_at="2026-12-05T10:00:00+00:00", release="v1.2.3")
    assert flow.promote(tmp_path)[0] is False and rec.load(tmp_path)[1]["release"] == "v1.2.4"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_fresh_clone_after_the_next_producer_commit_shows_the_unverified_state(tmp_path):
    origin, clone = tmp_path / "origin", tmp_path / "clone"
    origin.mkdir()
    _repo(origin)
    (origin / "README.md").write_text("x\n", encoding="utf-8")
    _git(origin, "add", "README.md")
    _git(origin, "commit", "-qm", "init")
    _local(origin)
    result = {"status": "ok", "evidence_pathspec": []}
    flow.promote(origin)
    flow.stage_record(origin, result)
    assert result["evidence_pathspec"] == [rec.REL]
    _git(origin, "commit", "-qm", "chore(release): v1.2.3", "--", *result["evidence_pathspec"])
    _git(tmp_path, "clone", "-q", str(origin), str(clone))
    status, record = rec.load(clone)
    assert status == rec.VALID and record["verified"] is False and record["release"] == "v1.2.3"


@pytest.mark.covers("FR-01.10/AC07")
def test_promote_replaces_a_damaged_committed_slot_and_never_promotes_a_damaged_local_record(tmp_path):
    (tmp_path / rec.REL).parent.mkdir(parents=True)
    (tmp_path / rec.REL).write_text("{broken", encoding="utf-8")
    _local(tmp_path)
    assert flow.promote(tmp_path)[0] is True and rec.load(tmp_path)[0] == rec.VALID
    (tmp_path / rec.RUNTIME_REL).write_text("{broken", encoding="utf-8")
    assert flow.promote(tmp_path)[0] is False


@pytest.mark.covers("FR-01.10/AC07")
def test_a_slot_that_cannot_be_staged_fails_the_stage_instead_of_naming_it(tmp_path, monkeypatch):
    (tmp_path / rec.REL).parent.mkdir(parents=True)
    (tmp_path / rec.REL).write_text("{}", encoding="utf-8")

    class Failed:
        returncode = 1
    monkeypatch.setattr(flow, "git", lambda *a, **k: Failed())
    result = {"status": "ok", "evidence_pathspec": []}
    flow.stage_record(tmp_path, result)
    assert result["status"] == "stage_failed" and result["evidence_pathspec"] == []


@pytest.mark.covers("FR-01.10/AC07")
def test_a_release_cut_in_another_worktree_still_finds_the_local_record(tmp_path):
    main, wt = tmp_path / "main", tmp_path / "wt"
    main.mkdir()
    _repo(main)
    (main / "f").write_text("x", encoding="utf-8")
    _git(main, "add", "f")
    _git(main, "commit", "-qm", "init")
    _git(main, "worktree", "add", "-q", str(wt), "-b", "rel")
    _local(main)                                     # the audit of the last release ran in the main checkout
    changed, _ = flow.promote(wt)
    assert changed and rec.load(wt)[0] == rec.VALID  # the next release, cut in a worktree, carries it


@pytest.mark.covers("FR-01.10/AC07")
def test_a_future_stamped_committed_slot_never_freezes_the_record(tmp_path):
    _local(tmp_path, ran_at="2026-12-05T10:00:00+00:00", release="v1.2.4")
    rec.write(tmp_path, {**rec.parse({"release": "v9.9.9", "ran_at": "2099-01-01T00:00:00+00:00"})})
    assert flow.promote(tmp_path)[0] is True and rec.load(tmp_path)[1]["release"] == "v1.2.4"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_slot_a_consumer_gitignore_hides_is_still_staged(tmp_path):
    _repo(tmp_path)
    (tmp_path / ".gitignore").write_text("*.json\n", encoding="utf-8")
    _local(tmp_path)
    flow.promote(tmp_path)
    result = {"status": "ok", "evidence_pathspec": []}
    flow.stage_record(tmp_path, result)
    assert result["status"] == "ok" and result["evidence_pathspec"] == [rec.REL]
    assert rec.REL in _git(tmp_path, "diff", "--cached", "--name-only")


@pytest.mark.covers("FR-01.10/AC07")
def test_a_project_in_a_subfolder_keeps_its_local_record_inside_the_project(tmp_path):
    _repo(tmp_path / "repo")
    project = tmp_path / "repo" / "apps" / "web"
    project.mkdir(parents=True)
    assert flow._local_root(project).samefile(project)
    assert flow._local_root(tmp_path / "repo").samefile(tmp_path / "repo")


@pytest.mark.covers("FR-01.10/AC07")
def test_a_record_of_an_untagged_or_retagged_release_is_not_carried(tmp_path, capsys):
    _local(tmp_path, tag=False)                              # the release aborted before its tag was made
    assert flow.promote(tmp_path)[0] is False and not (tmp_path / rec.REL).exists()
    assert "not carried" in capsys.readouterr().err
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "the re-cut release commit")
    _git(tmp_path, "tag", "v1.2.3")                          # the tag now marks another commit than the record's base
    assert flow.promote(tmp_path)[0] is False and not (tmp_path / rec.REL).exists()
    _local(tmp_path)                                         # an audit of the re-cut commit, tagged: carried
    assert flow.promote(tmp_path)[0] is True and rec.load(tmp_path)[1]["release"] == "v1.2.3"


@pytest.mark.covers("FR-01.10/AC07")
def test_an_annotated_release_tag_marks_the_record_just_like_a_lightweight_one(tmp_path):
    _local(tmp_path, tag=False)
    _git(tmp_path, "-c", "user.email=t@example.org", "-c", "user.name=t", "tag", "-a", "v1.2.3", "-m", "Release v1.2.3")
    assert flow.promote(tmp_path)[0] is True


def _published(tmp_path, *, state_commit: str | None = None, published: str | None = None) -> str:
    """The release was merged by squash: the tag moved onto the merge commit S, and release_state.json names R and S."""
    rec_commit = _git(tmp_path, "rev-parse", "HEAD").strip()
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "squash merge of the release PR")
    merge = _git(tmp_path, "rev-parse", "HEAD").strip()
    _git(tmp_path, "tag", "-f", "-a", "v1.2.3", "-m", "Release v1.2.3 (squash merge of the release commit)", merge)
    state = tmp_path / ".shipwright" / "runtime" / "release_state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"tag": "v1.2.3", "commit": state_commit or rec_commit, "published_commit": published or merge}),
                     encoding="utf-8")
    return merge


@pytest.mark.covers("FR-01.10/AC07")
def test_a_tag_moved_onto_the_squash_merge_commit_still_marks_the_record(tmp_path):
    _local(tmp_path)                                          # the record names the release commit R
    _published(tmp_path)                                      # push-tag then moved the tag onto the merge commit S
    assert flow.promote(tmp_path)[0] is True and rec.load(tmp_path)[1]["release"] == "v1.2.3"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_moved_tag_is_not_accepted_when_the_release_record_names_another_commit(tmp_path, capsys):
    _local(tmp_path)
    _published(tmp_path, state_commit="b" * 40)               # another release commit: not this record's release
    assert flow.promote(tmp_path)[0] is False and "not carried" in capsys.readouterr().err
    _local(tmp_path, tag=False)
    _published(tmp_path, published="c" * 40)                  # the proved merge commit is not where the tag sits
    assert flow.promote(tmp_path)[0] is False


@pytest.mark.covers("FR-01.10/AC07")
def test_a_record_without_a_base_commit_is_never_carried(tmp_path, capsys):
    _local(tmp_path)
    rec.write(tmp_path, {"release": "v1.2.3", "ran_at": NOW}, rec.RUNTIME_REL)   # an older record: valid, but no base to prove
    assert rec.load(tmp_path, rec.RUNTIME_REL)[0] == rec.VALID
    assert flow.promote(tmp_path)[0] is False and "not carried" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10/AC07")
def test_a_torn_release_state_in_the_producers_checkout_does_not_hide_the_main_checkouts(tmp_path):
    main, wt = tmp_path / "main", tmp_path / "wt"
    _repo(main)
    _local(main)
    _git(main, "worktree", "add", "-q", str(wt), "-b", "rel")
    _published(main)                                           # the correct state lives in the main checkout
    torn = wt / ".shipwright" / "runtime" / "release_state.json"
    torn.parent.mkdir(parents=True, exist_ok=True)
    torn.write_text('{"tag": "v1.2.3", "commit": "zzz", "published_commit": "x"', encoding="utf-8")
    assert flow.promote(wt)[0] is True


@pytest.mark.covers("FR-01.10/AC07")
def test_a_slot_that_cannot_be_read_is_never_deleted_by_the_restore(tmp_path, monkeypatch):
    slot = tmp_path / rec.REL
    slot.parent.mkdir(parents=True)
    slot.write_text("{}", encoding="utf-8")
    real = Path.read_bytes

    def broken(self):
        if self.name == slot.name:
            raise OSError("unreadable")
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", broken)
    changed, before = flow.promote(tmp_path)
    flow.unpromote(tmp_path, before)
    assert changed is False and slot.is_file()


def _squash(tmp_path, tag_message: str | None, tag: str = "v1.2.3") -> str:
    """The release commit R is audited; the PR is squash merged into S and the tag moved there. No release_state.json."""
    _git(tmp_path, "commit", "-q", "--allow-empty", "-m", "squash merge of the release PR")
    merge = _git(tmp_path, "rev-parse", "HEAD").strip()
    if tag_message is None:
        _git(tmp_path, "tag", "-f", tag, merge)
    else:
        _git(tmp_path, "-c", "user.email=t@example.org", "-c", "user.name=t", "tag", "-f", "-a", tag, "-m", tag_message, merge)
    return merge


def _push_tag_message(base: str, tag: str = "v1.2.3", via: str = "squash") -> str:
    return f"Release {tag} ({via} merge of the release commit {base})"


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("via", ["merge", "squash", "rebase"])
def test_a_deleted_worktrees_release_is_proved_by_the_annotated_tags_own_message(tmp_path, via):
    record = _local(tmp_path)
    _squash(tmp_path, _push_tag_message(record["base_commit"], via=via))
    assert not (tmp_path / ".shipwright" / "runtime" / "release_state.json").exists()
    assert flow.promote(tmp_path)[0] is True and rec.load(tmp_path)[1]["release"] == "v1.2.3"


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("what", ["other_commit", "lightweight", "other_tag", "other_wording", "unknown_via"])
def test_a_tag_message_that_does_not_prove_this_release_carries_nothing(tmp_path, capsys, what):
    record = _local(tmp_path)
    base = record["base_commit"]
    message = {"other_commit": _push_tag_message("d" * 40), "lightweight": None, "other_tag": _push_tag_message(base, tag="v9.9.9"),
               "other_wording": f"Release v1.2.3, merged from {base}", "unknown_via": _push_tag_message(base, via="fast-forward")}[what]
    _squash(tmp_path, message)
    assert flow.promote(tmp_path)[0] is False and not (tmp_path / rec.REL).exists()
    assert "not carried" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10/AC07")
def test_the_writers_tag_message_still_matches_what_the_proof_parses(tmp_path):
    import re  # contract: release_publish writes the message the proof reads; reworded there, the proof would die silently
    path = Path(__file__).resolve().parents[2] / "plugins" / "shipwright-changelog" / "scripts" / "lib" / "release_publish.py"
    found = re.search(r'"-m", f"(Release \{tag\} \(\{via\} merge of the release commit \{release\}\))"', path.read_text(encoding="utf-8"))
    assert found, "release_publish no longer writes the push-tag message in the shape the audit-record proof parses"
    record = _local(tmp_path)
    for via in ("merge", "squash", "rebase"):
        rendered = found.group(1).replace("{tag}", "v1.2.3").replace("{via}", via).replace("{release}", record["base_commit"])
        assert rendered == _push_tag_message(record["base_commit"], via=via)
        _squash(tmp_path, rendered)
        assert flow._tag_names_commit(tmp_path, "v1.2.3", record["base_commit"]) is True

