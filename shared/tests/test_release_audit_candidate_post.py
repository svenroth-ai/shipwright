"""The comparison after the commit and the lifecycle tool's candidate scope (agent-docs A1b), split from ``test_release_audit_candidate.py``."""

from __future__ import annotations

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

pytestmark = pytest.mark.covers("FR-01.10")
NOW = "2026-12-06T10:00:00+00:00"


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=True).stdout


def _repo(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    for cmd in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        _git(path, *cmd)
    (path / "a.txt").write_text("a\n", encoding="utf-8")
    _git(path, "add", "a.txt")
    _git(path, "commit", "-q", "-m", "init")
    return path


def _result(ids: list[str], complete: bool = True) -> dict:
    findings = [{"status": "fail", "check_id": i} for i in ids] + [{"status": "pass", "check_id": "Z9"}]
    return {"coverage": {"complete": complete}, "findings": {"findings": findings}, "mirror": {"appended": 0}}


# --- the comparison after the commit ---------------------------------------------------------------------------------

def _post(tmp_path, monkeypatch, found: list[str], ids: list[str] | None, outcome: str = "verified"):
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD").strip()
    summary = summary_lib.summarize(_result(ids or []))
    record, _ = rec.build(release="v1.4.0", base_commit=base, ran=ids is not None, summary=summary if ids is not None else None,
                          expected_ids=None, ran_at=NOW)
    rec.write(root, record)
    _git(root, "add", "-f", rec.REL)
    _git(root, "commit", "-q", "-m", "chore(release): v1.4.0")
    sha = _git(root, "rev-parse", "HEAD").strip()
    cards: list[tuple] = []
    monkeypatch.setattr(flow, "_card", lambda root_, record, outcome_, sha_: cards.append((record["release"], outcome_)))

    def spawn(argv, **_):
        summary_lib.write(argv[argv.index("--summary-out") + 1], _result(found))
        return {"ran": True, "detail": ""}

    report: dict = {}
    flow.run(root, sha, report, lifecycle=Path("l.py"), spawn=spawn, clock=lambda: __import__("datetime").datetime(2026, 12, 6, tzinfo=__import__("datetime").timezone.utc))
    return report["release_audit"], cards


def test_the_post_commit_audit_compares_with_the_record_the_commit_carries_and_agrees_on_a_clean_tree(tmp_path, monkeypatch):
    got, cards = _post(tmp_path, monkeypatch, ["A1"], ["A1"])
    assert got["outcome"] == "verified" and got["verified"] is True and cards == []


def test_a_different_set_tags_unverified_with_a_card(tmp_path, monkeypatch):
    got, cards = _post(tmp_path, monkeypatch, ["A1", "B2"], ["A1"])
    assert got["outcome"] == "mismatch" and got["verified"] is False and ("v1.4.0", "mismatch") in cards


def test_an_audit_before_the_commit_that_did_not_run_leaves_its_own_card_after_it(tmp_path, monkeypatch):
    got, cards = _post(tmp_path, monkeypatch, ["A1"], None)
    assert got["outcome"] == "verified"   # no ids to compare: the post-commit audit stands on its own
    assert cards == [("v1.4.0", "incomplete")]   # and the failure before the commit is not forgotten


# --- the lifecycle tool ----------------------------------------------------------------------------------------------

def _lifecycle():
    import importlib.util
    spec = importlib.util.spec_from_file_location("lifecycle_candidate_tool", ROOT / "shared/scripts/tools/audit_compliance_lifecycle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _Report:
    groups_run = tuple("ABCDEFGHI")
    import_gate_error = None

    def to_dict(self):
        return {"findings": [{"status": "fail", "check_id": "A1"}]}


def test_the_candidate_scope_changes_no_triage_item_and_asks_for_no_commit(tmp_path, monkeypatch):
    tool = _lifecycle()
    mirrored: list = []
    seen: dict = {}

    def run_all(root, config=None, only=None, run_gate=True):
        seen.update(config=config, only=only)
        return _Report()

    monkeypatch.setattr(tool, "_audit_api", lambda: (lambda: None, run_all, lambda *a, **k: mirrored.append(a)))
    monkeypatch.setitem(sys.modules, "scripts.audit.audit_detector", type("M", (), {"load_audit_config": staticmethod(lambda root: {"x": 1})}))
    out = tool.run("candidate", tmp_path, tmp_path, commit="")   # no commit, no verified evidence: nothing to prove yet
    assert mirrored == [] and out["mirror"]["reason"] == "local_or_incomplete" and out["mirror"]["appended"] == 0
    assert seen["config"] == {"x": 1, "candidate": True} and seen["only"] == sorted("ABCDEFGHI")   # A-I, Group E in candidate mode


def test_the_candidate_scope_refuses_a_dirty_unrelated_file_and_a_missing_pathspec(tmp_path, monkeypatch, capsys):
    tool = _lifecycle()
    monkeypatch.setattr(tool, "run", lambda *a, **k: pytest.fail("the audit must not run on a tree it refused"))
    root = _repo(tmp_path)
    (root / "notes.txt").write_text("wip\n", encoding="utf-8")
    assert tool.main(["--scope", "candidate", "--project-root", str(root), "--release-path", "CHANGELOG.md"]) == 1
    assert "notes.txt" in capsys.readouterr().err
    assert tool.main(["--scope", "candidate", "--project-root", str(root)]) == 1
    assert "needs the release pathspec" in capsys.readouterr().err


def test_a_record_whose_origin_cannot_be_proven_is_never_verified_and_still_gets_its_card(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    record, _ = rec.build(release="v1.4.0", base_commit="c" * 40, ran=False, summary=None, expected_ids=None, ran_at=NOW)   # base is not the parent
    rec.write(root, record)
    _git(root, "add", "-f", rec.REL)
    _git(root, "commit", "-q", "-m", "chore(release): v1.4.0")
    sha = _git(root, "rev-parse", "HEAD").strip()
    cards: list[tuple] = []
    monkeypatch.setattr(flow, "_card", lambda root_, rec_, outcome_, sha_: cards.append((rec_["release"], outcome_)))

    def spawn(argv, **_):
        summary_lib.write(argv[argv.index("--summary-out") + 1], _result([]))
        return {"ran": True, "detail": ""}

    report: dict = {}
    flow.run(root, sha, report, lifecycle=Path("l.py"), spawn=spawn)
    assert report["release_audit"]["outcome"] == "mismatch" and report["release_audit"]["verified"] is False
    assert ("v1.4.0", "incomplete") in cards   # the unverified record in the commit is not left without its card


# --- findings of the external review of A1b ----------------------------------------------------------------------------

def _committed(root: Path, record: dict, project: Path) -> str:
    rec.write(project, record)
    _git(root, "add", "-f", str((project / rec.REL).relative_to(root)))
    _git(root, "commit", "-q", "-m", "chore(release): v1.4.0")
    return _git(root, "rev-parse", "HEAD").strip()


def _run(project: Path, sha: str, monkeypatch, found: list[str] | None):
    cards: list[tuple] = []
    monkeypatch.setattr(flow, "_card", lambda root_, record, outcome_, sha_: cards.append((record["release"], outcome_)))

    def spawn(argv, **_):
        if found is None:
            return {"ran": False, "detail": "no start"}
        summary_lib.write(argv[argv.index("--summary-out") + 1], _result(found))
        return {"ran": True, "detail": ""}

    report: dict = {}
    flow.run(project, sha, report, lifecycle=Path("l.py"), spawn=spawn, clock=lambda: __import__("datetime").datetime(2026, 12, 6, tzinfo=__import__("datetime").timezone.utc))
    return report["release_audit"], cards


def test_a_project_below_the_repository_root_reads_its_own_record_and_still_compares(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    project = root / "proj"
    project.mkdir()
    base = _git(root, "rev-parse", "HEAD").strip()
    record, _ = rec.build(release="v1.4.0", base_commit=base, ran=True, summary=summary_lib.summarize(_result(["E1"])), expected_ids=None, ran_at=NOW)
    sha = _committed(root, record, project)
    outcome, _cards = _run(project, sha, monkeypatch, ["E2"])
    assert outcome["outcome"] == "mismatch" and outcome["verified"] is False   # not "verified" for want of a record to compare


def test_a_failure_before_and_after_the_commit_leaves_one_card(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD").strip()
    record, _ = rec.build(release="v1.4.0", base_commit=base, ran=False, summary=None, expected_ids=None, ran_at=NOW)
    sha = _committed(root, record, root)
    outcome, cards = _run(root, sha, monkeypatch, None)
    assert outcome["outcome"] == "audit_failed" and cards == [("v1.4.0", "audit_failed")]


def test_the_previous_release_warning_survives_into_the_record_after_the_commit(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    base = _git(root, "rev-parse", "HEAD").strip()
    record, _ = rec.build(release="v1.4.0", base_commit=base, ran=True, summary=summary_lib.summarize(_result(["E1"])), expected_ids=None, ran_at=NOW)
    record["previous_unverified"] = "v1.3.0"
    sha = _committed(root, record, root)
    outcome, _cards = _run(root, sha, monkeypatch, ["E1"])
    assert outcome["verified"] is True and outcome["record"]["previous_unverified"] == "v1.3.0"
