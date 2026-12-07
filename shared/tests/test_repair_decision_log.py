"""The maintainer repair of this repository's decision log (agent-docs A3).

``scripts/repair_decision_log.py`` applies a reviewed plan: close a code block
that swallowed entries, turn duplicate entries into stubs, and mark pairs whose
successor is already in the log. Covers FR-01.11/AC115 (the index lists only
decisions in force) for logs repaired this way.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from lib.adr_entries import parse_entries
from lib.decision_log_index import render_decision_log_index, render_superseded_index
from tools.verifiers.common import check_adr_status_valid, check_adr_supersession_exists

pytestmark = pytest.mark.covers("FR-01.11/AC115")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "repair_decision_log", _REPO_ROOT / "scripts" / "repair_decision_log.py")
repair = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = repair
_spec.loader.exec_module(repair)

_ANCHOR = "└── last tree line"
_LOG = "\n".join([
    "# Decision Log", "",
    "### ADR-009: Same decision", "", "- **Status**: accepted", "- **Date**: 2026-05-02", "",
    "#### Context", "Twin.", "", "---", "",
    "## Imported", "", "```", "tree/", _ANCHOR, "", "---", "",
    "### ADR-001: Same decision", "", "- **Status**: accepted", "", "#### Context", "Twin.", "", "---", "",
    "```", "tree/", _ANCHOR, "", "---", "",
    "### ADR-017: Old way", "- **Date:** 2026-06-01", "- **Context:** a", "", "---", "",
    "### ADR-018: New way", "- **Date:** 2026-06-02", "- **Context:** b", "", "---", "",
    "### ADR-019: Newest way", "- **Date:** 2026-06-03", "- **Context:** c", "",
])
_PLAN = {
    "close_fences": [{"after": _ANCHOR, "count": 2}],
    "duplicates": [{"stub": "ADR-009", "of": "ADR-001", "evidence": "same title and body"}],
    "links": [{"old": "ADR-017", "new": "ADR-018", "evidence": "018 replaces the way of 017"}],
}


def _project(tmp_path: Path, plan: dict = _PLAN, log: str = _LOG, eol: str = "\r\n") -> tuple[Path, Path]:
    log_path = tmp_path / ".shipwright" / "agent_docs" / "decision_log.md"
    log_path.parent.mkdir(parents=True)
    log_path.write_bytes(log.replace("\n", eol).encode("utf-8"))
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    return log_path, plan_path


def _run(tmp_path: Path, plan_path: Path, *extra: str) -> int:
    return repair.main(["--project-root", str(tmp_path), "--plan", str(plan_path), *extra])


def _entry(text: str, ref: str):
    return next(e for e in parse_entries(text) if e.ref == ref)


def test_dry_run_writes_nothing(tmp_path, capsys):
    log_path, plan_path = _project(tmp_path)
    before = log_path.read_bytes()
    assert _run(tmp_path, plan_path) == 0
    assert log_path.read_bytes() == before
    assert "ADR-009" in capsys.readouterr().out
    assert not (log_path.parent / "decision_log_index.md").exists()


def test_apply_repairs_the_log_keeps_line_endings_and_is_repeatable(tmp_path, capsys):
    log_path, plan_path = _project(tmp_path)
    assert "ADR-001" not in [e.ref for e in parse_entries(log_path.read_bytes().decode())]
    assert _run(tmp_path, plan_path, "--apply") == 0
    raw = log_path.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n")
    text = raw.decode("utf-8")

    assert [e.ref for e in parse_entries(text)] == ["ADR-009", "ADR-001", "ADR-017", "ADR-018", "ADR-019"]
    stub = _entry(text, "ADR-009")
    assert stub.title == "duplicate of ADR-001"
    assert [line for _, line in stub.body if line] == [
        "- **Status:** superseded", "- **Superseded-by:** ADR-001", "- **Date:** 2026-05-02", "---"]
    assert _entry(text, "ADR-017").superseded_by == ("ADR-018",)
    assert _entry(text, "ADR-017").status == "superseded"
    assert _entry(text, "ADR-018").supersedes == ("ADR-017",)

    index = (log_path.parent / "decision_log_index.md").read_text(encoding="utf-8")
    assert index == render_decision_log_index(text)
    assert "- ADR-001 " in index and "- ADR-009 " not in index and "- ADR-017 " not in index
    assert "(superseded by ADR-001)" in render_superseded_index(text)
    assert check_adr_status_valid(tmp_path).ok and check_adr_supersession_exists(tmp_path).ok

    capsys.readouterr()
    (log_path.parent / "decision_log_index.md").unlink()  # a refresh that never happened
    assert _run(tmp_path, plan_path, "--apply", "--json") == 0
    assert (log_path.parent / "decision_log_index.md").read_text(encoding="utf-8") == index
    assert json.loads(capsys.readouterr().out) == {"applied": False, "changes": []}
    assert log_path.read_bytes() == raw


def test_a_chain_is_applied_in_any_order(tmp_path):
    plan = {"links": [
        {"old": "ADR-018", "new": "ADR-019", "evidence": "x"},
        {"old": "ADR-017", "new": "ADR-018", "evidence": "y"},
    ]}
    log_path, plan_path = _project(tmp_path, plan, eol="\n")
    assert _run(tmp_path, plan_path, "--apply") == 0
    text = log_path.read_text(encoding="utf-8")
    assert _entry(text, "ADR-018").superseded_by == ("ADR-019",)
    assert _entry(text, "ADR-018").supersedes == ("ADR-017",)
    assert _entry(text, "ADR-017").superseded_by == ("ADR-018",)


@pytest.mark.parametrize("plan, reason", [
    ({"close_fences": [{"after": _ANCHOR, "count": 3}]}, "expected 3"),
    ({"duplicates": [{"stub": "ADR-018", "of": "ADR-017", "evidence": "x"}]}, "titles differ"),
    ({"duplicates": [{"stub": "ADR-099", "of": "ADR-017", "evidence": "x"}]}, "ADR-099"),
    ({"links": [{"old": "ADR-017", "new": "ADR-018", "evidence": " "}]}, "evidence"),
    ({"links": [{"old": "ADR-018", "new": "ADR-017", "evidence": "x"}]}, "stands above"),
    ({"links": [{"old": "ADR-017", "new": "ADR-099", "evidence": "x"}]}, "ADR-099"),
    ({"links": [{"old": "ADR-017", "new": "ADR-018", "evidence": "x"},
                {"old": "ADR-017", "new": "ADR-019", "evidence": "x"}]}, "already superseded"),
    ({"linkz": []}, "linkz"),
    ({"links": [{"old": "ADR-017"}]}, "new"),
])
def test_a_refused_plan_changes_nothing(tmp_path, capsys, plan, reason):
    log_path, plan_path = _project(tmp_path, plan)
    before = log_path.read_bytes()
    assert _run(tmp_path, plan_path, "--apply") == 1
    assert log_path.read_bytes() == before
    assert reason in capsys.readouterr().err


def test_a_missing_log_or_unreadable_plan_is_refused(tmp_path, capsys):
    plan_path = tmp_path / "plan.json"
    plan_path.write_text("{}", encoding="utf-8")
    assert _run(tmp_path, plan_path, "--apply") == 1
    plan_path.write_text("not json", encoding="utf-8")
    assert _run(tmp_path, plan_path) == 1
    assert "decision_log" in capsys.readouterr().err


@pytest.mark.parametrize("plan", [None, [], {"links": None}, {"close_fences": [{"after": "x", "count": 1.5}]}])
def test_a_malformed_plan_is_refused_not_crashed(tmp_path, plan):
    log_path, plan_path = _project(tmp_path, plan)
    before = log_path.read_bytes()
    assert _run(tmp_path, plan_path, "--apply") == 1
    assert log_path.read_bytes() == before


@pytest.mark.parametrize("closer", ["\n```", "\n\n````"])
def test_a_block_that_is_already_closed_gets_no_second_fence(closer):
    log = f"```\ntree\n{_ANCHOR}{closer}\n\n### ADR-001: A\n"
    assert repair.close_fence(log, _ANCHOR, 1) == log


def test_closing_after_a_last_line_without_newline_is_repeatable():
    once = repair.close_fence(f"```\r\ntree\r\n{_ANCHOR}", _ANCHOR, 1)
    assert once == f"```\r\ntree\r\n{_ANCHOR}\r\n```\r\n"
    assert repair.close_fence(once, _ANCHOR, 1) == once


@pytest.mark.parametrize("ref,status", [("ADR-018", "rejected"), ("ADR-018", "proposed"), ("ADR-017", "deprecated")])
def test_a_link_with_an_entry_that_is_not_in_force_is_refused(ref, status):
    log = _LOG.replace(f"### {ref}: ", f"### {ref}: X\n- **Status:** {status}\n#### ")
    with pytest.raises(repair.PlanError):
        repair.link(log, "ADR-017", "ADR-018")


def test_a_stub_never_drops_a_link_only_the_copy_carries():
    log = _LOG.replace("- **Date**: 2026-05-02", "- **Date**: 2026-05-02\n- **Supersedes:** ADR-017")
    log = repair.close_fence(log, _ANCHOR, 2)
    with pytest.raises(repair.PlanError):
        repair.stub_duplicate(log, "ADR-009", "ADR-001")


def test_a_copy_with_a_line_of_its_own_is_refused_until_the_plan_names_it():
    extra = "- **Commit**: `abc123`"
    log = _LOG.replace("- **Date**: 2026-05-02", f"- **Date**: 2026-05-02\n{extra}")
    log = repair.close_fence(log, _ANCHOR, 2)
    with pytest.raises(repair.PlanError, match="abc123"):
        repair.stub_duplicate(log, "ADR-009", "ADR-001")
    kept = repair.stub_duplicate(log, "ADR-009", "ADR-001", keep=(extra,))
    assert extra in [t for _, t in _entry(kept, "ADR-009").body]
    assert repair.stub_duplicate(kept, "ADR-009", "ADR-001", keep=(extra,)) == kept
    assert "abc123" not in repair.stub_duplicate(log, "ADR-009", "ADR-001", paraphrase="reworded")
    with pytest.raises(repair.PlanError):
        repair.stub_duplicate(log, "ADR-009", "ADR-001", keep=("- **Commit**: `other`",))


def test_a_successor_keeps_the_link_it_already_had():
    once = repair.link(_LOG.replace("```\n", ""), "ADR-017", "ADR-019")
    twice = repair.link(once, "ADR-018", "ADR-019")
    assert sorted(_entry(twice, "ADR-019").supersedes) == ["ADR-017", "ADR-018"]


# --- this repository's own log -------------------------------------------------

_LOG_PATH = _REPO_ROOT / ".shipwright" / "agent_docs" / "decision_log.md"


def _live():
    assert _LOG_PATH.is_file(), "this repository tracks its decision log"
    return parse_entries(_LOG_PATH.read_text(encoding="utf-8"))


def test_no_two_entries_of_this_repo_have_identical_bodies():
    seen: dict[str, list[str]] = {}
    for e in _live():
        lines = [t.strip() for _, t in e.body if t.strip() and t.strip() != "---"]
        if all(t.startswith(("- **Status", "- **Superseded-by", "- **Date")) for t in lines):
            continue  # a stub: only fields, so two of them may well read alike
        seen.setdefault("\n".join(lines), []).append(e.ref)
    assert [refs for refs in seen.values() if len(refs) > 1] == []


def test_the_duplicates_of_this_repo_point_at_their_originals():
    by_ref = {e.ref: e for e in _live()}
    pairs = {f"ADR-{n + 8:03d}": f"ADR-{n:03d}" for n in range(1, 9)}
    pairs |= {"ADR-088": "ADR-077", "ADR-311": "ADR-309"}
    for stub, original in pairs.items():
        assert original in by_ref, f"{original} is not readable (inside a code block?)"
        assert by_ref[stub].superseded_by == (original,)
        assert by_ref[stub].status == "superseded"
        assert by_ref[stub].title == f"duplicate of {original}"
        lines = [t for _, t in by_ref[stub].body if t.strip() not in ("", "---")]
        assert all(t.startswith(("- **Status", "- **Superseded-by", "- **Date", "- **Commit")) for t in lines), stub
    assert any("87dbf72a8614bcf85ab28c2793517800fa907450" in t for _, t in by_ref["ADR-009"].body)


def test_f2_and_f3_pass_on_this_repo():
    _live()
    status = check_adr_status_valid(_REPO_ROOT)
    links = check_adr_supersession_exists(_REPO_ROOT)
    assert status.ok, status.detail
    assert links.ok, links.detail
