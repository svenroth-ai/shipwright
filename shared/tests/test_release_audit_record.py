"""The release audit's own record (agent-docs A1a): never blocks, always says what it was, carried by the next producer.

Operator decisions 2 and 6c-1: a failed, incomplete or mismatching release audit tags anyway, leaves a triage card and
``verified: false`` locally; the committed slot is a file of its own that only the release writes.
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
from tools import refresh_compliance_docs as docs  # noqa: E402
from tools import release_audit_flow as flow  # noqa: E402

SHA = "a" * 40
NOW = "2026-12-05T10:00:00+00:00"


def _result(ids: list[str], complete: bool = True) -> dict:
    findings = [{"status": "fail", "check_id": i} for i in ids] + [{"status": "pass", "check_id": "Z9"}]
    return {"coverage": {"complete": complete}, "findings": {"findings": findings}, "mirror": {"appended": 0}}


def _stamp_ok(monkeypatch) -> None:
    """The stamp check passes and nothing refuses the project: only the audit step is under test."""
    monkeypatch.setattr(docs, "evidence_refusal", lambda root, name: None)
    monkeypatch.setattr(docs, "verify_commit", lambda root, sha: {"status": "verified", "commit": sha, "unstamped": []})


def _run(tmp_path, monkeypatch, capsys, *, ran: bool, result: dict | None, expect: str | None = None) -> tuple[int, dict]:
    _stamp_ok(monkeypatch)

    def spawn(argv, **kw):
        if result is not None:
            summary_lib.write(Path(argv[argv.index("--summary-out") + 1]), result)
        return {"ran": ran, "detail": "stub"}

    monkeypatch.setattr(docs, "spawn_compliance_audit", spawn)
    argv = ["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit", "--release", "v1.2.3"]
    code = docs.main(argv + (["--expect-open-ids", expect] if expect is not None else []))
    return code, json.loads(capsys.readouterr().out)


def _cards(tmp_path) -> list[dict]:
    found = []
    for name in ("triage.jsonl", "triage.outbox.jsonl"):
        path = tmp_path / ".shipwright" / name
        if path.is_file():
            found += [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip().startswith("{")]
    return [c for c in found if c.get("source") == "release-audit"]


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("name,ran,result,expect,outcome", [
    ("fail", False, None, None, "audit_failed"),                       # the audit did not run at all
    ("incomplete", False, _result([], complete=False), None, "incomplete"),
    ("mismatch", True, _result(["A1"]), "B2", "mismatch"),             # ran, but not the findings the caller expected
])
def test_a_failed_incomplete_or_mismatching_audit_tags_leaves_a_card_and_an_unverified_record(
        tmp_path, monkeypatch, capsys, name, ran, result, expect, outcome):
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=ran, result=result, expect=expect)
    assert code == 0, name   # exit 0 = the release goes on to the tag
    assert payload["release_audit"]["outcome"] == outcome and payload["release_audit"]["verified"] is False
    status, local = rec.load(tmp_path, rec.RUNTIME_REL)
    assert status == rec.VALID and local["verified"] is False and local["release"] == "v1.2.3" and local["base_commit"] == SHA
    assert len(_cards(tmp_path)) == 1 and outcome in _cards(tmp_path)[0]["dedupKey"]


@pytest.mark.covers("FR-01.10/AC07")
def test_a_clean_audit_records_verified_with_its_open_findings_and_leaves_no_card(tmp_path, monkeypatch, capsys):
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=True, result=_result(["A1", "C3"]), expect="C3,A1")
    assert code == 0 and payload["release_audit"]["card"] is None and _cards(tmp_path) == []
    _, local = rec.load(tmp_path, rec.RUNTIME_REL)
    assert local["verified"] is True and local["open_findings"] == 2 and local["verdict"] == "fail"
    assert rec.line(local) == f"Audit for release v1.2.3 (base {SHA[:7]}), ran {local['ran_at'][:10]}: 2 open findings"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_bad_stamp_still_stops_the_release(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(docs, "evidence_refusal", lambda root, name: None)
    monkeypatch.setattr(docs, "verify_commit", lambda root, sha: {"status": "unstamped_in_commit", "commit": sha, "unstamped": ["x.md"]})
    assert docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"]) == 1


def _local(tmp_path, **over) -> dict:
    record, _ = rec.build(release="v1.2.3", base_commit=SHA, ran=True, summary=summary_lib.summarize(_result(["A1"])),
                          expected_ids=["Q7"], ran_at=NOW)
    record.update(over)
    rec.write(tmp_path, record, rec.RUNTIME_REL)
    return record


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=True)
    return done.stdout


@pytest.mark.covers("FR-01.10/AC07")
def test_the_release_name_is_the_audited_commits_own_subject_before_the_callers_hint(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "f").write_text("x", encoding="utf-8")
    _git(tmp_path, "add", "f")
    _git(tmp_path, "-c", "user.email=t@example.org", "-c", "user.name=t", "commit", "-qm", "chore(release): v9.9.9")
    sha = _git(tmp_path, "rev-parse", "HEAD").strip()
    assert flow.release_of(tmp_path, sha, "v1.0.0") == "v9.9.9"
    assert flow.release_of(tmp_path, SHA, "v1.0.0") == "v1.0.0" and flow.release_of(tmp_path, SHA, "not a release") == ""


@pytest.mark.covers("FR-01.10/AC07")
def test_a_damaged_or_hostile_record_is_invalid_never_rendered_as_text(tmp_path):
    path = tmp_path / rec.REL
    path.parent.mkdir(parents=True)
    path.write_text("{broken", encoding="utf-8")
    assert rec.load(tmp_path)[0] == rec.INVALID
    path.write_text(json.dumps({rec.SLOT: {"release": "v1\n# injected", "ran_at": NOW}}), encoding="utf-8")
    assert rec.load(tmp_path)[0] == rec.INVALID
    path.write_text(json.dumps({rec.SLOT: {"release": "v1.0.0", "ran_at": NOW, "open_findings": "3", "checks": {"pass": "x"}}}), encoding="utf-8")
    status, record = rec.load(tmp_path)   # only the two required keys: an older record still renders
    assert status == rec.VALID and record["open_findings"] is None and record["verified"] is True
    assert rec.line(record) == "Audit for release v1.0.0, ran 2026-12-05: open findings not reported"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_failing_record_write_still_lets_the_release_go_on_and_still_files_the_card(tmp_path, monkeypatch, capsys):
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(rec, "write", boom)
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=False, result=None)
    assert code == 0 and len(_cards(tmp_path)) == 1


@pytest.mark.covers("FR-01.10/AC07")
def test_without_expected_ids_no_comparison_is_made(tmp_path, monkeypatch, capsys):
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=True, result=_result(["A1"]))
    assert code == 0 and payload["release_audit"]["outcome"] == "verified"


@pytest.mark.covers("FR-01.10/AC07")
@pytest.mark.parametrize("ran,summary,expected,outcome", [
    (True, None, None, "incomplete"),                                                  # ran, summary unreadable
    (True, {"failing": 0, "checks": {}, "ids": [], "complete": False}, None, "incomplete"),
    (True, {"failing": 0, "checks": {}, "ids": None, "complete": True}, ["A1"], "mismatch"),   # nothing to compare against
    (True, {"failing": 0, "checks": {}, "ids": [], "complete": True}, None, "verified"),
])
def test_an_audit_is_verified_only_on_a_complete_readable_summary(ran, summary, expected, outcome):
    record, got = rec.build(release="v1.0.0", base_commit=SHA, ran=ran, summary=summary, expected_ids=expected, ran_at=NOW)
    assert got == outcome and record["verified"] is (outcome == "verified")


@pytest.mark.covers("FR-01.10/AC07")
def test_a_refused_stage_puts_the_committed_slot_back(tmp_path):
    _local(tmp_path)
    changed, before = flow.promote(tmp_path)
    assert changed and (tmp_path / rec.REL).is_file()
    flow.unpromote(tmp_path, before)
    assert not (tmp_path / rec.REL).exists()


@pytest.mark.covers("FR-01.10/AC07")
def test_an_audit_of_an_unnamed_release_still_leaves_a_card(tmp_path, monkeypatch, capsys):
    _stamp_ok(monkeypatch)
    monkeypatch.setattr(docs, "spawn_compliance_audit", lambda argv, **kw: {"ran": False, "detail": "stub"})
    assert docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"]) == 0
    capsys.readouterr()
    assert len(_cards(tmp_path)) == 1 and not (tmp_path / rec.RUNTIME_REL).exists()


@pytest.mark.covers("FR-01.10/AC07")
def test_a_spawn_that_raises_after_a_verified_stamp_never_stops_the_release(tmp_path, monkeypatch, capsys):
    _stamp_ok(monkeypatch)

    def boom(argv, **kw):
        raise RuntimeError("spawn")
    monkeypatch.setattr(docs, "spawn_compliance_audit", boom)
    assert docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "verified_release_audit_incomplete"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_bom_or_crlf_hand_edit_is_read_a_non_ascii_release_is_not(tmp_path):
    path = tmp_path / rec.REL
    path.parent.mkdir(parents=True)
    body = {rec.SLOT: {"release": "v1.0.0", "ran_at": NOW, "base_commit": SHA, "open_findings": 2, "verified": False}}
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(body, indent=2).replace("\n", "\r\n").encode())
    assert rec.load(tmp_path)[0] == rec.VALID
    body[rec.SLOT]["release"] = "v1.0.0\u00e9"
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    assert rec.load(tmp_path)[0] == rec.INVALID


@pytest.mark.covers("FR-01.10/AC07")
def test_a_raise_inside_the_audit_step_after_the_spawn_still_leaves_a_record_and_a_card(tmp_path, monkeypatch, capsys):
    _stamp_ok(monkeypatch)
    monkeypatch.setattr(docs, "spawn_compliance_audit", lambda argv, **kw: {"ran": True, "detail": "stub"})

    def boom(path):
        raise RuntimeError("summary")
    monkeypatch.setattr(flow, "read_summary", boom)   # _run raises after the audit ran, before it can record
    assert docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit", "--release", "v1.2.3"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "verified_release_audit_incomplete" and len(_cards(tmp_path)) == 1
    assert rec.load(tmp_path, rec.RUNTIME_REL)[1]["verified"] is False


@pytest.mark.covers("FR-01.10/AC07")
def test_a_non_boolean_verified_is_not_verified_and_expected_ids_are_trimmed(tmp_path, monkeypatch, capsys):
    block = {"release": "v1.0.0", "ran_at": NOW, "verified": "false"}
    assert rec.parse(block)["verified"] is False and rec.parse({k: v for k, v in block.items() if k != "verified"})["verified"] is True
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=True, result=_result(["A1", "B2"]), expect="A1, B2")
    assert payload["release_audit"]["outcome"] == "verified"


@pytest.mark.covers("FR-01.10/AC07")
def test_a_complete_audit_without_a_readable_summary_is_not_reported_as_plain_verified(tmp_path, monkeypatch, capsys):
    code, payload = _run(tmp_path, monkeypatch, capsys, ran=True, result=None)
    assert code == 0 and payload["status"] == "verified_release_audit_incomplete" and payload["release_audit"]["outcome"] == "incomplete"


@pytest.mark.covers("FR-01.10/AC07")
def test_the_banner_sentence_carries_the_date_the_audit_ran_after_the_release_name(tmp_path):
    record, _ = rec.build(release="v2.0.0", base_commit=SHA, ran=True, summary=summary_lib.summarize(_result([])), expected_ids=None,
                          ran_at="2026-12-04T23:30:00+00:00")
    assert rec.line(record) == f"Audit for release v2.0.0 (base {SHA[:7]}), ran 2026-12-04: 0 open findings"
    assert rec.line({**record, "ran_at": "garbage"}).startswith(f"Audit for release v2.0.0 (base {SHA[:7]}): ")
