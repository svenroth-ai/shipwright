"""The documents-only ``--pr`` refresh carries the release audit record too (agent-docs A1a, brief lines 65-66).

The next producer that commits compliance evidence copies the post-commit result into the committed record; a fresh
clone of that commit then shows the unverified state. The release producer is covered in ``test_release_audit_record.py``.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

from _compliance_refresh_fixtures import DASHBOARD, git, head_sha, seed_repo  # noqa: E402
from lib import release_audit_record as rec  # noqa: E402
from lib.compliance_refresh import branch_name  # noqa: E402
from tools import compliance_delivery as delivery  # noqa: E402
from tools import compliance_refresh_produce as produce_mod  # noqa: E402
from tools import release_audit_flow as flow  # noqa: E402


@pytest.fixture
def cloned(tmp_path: Path) -> Path:
    repo = seed_repo(tmp_path / "repo")
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(origin)], check=True, capture_output=True)
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "push", "-u", "origin", "main")
    git(repo, "remote", "set-head", "origin", "main")
    return repo


@pytest.mark.covers("FR-01.10/AC07")
def test_a_fresh_clone_after_a_refresh_pr_commit_shows_the_unverified_state(cloned, tmp_path, monkeypatch):
    record, _ = rec.build(release="v1.2.3", base_commit="a" * 40, ran=False, summary=None, expected_ids=None,
                          ran_at="2026-12-05T10:00:00+00:00")
    rec.write(cloned, record, rec.RUNTIME_REL)            # the post-commit result, gitignored runtime file
    base = head_sha(cloned)
    flow.promote(cloned)
    payload = dict(produce_mod.capture(cloned))
    payload[DASHBOARD] = b"# dashboard\n\n" + b"row\n" * 60
    monkeypatch.setattr(delivery, "_gh_pr_create", lambda *a, **k: (0, "https://example.invalid/pr/1"))
    result = delivery.deliver_pr(cloned, {"status": "ok", "base": base, "default_branch": "main", "ci_security": {"note": "fresh"}},
                                 payload, flow.record_bytes(cloned))
    assert result["status"] == "pr_opened" and rec.REL in result["staged"]
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--branch", branch_name(base), str(tmp_path / "origin.git"), str(clone)],
                   check=True, capture_output=True)
    status, carried = rec.load(clone)
    assert status == rec.VALID and carried["verified"] is False and carried["release"] == "v1.2.3"
    assert git(cloned, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() == "main"


@pytest.mark.covers("FR-01.10/AC07")
def test_without_a_record_the_refresh_pr_carries_nothing_extra(cloned, monkeypatch):
    base = head_sha(cloned)
    assert flow.record_bytes(cloned) == {}
    payload = dict(produce_mod.capture(cloned))
    payload[DASHBOARD] = b"# dashboard\n\n" + b"row\n" * 60
    monkeypatch.setattr(delivery, "_gh_pr_create", lambda *a, **k: (0, "https://example.invalid/pr/1"))
    result = delivery.deliver_pr(cloned, {"status": "ok", "base": base, "default_branch": "main", "ci_security": {"note": "fresh"}},
                                 payload, flow.record_bytes(cloned))
    assert result["staged"] == [DASHBOARD]



def _setup_pr(cloned, monkeypatch):
    record, _ = rec.build(release="v1.2.3", base_commit="a" * 40, ran=False, summary=None, expected_ids=None,
                          ran_at="2026-12-05T10:00:00+00:00")
    rec.write(cloned, record, rec.RUNTIME_REL)
    flow.promote(cloned)
    payload = dict(produce_mod.capture(cloned))
    payload[DASHBOARD] = b"# dashboard\n\n" + b"row\n" * 60
    meta = {"status": "ok", "base": head_sha(cloned), "default_branch": "main", "ci_security": {"note": "fresh"}}
    monkeypatch.setattr(delivery, "_gh_pr_create", lambda *a, **k: (0, "https://example.invalid/pr/1"))
    return meta, payload


def _failing(monkeypatch, match) -> None:
    real = delivery.git

    def fake(root, *args, **kw):
        if match(args):
            return subprocess.CompletedProcess(args, 1, "", "forced")
        return real(root, *args, **kw)
    monkeypatch.setattr(delivery, "git", fake)


@pytest.mark.covers("FR-01.10/AC07")
def test_a_failed_commit_leaves_nothing_staged_on_the_operators_branch(cloned, monkeypatch):
    meta, payload = _setup_pr(cloned, monkeypatch)
    _failing(monkeypatch, lambda a: a[0] == "commit")
    result = delivery.deliver_pr(cloned, meta, payload, flow.record_bytes(cloned))
    assert result["status"] == "commit_failed"
    assert git(cloned, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() == "main"
    assert git(cloned, "diff", "--cached", "--name-only").stdout.strip() == ""


@pytest.mark.covers("FR-01.10/AC07")
def test_an_unanswered_staging_question_is_a_stage_failure_never_a_noop(cloned, monkeypatch):
    meta, payload = _setup_pr(cloned, monkeypatch)
    _failing(monkeypatch, lambda a: a[0] == "diff" and a[-1] == rec.REL)
    result = delivery.deliver_pr(cloned, meta, payload, flow.record_bytes(cloned))
    assert result["status"] == "stage_failed"
    assert git(cloned, "diff", "--cached", "--name-only").stdout.strip() == ""


@pytest.mark.covers("FR-01.10/AC07")
def test_the_extra_pathspec_is_closed_to_the_release_audit_record(cloned, monkeypatch):
    meta, payload = _setup_pr(cloned, monkeypatch)
    with pytest.raises(ValueError):
        delivery.deliver_pr(cloned, meta, payload, {"stray.txt": b"x"})
    assert git(cloned, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip() == "main"
