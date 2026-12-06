"""The release audit before the release commit (agent-docs A1b): scope, dirty-tree rule, record, its read-back and the comparison.

Real git for the tree rule and the record's parent proof; the audit subprocess, the producer and the delivery are fakes, so each
negative case asserts the intended reason (a test whose fixture lost its negative case is worse than none).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _scripts_namespace_guard import restore_scripts_namespace  # noqa: E402,F401  (autouse: a hook leaks `scripts`)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
from lib import candidate_scope as scope  # noqa: E402
from lib import release_audit_record as rec  # noqa: E402
from lib import release_audit_summary as summary_lib  # noqa: E402
from lib import release_precommit_record as precommit  # noqa: E402
from lib.compliance_lifecycle import coverage_for, may_mirror  # noqa: E402
from tools import release_audit_candidate as cand  # noqa: E402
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


# --- scope ---------------------------------------------------------------------------------------------------------

def test_candidate_runs_every_group_and_can_never_mirror_or_dismiss():
    class Report:
        groups_run = tuple("ABCDEFGHI")
        import_gate_error = None

    cov = coverage_for(Report(), "candidate")
    assert cov.complete and cov.expected == frozenset("ABCDEFGHI") and not cov.not_applicable   # E is judged here, against the index
    assert may_mirror(cov) is False   # complete coverage, and still no backlog authority: only the post-commit release scope has it


def test_the_dirty_tree_rule_names_each_reason(tmp_path):
    root = _repo(tmp_path)
    assert "needs the release pathspec" in scope.refusal(root, [])
    assert scope.refusal(root, ["CHANGELOG.md"]) is None
    (root / "CHANGELOG.md").write_text("x\n", encoding="utf-8")
    assert scope.refusal(root, ["CHANGELOG.md"]) is None   # the release's own change
    (root / "notes.txt").write_text("wip\n", encoding="utf-8")
    why = scope.refusal(root, ["CHANGELOG.md"])
    assert why and "notes.txt" in why and "CHANGELOG.md" not in why   # an untracked file outside the pathspec
    (root / "a.txt").write_text("changed\n", encoding="utf-8")
    assert "a.txt" in scope.refusal(root, ["CHANGELOG.md"])   # and a tracked one


def test_the_tree_rule_agrees_with_the_release_commit_rule():
    """The changelog plugin cannot be imported here, so this reads its function and runs both on the same porcelain."""
    source = (ROOT / "plugins/shipwright-changelog/scripts/lib/release_commit.py").read_text(encoding="utf-8")
    namespace: dict = {}
    for name in ("_covers", "_status_paths", "unrelated_changes"):
        namespace[name] = _function(source, name, namespace)
    porcelain = "A  .shipwright/compliance/dashboard.md\0 M CHANGELOG.md\0?? stray.txt\0R  new.md\0old.md\0?? sub/x.py\0"
    specs = [".shipwright/compliance/", "CHANGELOG.md", "new.md", "old.md"]
    for prefix in ("", "sub/"):
        assert scope.outside(porcelain, specs, prefix) == namespace["unrelated_changes"](porcelain, specs, prefix)


def _function(source: str, name: str, namespace: dict):
    match = re.search(rf"^def {name}\(.*?(?=^def |\Z)", source, re.S | re.M)
    exec("from typing import *\n" + match.group(0), namespace)  # noqa: S102 - a function of this repo's own source, in a test
    return namespace[name]


def test_sync_passes_the_flag_the_tool_declares():
    """Writer (the changelog plugin's sync) and reader (the refresh tool) live in two places: the flag name is the contract."""
    sync = (ROOT / "plugins/shipwright-changelog/scripts/lib/release_sync.py").read_text(encoding="utf-8")
    tool = (ROOT / "shared/scripts/tools/refresh_compliance_docs.py").read_text(encoding="utf-8")
    lifecycle = (ROOT / "shared/scripts/tools/audit_compliance_lifecycle.py").read_text(encoding="utf-8")
    assert '"--release-path"' in sync and 'add_argument("--release-path"' in tool
    assert 'add_argument("--release-path"' in lifecycle and '"--release-path"' in (ROOT / "shared/scripts/tools/release_audit_candidate.py").read_text(encoding="utf-8")


# --- record --------------------------------------------------------------------------------------------------------

def _record(**over) -> dict:
    record, _ = rec.build(release="v1.4.0", base_commit="a" * 40, ran=True, summary=summary_lib.summarize(_result(["A1"])),
                          expected_ids=None, ran_at=NOW)
    return {**record, **over}


def test_the_banner_names_an_unverified_previous_release_and_old_records_still_read():
    line = rec.line(rec.parse(_record(previous_unverified="v1.3.0")))
    assert line.endswith("1 open finding; previous release audit (v1.3.0) unverified")
    assert "previous" not in rec.line(rec.parse(_record()))   # an old record without the key renders as before
    assert "previous_unverified" not in rec.parse(_record(previous_unverified="not a release!"))   # damaged: dropped, never trusted
    assert rec.line(rec.parse(_record(previous_unverified="v1.3.0"))) == rec.line(rec.parse(_record(previous_unverified="v1.3.0")))   # a pure function of the record


# --- the record the release commit carries --------------------------------------------------------------------------

def _commit_record(root: Path, record: dict) -> tuple[str, str]:
    """``(base, audited)``: a commit on top of ``base`` that carries ``record`` in the committed slot."""
    base = _git(root, "rev-parse", "HEAD").strip()
    rec.write(root, {**record, "base_commit": base})
    _git(root, "add", "-f", rec.REL)
    _git(root, "commit", "-q", "-m", "chore(release): v1.4.0")
    return base, _git(root, "rev-parse", "HEAD").strip()


def test_the_record_counts_only_for_its_release_and_its_parent_commit(tmp_path):
    root = _repo(tmp_path)
    base, audited = _commit_record(root, _record(open_ids=["B2", "A1", "A1"]))
    got, proved = precommit.read(root, "v1.4.0", audited)
    assert got["open_ids"] == ["A1", "B2"] and proved is True
    assert precommit.read(root, "v1.5.0", audited) == (None, False)   # another release
    assert precommit.read(root, "v1.4.0", base) == (None, False)   # the base commit carries no record
    _git(root, "commit", "-q", "--allow-empty", "-m", "later")
    later = _git(root, "rev-parse", "HEAD").strip()
    rebuilt, proved = precommit.read(root, "v1.4.0", later)   # the record names the parent of ANOTHER commit
    assert rebuilt is not None and proved is False   # the commit carries the record, but not as its own parent's audit: not proved


def test_a_damaged_or_foreign_slot_in_the_commit_is_no_record(tmp_path):
    root = _repo(tmp_path)
    (root / rec.REL).parent.mkdir(parents=True, exist_ok=True)
    (root / rec.REL).write_text("{torn", encoding="utf-8")
    _git(root, "add", "-f", rec.REL)
    _git(root, "commit", "-q", "-m", "x")
    assert precommit.read(root, "v1.4.0", _git(root, "rev-parse", "HEAD").strip()) == (None, False)


def test_an_audit_that_did_not_complete_leaves_no_ids_to_compare(tmp_path):
    root = _repo(tmp_path)
    record, _ = rec.build(release="v1.4.0", base_commit="a" * 40, ran=False, summary=None, expected_ids=None, ran_at=NOW)
    _, audited = _commit_record(root, record)
    got, _ = precommit.read(root, "v1.4.0", audited)
    assert got["verified"] is False and "open_ids" not in got   # nothing to compare is not "expected none"


# --- the step ------------------------------------------------------------------------------------------------------

class _Fakes:
    """The audit subprocess, the producer and the delivery of ``release_audit_candidate.run``."""

    def __init__(self, monkeypatch, root: Path, *, result: dict | None, ran: bool = True, status: str = "ok"):
        self.calls: list[str] = []
        self.argv: list[str] = []
        self.root, self.result, self.ran = root, result, ran

        def spawn(argv, **_):
            self.calls.append("audit")
            self.argv = argv
            if self.result is not None:
                summary_lib.write(argv[argv.index("--summary-out") + 1], self.result)
            return {"ran": self.ran, "detail": "boom"}

        def produce(root_, run_id, base, release, allow_shrink=False):
            self.calls.append("render")   # the second pass, after the record is written
            self.slot_when_rendered = rec.load(root_)
            return {"status": status, "run_id": run_id}, {}

        self.spawn = spawn
        monkeypatch.setattr(cand, "produce", produce)
        monkeypatch.setattr(flow, "stage_record", lambda root_, result_: self.calls.append("stage"))

    def run(self, **over):
        kw = {"release": "v1.4.0", "run_id": "r", "base_sha": "a" * 40, "paths": ["CHANGELOG.md"], "allow_shrink": False,
              "deliver": lambda *a: {"status": "ok"}, "lifecycle": Path("lifecycle.py"), "spawn": self.spawn}
        return cand.run(self.root, {"status": "ok", "first": True}, **{**kw, **over})


def test_the_audit_runs_first_the_record_is_written_and_the_documents_are_rendered_from_it(tmp_path, monkeypatch):
    fakes = _Fakes(monkeypatch, tmp_path, result=_result(["A1"]))
    out = fakes.run()
    assert fakes.calls == ["audit", "render", "stage"]   # the order is the unit
    status, record = fakes.slot_when_rendered
    assert status == rec.VALID and record["release"] == "v1.4.0" and record["open_findings"] == 1 and record["verified"] is True
    assert record["base_commit"] == "a" * 40
    assert out["release_audit_candidate"]["outcome"] == "verified" and "first" not in out
    assert "--scope" in fakes.argv and fakes.argv[fakes.argv.index("--scope") + 1] == "candidate"
    assert "CHANGELOG.md" in [fakes.argv[i + 1] for i, a in enumerate(fakes.argv) if a == "--release-path"]
    assert record["open_ids"] == ["A1"]   # the ids travel inside the record the commit will carry


@pytest.mark.parametrize(("result", "ran", "outcome"), [(None, False, "audit_failed"), (_result([], complete=False), False, "incomplete"),
                                                         (_result([], complete=False), True, "incomplete")])
def test_a_failed_or_incomplete_audit_goes_ahead_and_is_recorded_unverified(tmp_path, monkeypatch, result, ran, outcome):
    fakes = _Fakes(monkeypatch, tmp_path, result=result, ran=ran)
    out = fakes.run()
    status, record = rec.load(tmp_path)
    assert fakes.calls[-2:] == ["render", "stage"] and out["status"] == "ok"   # the release is not stopped
    assert status == rec.VALID and record["verified"] is False and record["verdict"] == "incomplete"
    assert out["release_audit_candidate"]["outcome"] == outcome
    assert "open_ids" not in record   # nothing for the post-commit audit to compare
    assert not (tmp_path / ".shipwright/triage.jsonl").exists()   # no card here: a tracked log would dirty the tree the commit is checked against


def test_the_previous_unverified_release_is_carried_and_survives_a_re_run(tmp_path, monkeypatch):
    rec.write(tmp_path, _record(release="v1.3.0", verified=False))   # what the next producer promoted from the local record
    fakes = _Fakes(monkeypatch, tmp_path, result=_result([]))
    fakes.run()
    assert rec.load(tmp_path)[1]["previous_unverified"] == "v1.3.0"
    _Fakes(monkeypatch, tmp_path, result=_result([])).run()   # sync run twice: the slot now holds this release's own record
    assert rec.load(tmp_path)[1]["previous_unverified"] == "v1.3.0"
    rec.write(tmp_path, _record(release="v1.3.0", verified=True))
    _Fakes(monkeypatch, tmp_path, result=_result([])).run()
    assert "previous_unverified" not in rec.load(tmp_path)[1]   # a verified previous release leaves nothing to say


def test_a_refused_second_render_is_handed_back_so_the_caller_can_restore(tmp_path, monkeypatch):
    out = _Fakes(monkeypatch, tmp_path, result=_result([]), status="content_floor").run()
    assert out["status"] == "content_floor"   # the caller's refusal branch (unstage, put the slot back) acts on it


def test_a_record_that_cannot_be_written_leaves_the_first_delivery_standing(tmp_path, monkeypatch):
    fakes = _Fakes(monkeypatch, tmp_path, result=_result([]))
    monkeypatch.setattr(rec, "write", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    out = fakes.run()
    assert out == {"status": "ok", "first": True} and "render" not in fakes.calls


def test_a_caller_without_a_pathspec_gets_the_scope_refusal_not_the_built_in_paths(tmp_path):
    seen: list[list[str]] = []
    cand._audit(tmp_path, Path("l.py"), lambda argv, **_: seen.append(argv) or {"ran": False, "detail": ""}, [])
    assert "--release-path" not in seen[0]
