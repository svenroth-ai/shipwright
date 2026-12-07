"""Retention stubs of this repository's decision log (agent-docs A4).

A record of finished work, or an entry the log already marks superseded, is cut
to its heading and the fields its readers use. Covers FR-01.11/AC115 (the index
lists only decisions in force).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from lib.adr_entries import parse_entries
from lib.decision_log_index import render_decision_log_index, render_superseded_index
from lib.plan_gate_extras import decisions_recorded
from lib.rewritability_links import _RUN_ID_BULLET_RE
from tools.verifiers.common import check_adr_status_valid, check_adr_supersession_exists

pytestmark = pytest.mark.covers("FR-01.11/AC115")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "repair_decision_log_retention", _REPO_ROOT / "scripts" / "repair_decision_log.py")
repair = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = repair
_spec.loader.exec_module(repair)

_DETAILS = "- **Details:** [x.md](../planning/adr/x.md)"
_LOG = "\n".join([
    "# Decision Log", "",
    "### ADR-001: Old way", "- **Status:** superseded", "- **Superseded-by:** ADR-002",
    "- **Date:** 2026-06-01", "- **Section:** Plan Interview — 01-app", "- **Commit:** 1a2b3c4d", "- **Context:** a", "",
    "---", "",
    "### ADR-002: New way", "- **Date:** 2026-06-02", "- **Supersedes:** ADR-001", "- **Context:** b", "",
    "---", "",
    "### ADR-003: Split a file", "- **Date:** 2026-06-03", "- **Section:** Iterate — split",
    "- **Run-ID:** iterate-2026-06-03-split", "- **Context:** c", "wrapped line of the context",
    "- **Decision:** d", "- **Commit:** (assigned post-merge)", _DETAILS, "",
    "---", "",
    "### ADR-004: Holds a block", "- **Date:** 2026-06-04", "```", "x", "```", "",
])
_STUBS = [{"entry": "ADR-001", "class": "superseded", "evidence": "002 replaces it"},
          {"entry": "ADR-003", "class": "split", "evidence": "moved code only"}]


def _project(tmp_path: Path, stubs: list, eol: str = "\r\n") -> tuple[Path, list[str]]:
    log_path = tmp_path / ".shipwright" / "agent_docs" / "decision_log.md"
    log_path.parent.mkdir(parents=True)
    log_path.write_bytes(_LOG.replace("\n", eol).encode("utf-8"))
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps({"stubs": stubs}), encoding="utf-8")
    return log_path, ["--project-root", str(tmp_path), "--plan", str(plan_path), "--apply"]


def _lines(text: str, ref: str) -> list[str]:
    entry = next(e for e in parse_entries(text) if e.ref == ref)
    return [t for _, t in entry.body if t.strip() not in ("", "---")]


@pytest.mark.parametrize("eol", ["\n", "\r\n"])
def test_a_stub_keeps_the_fields_its_readers_use(tmp_path, capsys, eol):
    log_path, argv = _project(tmp_path, _STUBS, eol)
    assert repair.main(argv) == 0
    raw = log_path.read_bytes()
    assert raw.count(b"\r\n") == (raw.count(b"\n") if eol == "\r\n" else 0)
    text = raw.decode("utf-8").replace("\r\n", "\n")

    assert [e.title for e in parse_entries(text)] == ["Old way", "New way", "Split a file", "Holds a block"]
    assert _lines(text, "ADR-001") == [
        "- **Status:** superseded", "- **Superseded-by:** ADR-002", "- **Date:** 2026-06-01",
        "- **Section:** Plan Interview — 01-app", "- **Commit:** 1a2b3c4d"]
    assert _lines(text, "ADR-003") == [
        "- **Status:** deprecated", "- **Date:** 2026-06-03", "- **Section:** Iterate — split",
        "- **Run-ID:** iterate-2026-06-03-split", _DETAILS]
    assert "wrapped line" not in text
    assert _RUN_ID_BULLET_RE.findall(text) == ["iterate-2026-06-03-split"]
    assert decisions_recorded(text, "01-app").ok
    assert check_adr_status_valid(tmp_path).ok and check_adr_supersession_exists(tmp_path).ok
    index = render_decision_log_index(text)
    assert "- ADR-002 " in index and "- ADR-001 " not in index and "- ADR-003 " not in index
    assert "ADR-003 2026-06-03 Split a file (deprecated)" in render_superseded_index(text)
    assert [repair.is_stub(e) for e in parse_entries(text)] == [True, False, True, False]

    capsys.readouterr()
    assert repair.main([*argv, "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {"applied": False, "changes": []}
    assert log_path.read_bytes() == raw


@pytest.mark.parametrize("entry, klass, reason", [
    ("ADR-002", "superseded", "does not mark"),
    ("ADR-001", "upkeep", "not in force"),
    ("ADR-002", "clarify", "replaces an earlier decision"),
    ("ADR-004", "split", "code block"),
    ("ADR-003", "finished", "unknown class"),
    ("ADR-099", "split", "ADR-099"),
])
def test_a_refused_stub_changes_nothing(tmp_path, capsys, entry, klass, reason):
    log_path, argv = _project(tmp_path, [{"entry": entry, "class": klass, "evidence": "x"}])
    before = log_path.read_bytes()
    assert repair.main(argv) == 1
    assert log_path.read_bytes() == before
    assert reason in capsys.readouterr().err


def test_a_plan_design_decision_keeps_its_text():
    log = "### ADR-001: Choice\n- **Section:** Plan Design Decision — app/01\n- **Decision:** d\n"
    with pytest.raises(repair.PlanError, match="plan design decision"):
        repair.stub_entry(log, "ADR-001", "upkeep")


def test_a_bare_last_heading_and_a_placeholder_commit():
    log = "# Log\r\n\r\n### ADR-001: Split a file"
    once = repair.stub_entry(log, "ADR-001", "split")
    assert once == "# Log\r\n\r\n### ADR-001: Split a file\r\n- **Status:** deprecated\r\n"
    assert repair.stub_entry(once, "ADR-001", "split") == once
    pending = "### ADR-001: x\n- **Commit:** (pending, not deadbeef1)\n"
    assert "Commit" not in repair.stub_entry(pending, "ADR-001", "split")
    assert "Commit" in repair.stub_entry("### ADR-001: x\n- **Commit:** `1a2b3c4`\n", "ADR-001", "split")


@pytest.mark.parametrize("line", [
    "- **Superseded by:** ADR-2", "* **Superseded-by**: ADR-2", "Superseded by: ADR-2",
])
def test_every_spelling_the_parser_reads_survives_the_stub(line):
    log = f"### ADR-001: Old\n- **Status:** superseded\n{line}\n- **Context:** a\n\n### ADR-002: New\n"
    out = repair.stub_entry(log, "ADR-001", "superseded")
    assert line in out and "Context" not in out
    assert parse_entries(out)[0].superseded_by == ("ADR-2",)
    assert repair.is_stub(parse_entries(out)[0])


def test_a_kept_field_that_wraps_is_refused():
    log = "### ADR-001: x\n- **Section:** a long section\n  that goes on\n- **Context:** a\n"
    with pytest.raises(repair.PlanError, match="wraps"):
        repair.stub_entry(log, "ADR-001", "split")


def test_an_entry_another_one_names_as_successor_is_a_decision():
    log = ("### ADR-002: New\n- **Context:** b\n\n"
           "### ADR-001: Old\n- **Status:** superseded\n- **Superseded-by:** ADR-002\n")
    with pytest.raises(repair.PlanError, match="decision|not in force"):
        repair.stub_entry(log, "ADR-002", "upkeep")


def test_a_commit_line_that_starts_with_a_hash_is_kept():
    log = "### ADR-001: x\n- **Commit:** 1a2b3c4d (PR #5)\n- **Context:** a\n"
    assert "- **Commit:** 1a2b3c4d (PR #5)" in repair.stub_entry(log, "ADR-001", "split")


def test_a_stub_without_evidence_is_refused(tmp_path, capsys):
    log_path, argv = _project(tmp_path, [{"entry": "ADR-003", "class": "split", "evidence": " "}])
    assert repair.main(argv) == 1
    assert "evidence" in capsys.readouterr().err


def test_every_listed_entry_of_this_repo_is_a_stub_of_its_class():
    plan = json.loads((_REPO_ROOT / ".shipwright" / "planning" / "iterate" / "iterate-2026-12-07-a4-adr-retention"
                       / "retention-plan.json").read_text(encoding="utf-8"))
    log = (_REPO_ROOT / ".shipwright" / "agent_docs" / "decision_log.md").read_text(encoding="utf-8")
    entries = {e.ref: e for e in parse_entries(log)}
    for item in plan["stubs"]:
        entry = entries[item["entry"]]
        assert repair.is_stub(entry), entry.ref
        expected = "superseded" if item["class"] == "superseded" else "deprecated"
        assert entry.status == expected, entry.ref
    index = (_REPO_ROOT / ".shipwright" / "agent_docs" / "decision_log_index.md").read_bytes()
    assert len(index) <= 80_000
