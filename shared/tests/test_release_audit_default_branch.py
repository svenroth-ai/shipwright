"""A release counts only once its tag's commit is on the default branch; the push-tag message contract (agent-docs A1a).

The local tag of a release whose PR is still open, or was closed unmerged, must never put "Audit for release vX" on main.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))

from _compliance_refresh_fixtures import git, seed_repo  # noqa: E402
from lib import release_audit_record as rec  # noqa: E402
from tools import refresh_compliance_docs as docs  # noqa: E402
from tools import release_audit_flow as flow  # noqa: E402

TAG = "v1.2.3"
PUBLISH = Path(__file__).resolve().parents[2] / "plugins" / "shipwright-changelog" / "scripts" / "lib" / "release_publish.py"


def _release(tmp_path: Path, *, merged: bool, via: str | None = None) -> tuple[Path, str]:
    """A repository whose release commit R is audited and tagged; ``merged`` lets origin/main (as seen here) hold R."""
    repo = seed_repo(tmp_path / "repo")
    git(repo, "commit", "-q", "--allow-empty", "-m", "chore(release): v1.2.3")
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    record, _ = rec.build(release=TAG, base_commit=base, ran=False, summary=None, expected_ids=None, ran_at="2026-12-05T10:00:00+00:00")
    rec.write(repo, record, rec.RUNTIME_REL)
    if via is None:
        git(repo, "tag", TAG, base)
        tip = base
    else:   # push-tag moved the tag onto the merge commit S
        git(repo, "commit", "-q", "--allow-empty", "-m", "squash merge of the release PR")
        tip = git(repo, "rev-parse", "HEAD").stdout.strip()
        git(repo, "tag", "-f", "-a", TAG, "-m", f"Release {TAG} ({via} merge of the release commit {base})", tip)
    if merged:
        git(repo, "update-ref", "refs/remotes/origin/main", tip)
    return repo, tip


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("via", [None, "squash"])
def test_a_tag_on_an_unmerged_release_is_not_carried(tmp_path, capsys, via):
    repo, _ = _release(tmp_path, merged=False, via=via)
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD~2" if via else "HEAD~1")   # origin/main exists but lacks the release
    assert flow.promote(repo)[0] is False and not (repo / rec.REL).exists()
    assert "not carried" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10/AC07")
def test_a_missing_origin_ref_skips_the_record_without_raising(tmp_path, capsys):
    repo, _ = _release(tmp_path, merged=False)
    assert flow.promote(repo)[0] is False and "git fetch origin" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10/AC07")
def test_the_refresh_pr_from_main_does_not_carry_the_audit_of_an_unmerged_release(tmp_path, monkeypatch, capsys):
    repo, _ = _release(tmp_path, merged=False)
    seen: dict[str, bool] = {}

    def produce(*a, **k):
        seen["slot"] = (repo / rec.REL).is_file()
        return {"status": "refused", "detail": "x"}, {}

    monkeypatch.setattr(docs, "preflight_pr", lambda root, result: None)
    monkeypatch.setattr(docs, "produce", produce)
    assert docs.main(["--project-root", str(repo), "--pr"]) == 1
    capsys.readouterr()
    assert seen == {"slot": False} and not (repo / rec.REL).exists()


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("via", [None, "merge", "squash", "rebase"])
def test_the_three_proofs_still_carry_once_the_tip_is_on_the_default_branch(tmp_path, via):
    repo, _ = _release(tmp_path, merged=True, via=via)
    assert flow.promote(repo)[0] is True and rec.load(repo)[1]["release"] == TAG


@pytest.mark.covers("FR-01.10/AC07")
def test_the_writers_tag_message_still_matches_what_the_proof_parses():
    """Contract: release_publish writes the message the proof reads; reworded there, the proof would die silently."""
    found = re.search(r'"-m", f"(Release \{tag\} \(\{via\} merge of the release commit \{release\}\))"', PUBLISH.read_text(encoding="utf-8"))
    assert found, "release_publish no longer writes the push-tag message in the shape the audit-record proof parses"
    for via in ("merge", "squash", "rebase"):
        message = found.group(1).replace("{tag}", TAG).replace("{via}", via).replace("{release}", "a" * 40)
        assert message == f"Release {TAG} ({via} merge of the release commit {'a' * 40})"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_record_swapped_after_the_check_is_never_the_one_copied(tmp_path, monkeypatch):
    """Another worktree's audit may replace the local record between the proof and the copy: the proved record is copied."""
    repo, _ = _release(tmp_path, merged=True)
    real, calls = rec.load, {"n": 0}

    def swapping(root, relpath=rec.REL):
        calls["n"] += 1
        found = real(root, relpath)
        if calls["n"] == 1 and relpath == rec.RUNTIME_REL:   # the first read is the proved one; a second read would see the swap
            swapped, _ = rec.build(release="v9.9.9", base_commit="b" * 40, ran=False, summary=None, expected_ids=None,
                                   ran_at="2026-12-06T10:00:00+00:00")
            rec.write(root, swapped, rec.RUNTIME_REL)
        return found

    monkeypatch.setattr(rec, "load", swapping)
    assert flow.promote(repo)[0] is True
    monkeypatch.setattr(rec, "load", real)
    assert rec.load(repo)[1]["release"] == TAG

