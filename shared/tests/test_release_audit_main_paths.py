"""``refresh_compliance_docs.main`` carries the release audit record on its producer paths (agent-docs A1a)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))

from _compliance_refresh_fixtures import git, seed_repo  # noqa: E402
from lib import release_audit_record as rec  # noqa: E402
from tools import refresh_compliance_docs as docs  # noqa: E402
from tools import release_audit_flow as flow  # noqa: E402


def _local(root: Path) -> None:
    head = git(root, "rev-parse", "HEAD").stdout.strip()
    git(root, "tag", "v1.2.3", head)   # the release was tagged: its local record may be carried
    git(root, "update-ref", "refs/remotes/origin/main", head)   # and its PR is merged: origin/main holds the tagged commit
    record, _ = rec.build(release="v1.2.3", base_commit=head, ran=False, summary=None, expected_ids=None,
                          ran_at="2026-12-05T10:00:00+00:00")
    rec.write(root, record, rec.RUNTIME_REL)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return seed_repo(tmp_path / "repo")


@pytest.mark.covers("FR-01.10/AC07")
def test_stage_names_the_slot_in_the_release_pathspec_and_renders_from_it(repo, capsys):
    _local(repo)
    assert docs.main(["--project-root", str(repo), "--stage", "--release", "v1.2.4"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert rec.REL in result["evidence_pathspec"]
    assert rec.REL in git(repo, "diff", "--cached", "--name-only").stdout
    dashboard = git(repo, "show", ":.shipwright/compliance/dashboard.md").stdout
    # A1b: the release names its OWN audit (no --release-path was given, so the audit before the commit refused: unverified),
    # and the carried record of the release before it is named as unverified too.
    assert "Audit for release v1.2.4" in dashboard and "previous release audit (v1.2.3) unverified" in dashboard
    status, carried = rec.load(repo)
    assert status == rec.VALID and carried["release"] == "v1.2.4" and carried["verified"] is False
    assert carried["previous_unverified"] == "v1.2.3"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_refused_stage_restores_the_slot_and_the_index(repo, monkeypatch, capsys):
    _local(repo)
    monkeypatch.setattr(docs, "produce", lambda *a, **k: ({"status": "refused", "detail": "x"}, {}))
    assert docs.main(["--project-root", str(repo), "--stage"]) == 1
    capsys.readouterr()
    assert not (repo / rec.REL).exists() and git(repo, "diff", "--cached", "--name-only").stdout.strip() == ""


@pytest.mark.covers("FR-01.10/AC07")
def test_the_pr_path_promotes_before_it_renders(repo, monkeypatch, capsys):
    _local(repo)
    seen: dict[str, bool] = {}

    def produce(*a, **k):
        seen["slot"] = (repo / rec.REL).is_file()
        return {"status": "refused", "detail": "x"}, {}

    monkeypatch.setattr(docs, "preflight_pr", lambda root, result: None)
    monkeypatch.setattr(docs, "produce", produce)
    assert docs.main(["--project-root", str(repo), "--pr"]) == 1
    capsys.readouterr()
    assert seen == {"slot": True} and not (repo / rec.REL).exists()


@pytest.mark.covers("FR-01.10/AC07")
def test_a_failed_slot_stage_unstages_the_seven_documents_too(repo, monkeypatch, capsys):
    _local(repo)
    real = flow.git

    def fake(root, *args, **kw):
        if args[:2] == ("add", "-f"):
            return subprocess.CompletedProcess(args, 1, "", "forced")
        return real(root, *args, **kw)
    monkeypatch.setattr(flow, "git", fake)
    assert docs.main(["--project-root", str(repo), "--stage", "--release", "v1.2.4"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "stage_failed" and out["unstage_failed"] == [] and out["unstaged"]
    assert "working tree still holds" in out["detail"]
    assert git(repo, "diff", "--cached", "--name-only").stdout.strip() == "" and not (repo / rec.REL).exists()


@pytest.mark.covers("FR-01.10/AC07")
def test_a_release_whose_audit_before_the_commit_failed_is_named_unverified_by_the_next_release(repo, monkeypatch, capsys):
    from lib import release_audit_summary as summary_lib
    base = git(repo, "rev-parse", "HEAD").stdout.strip()
    record, _ = rec.build(release="v1.2.3", base_commit=base, ran=False, summary=None, expected_ids=None, ran_at="2026-12-05T10:00:00+00:00")
    rec.write(repo, record)   # the audit before the commit did not complete: unverified, no open_ids
    git(repo, "add", "-f", rec.REL)
    git(repo, "commit", "-q", "-m", "chore(release): v1.2.3")
    sha = git(repo, "rev-parse", "HEAD").stdout.strip()
    monkeypatch.setattr(flow, "_card", lambda *a, **k: None)

    def spawn(argv, **_):   # the audit after the commit runs and completes
        summary_lib.write(argv[argv.index("--summary-out") + 1], {"coverage": {"complete": True}, "findings": {"findings": [{"status": "pass", "check_id": "Z9"}]}, "mirror": {"appended": 0}})
        return {"ran": True, "detail": ""}

    report: dict = {}
    flow.run(repo, sha, report, lifecycle=Path("l.py"), spawn=spawn)
    assert report["release_audit"]["verified"] is False   # nothing was compared with the audit before the commit
    git(repo, "tag", "v1.2.3", sha)
    git(repo, "update-ref", "refs/remotes/origin/main", sha)
    assert docs.main(["--project-root", str(repo), "--stage", "--release", "v1.2.4"]) == 0
    capsys.readouterr()
    assert "previous release audit (v1.2.3) unverified" in git(repo, "show", ":.shipwright/compliance/dashboard.md").stdout
