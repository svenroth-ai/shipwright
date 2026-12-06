"""The release audit reports what it found without blocking the release (operator decision 2026-12-03).

STOP3 report observation: the release audit exits 0 while its findings say ``any_fail``. It must not start to
block; it must say how many failures it found, where they went, and that the release was not blocked.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))
from _scripts_namespace_guard import restore_scripts_namespace  # noqa: E402,F401  (autouse: a hook leaks `scripts`)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
from lib import release_audit_summary as summary_lib  # noqa: E402
from tools import refresh_compliance_docs as docs  # noqa: E402

_spec = importlib.util.spec_from_file_location("lifecycle_visibility_tool",
                                               ROOT / "shared" / "scripts" / "tools" / "audit_compliance_lifecycle.py")
lifecycle = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(lifecycle)

SHA = "a" * 40


def _result(failing: int, appended: int = 0) -> dict:
    findings = [{"status": "fail"}] * failing + [{"status": "pass"}, {"status": "warn"}]
    return {"coverage": {"complete": True}, "findings": {"any_fail": failing > 0, "findings": findings},
            "mirror": {"appended": appended, "dismissed": 0}}


@pytest.mark.covers("FR-01.10")
def test_the_summary_counts_failing_findings_and_new_triage_items():
    got = summary_lib.summarize(_result(3, appended=2))
    assert {k: got[k] for k in ("failing", "mirrored", "triage")} == {"failing": 3, "mirrored": 2, "triage": ".shipwright/triage.jsonl"}
    assert got["complete"] is True and got["checks"] == {"total": 5, "pass": 1, "fail": 3, "skip": 0}
    assert summary_lib.summarize(_result(0))["failing"] == 0
    assert summary_lib.summarize({})["failing"] == 0   # no findings block at all


@pytest.mark.covers("FR-01.10")
def test_the_summary_line_says_the_release_is_not_blocked_and_where_to_look():
    text = summary_lib.line({"failing": 2, "mirrored": 1, "triage": ".shipwright/triage.jsonl"})
    assert "2 failing" in text and ".shipwright/triage.jsonl" in text and "NOT blocked" in text
    assert "no failing" in summary_lib.line({"failing": 0, "mirrored": 0, "triage": "x"})
    assert "unavailable" in summary_lib.line(None)


@pytest.mark.covers("FR-01.10")
def test_a_missing_or_malformed_summary_reads_as_none(tmp_path):
    assert summary_lib.read(tmp_path / "absent.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert summary_lib.read(bad) is None
    bad.write_text(json.dumps({"failing": True}), encoding="utf-8")   # a bool is not a count
    assert summary_lib.read(bad) is None
    written = summary_lib.write(tmp_path / "no" / "such" / "dir.json", _result(1))   # best effort, no raise
    assert written is False


@pytest.mark.covers("FR-01.10")
def test_the_lifecycle_tool_writes_the_summary_and_keeps_its_exit_code(tmp_path, monkeypatch, capsys):
    out = tmp_path / "summary.json"
    monkeypatch.setattr(lifecycle, "_head", lambda root: SHA)
    monkeypatch.setattr(lifecycle, "_release_commit_verified", lambda root, sha: True)
    monkeypatch.setattr(lifecycle, "_git", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": ""})())
    monkeypatch.setattr(lifecycle, "run", lambda *a, **k: _result(2, appended=2))
    code = lifecycle.main(["--scope", "release", "--project-root", str(tmp_path), "--commit", SHA,
                           "--summary-out", str(out)])
    assert code == 0                                  # the exit code is unchanged: failures do not block
    assert json.loads(out.read_text(encoding="utf-8"))["failing"] == 2
    capsys.readouterr()


@pytest.mark.covers("FR-01.10")
@pytest.mark.parametrize("failing", [0, 3])
def test_refresh_shows_the_audit_findings_and_still_exits_zero(tmp_path, monkeypatch, capsys, failing):
    monkeypatch.setattr(docs, "evidence_refusal", lambda root, name: None)
    monkeypatch.setattr(docs, "verify_commit", lambda root, sha: {"status": "verified"})

    def fake_spawn(argv, **kw):
        out = Path(argv[argv.index("--summary-out") + 1])
        written = summary_lib.write(out, _result(failing, appended=failing))
        assert written
        return {"ran": True, "detail": "x"}

    monkeypatch.setattr(docs, "spawn_compliance_audit", fake_spawn)
    code = docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"])
    captured = capsys.readouterr()
    report = json.loads(captured.out)
    assert code == 0
    assert report["release_compliance_audit"]["findings_summary"]["failing"] == failing
    assert ("NOT blocked" in captured.err) == (failing > 0)
    assert "[compliance] release audit" in captured.err


@pytest.mark.covers("FR-01.10")
def test_refresh_says_so_when_the_audit_left_no_summary(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(docs, "evidence_refusal", lambda root, name: None)
    monkeypatch.setattr(docs, "verify_commit", lambda root, sha: {"status": "verified"})
    monkeypatch.setattr(docs, "spawn_compliance_audit", lambda argv, **kw: {"ran": True, "detail": "old tool"})
    code = docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"])
    assert code == 0
    assert "summary is unavailable" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10")
def test_a_result_of_an_unexpected_shape_never_raises_out_of_write(tmp_path):
    written = summary_lib.write(tmp_path / "s.json", {"findings": "not a dict", "mirror": []})
    assert written is False


@pytest.mark.covers("FR-01.10")
def test_an_audit_that_did_not_complete_gets_no_all_clear(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(docs, "evidence_refusal", lambda root, name: None)
    monkeypatch.setattr(docs, "verify_commit", lambda root, sha: {"status": "verified"})

    def spawn(argv, **kw):
        summary_lib.write(Path(argv[argv.index("--summary-out") + 1]), _result(0))   # looks clean, but the run failed
        return {"ran": False, "detail": "coverage incomplete"}

    monkeypatch.setattr(docs, "spawn_compliance_audit", spawn)
    code = docs.main(["--project-root", str(tmp_path), "--verify-commit", SHA, "--release-audit"])
    captured = capsys.readouterr()
    assert code == 0   # an incomplete audit never stops the tag (operator decision 2, agent-docs A1a)
    assert json.loads(captured.out)["status"] == "verified_release_audit_incomplete"
    assert "findings_summary" not in json.loads(captured.out)["release_compliance_audit"]
    assert "no failing findings" not in captured.err and "NOT blocked" not in captured.err


@pytest.mark.covers("FR-01.10")
def test_a_boolean_is_not_a_triage_count(tmp_path):
    assert summary_lib.summarize({"mirror": {"appended": True}})["mirrored"] == 0
    f = tmp_path / "s.json"
    f.write_text(json.dumps({"failing": 1, "mirrored": True}), encoding="utf-8")
    assert summary_lib.read(f)["mirrored"] == 0


@pytest.mark.covers("FR-01.10")
def test_an_amended_rolling_bundle_counts_as_written():
    r = _result(5)
    r["mirror"] = {"appended": 0, "amended": 1, "dismissed": 0}
    assert summary_lib.summarize(r)["mirrored"] == 1   # "0 new" would read as "nothing was triaged"
