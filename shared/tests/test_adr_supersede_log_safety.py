"""Writing the log safely and reading it one way (review findings on ``--supersedes``)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

from lib.adr_entries import parse_entries
from lib.adr_supersede import SupersedeError, resolve_targets
from lib.decision_log_index import render_decision_log_index
from tools.aggregate_decisions import aggregate
from tools.verifiers.common import check_adr_supersession_exists
from tools.write_decision_drop import write_decision_drop
from tools.write_decision_log import append_decision, format_entry

pytestmark = pytest.mark.covers("FR-01.11/AC114")

_SHARED = Path(__file__).resolve().parents[1]
_OLD = "# Decision Log\n\n### ADR-001: Old\n- **Date:** 2026-01-01\n- **Decision:** x\n"
_MARKED = _OLD.replace("### ADR-001: Old\n", "### ADR-001: Old\n- **Status:** superseded\n- **Superseded-by:** ADR-002\n")


def _log(root: Path) -> Path:
    return root / ".shipwright" / "agent_docs" / "decision_log.md"


def _seed(root: Path, text: str, eol: str = "\n") -> Path:
    path = _log(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))
    return path


def _new_entry(**extra) -> str:
    return format_entry(2, "s", "c", "c", "d", "q", "", "New", "", entry_date="2026-01-02", **extra)


def _drop(root: Path, name: str = "iterate-a", **extra) -> Path:
    path = root / ".shipwright" / "agent_docs" / "decision-drops" / f"{name}_001.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"run_id": name, "date": "2099-01-01", "section": "s", "title": "New",
                                "decision": "d", **extra}), encoding="utf-8")
    return path


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_an_append_keeps_the_logs_line_ending_byte_for_byte(tmp_path, eol):
    path = _seed(tmp_path, _OLD, eol)
    append_decision(tmp_path, "s", "c", "c", "d", "q", title="New", entry_date="2026-01-02", supersedes="ADR-001")
    assert path.read_bytes() == (_MARKED + _new_entry(supersedes=["ADR-001"])).replace("\n", eol).encode("utf-8")


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_a_release_keeps_the_logs_line_ending(tmp_path, eol):
    path = _seed(tmp_path, _OLD, eol)
    _drop(tmp_path, supersedes=["ADR-001"])
    assert aggregate(tmp_path)["aggregated"] == 1
    data = path.read_bytes()
    assert data.startswith(_MARKED.replace("\n", eol).encode("utf-8"))
    assert data.count(b"\r\n") == (data.count(b"\n") if eol == "\r\n" else 0)


def test_a_failure_after_the_append_never_says_nothing_was_written(tmp_path):
    _seed(tmp_path, _OLD)
    (_log(tmp_path).parent / "architecture.md").write_bytes(b"## Architecture Updates\n")
    (_log(tmp_path).parent / "decision-drops").mkdir()
    (_log(tmp_path).parent / "decision-drops" / "bullets").write_bytes(b"a file where the inbox folder belongs")
    run = subprocess.run(
        [sys.executable, str(_SHARED / "scripts" / "tools" / "write_decision_log.py"), "--project-root", str(tmp_path),
         "--section", "s", "--commit", "c", "--context", "c", "--decision", "d", "--consequences", "q",
         "--architecture-impact", "component"],
        capture_output=True, text=True, errors="replace", timeout=120,
    )
    assert run.returncode == 0 and "ADR-002 IS recorded" in run.stderr
    assert "ADR-002" in _log(tmp_path).read_text(encoding="utf-8")


@pytest.mark.parametrize("status", ["rejected", "proposed"])
@pytest.mark.parametrize("link", ["title", "field"])
def test_a_decision_never_in_force_replaces_nothing(status, link):
    title = "Later (supersedes ADR-001)" if link == "title" else "Later"
    field = "" if link == "title" else "- **Supersedes:** ADR-001\n"
    log = f"### ADR-001: Old\n\n### ADR-002: {title}\n- **Status:** {status}\n{field}"
    assert resolve_targets(log, ["ADR-001"]) == ["ADR-001"]
    assert "- ADR-001 " in render_decision_log_index(log)


def test_struck_through_status_text_is_not_the_status():
    assert parse_entries("### ADR-001: X\n- **Status:** ~~accepted~~ superseded\n")[0].status == "superseded"


@pytest.mark.parametrize("heading", ["### ADR-005 — Title", "### ADR-005 - Title", "### ADR-005: Title"])
def test_the_writer_and_f3_read_the_same_headings_and_ids(tmp_path, heading):
    _seed(tmp_path, f"# Decision Log\n\n{heading}\n- **Decision:** x\n")
    append_decision(tmp_path, "s", "c", "c", "d", "q", title="New", supersedes="ADR-5")
    assert check_adr_supersession_exists(tmp_path).ok
    assert parse_entries(_log(tmp_path).read_text(encoding="utf-8"))[0].title == "Title"


def test_f3_reads_a_short_id_and_a_padded_one_as_one_decision(tmp_path):
    _seed(tmp_path, "### ADR-042: Old\n- **Superseded-by:** ADR-43\n\n### ADR-043: New\n- **Supersedes:** ADR-42\n")
    assert check_adr_supersession_exists(tmp_path).ok


def test_a_missing_target_names_the_branch_behind_main(tmp_path):
    with pytest.raises(SupersedeError, match="merge main first"):
        resolve_targets(_OLD, ["ADR-009"])


@pytest.mark.parametrize("supersedes, kind", [("none", "decision"), ("ADR-001", "decision"), ("none", "finished-work")],
                         ids=["plain", "replacing", "finished"])
def test_a_written_drop_validates_against_its_schema(tmp_path, supersedes, kind):
    _seed(tmp_path, _OLD)
    path = write_decision_drop(tmp_path, run_id="iterate-2099-01-01-a", section="s", title="t", context="c",
                               decision="d", consequences="q", supersedes=supersedes,
                               kind=kind)
    schema = json.loads((_SHARED / "schemas" / "decision_drop.schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(json.loads(path.read_text(encoding="utf-8")), schema)


def test_the_kept_drops_are_returned_as_data(tmp_path):
    _seed(tmp_path, _OLD)
    _drop(tmp_path, supersedes=["ADR-009"])
    result = aggregate(tmp_path)
    assert [k["drop"] for k in result["kept_drops"]] == ["iterate-a_001.json"]
    assert "ADR-009" in result["kept_drops"][0]["reason"]


def test_two_drops_of_one_run_with_differing_context_never_lose_the_second(tmp_path):
    _seed(tmp_path, _OLD)
    _drop(tmp_path, supersedes=["ADR-001"], context="first wording")
    second = _drop(tmp_path, supersedes=["ADR-001"], context="corrected wording")
    second = second.rename(second.with_name("iterate-a_002.json"))
    _drop(tmp_path, supersedes=["ADR-001"], context="first wording")
    result = aggregate(tmp_path)
    assert result["aggregated"] == 1 and second.exists()
    assert [k["drop"] for k in result["kept_drops"]] == ["iterate-a_002.json"]
    reason = result["kept_drops"][0]["reason"]
    assert "may already be recorded as ADR-002" in reason and "compare" in reason


def test_a_drop_left_over_from_an_earlier_release_is_kept_not_deleted(tmp_path):
    _seed(tmp_path, _OLD)
    drop = _drop(tmp_path, supersedes=["ADR-001"])
    saved = drop.read_bytes()
    aggregate(tmp_path)
    before = _log(tmp_path).read_bytes()
    drop.write_bytes(saved)
    result = aggregate(tmp_path)
    assert drop.exists() and _log(tmp_path).read_bytes() == before
    assert "may already be recorded as ADR-002" in result["kept_drops"][0]["reason"]


def test_a_target_replaced_by_another_run_gets_no_same_run_hint(tmp_path):
    _seed(tmp_path, _OLD)
    _drop(tmp_path, supersedes=["ADR-001"])
    aggregate(tmp_path)
    _drop(tmp_path, "iterate-b", supersedes=["ADR-001"])
    assert "may already be recorded" not in aggregate(tmp_path)["kept_drops"][0]["reason"]


def test_an_indented_heading_is_read_by_f3_like_by_the_writer(tmp_path):
    _seed(tmp_path, "# Decision Log\n\n  ### ADR-005: Title\n- **Decision:** x\n")
    append_decision(tmp_path, "s", "c", "c", "d", "q", title="New", supersedes="ADR-005")
    assert check_adr_supersession_exists(tmp_path).ok
