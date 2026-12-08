"""``--supersedes``: marking a decision as replaced (``lib/adr_supersede``).

@covers FR-01.11/AC114
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from lib.adr_entries import parse_entries
from lib.adr_headers import parse_adr_headers
from lib.adr_supersede import SupersedeError, mark_superseded, parse_targets, resolve_targets
from tools.verifiers.common import check_adr_status_valid, check_adr_supersession_exists
from tools.write_decision_log import append_decision

pytestmark = pytest.mark.covers("FR-01.11/AC114")

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"

#: The real shapes: a blank line under the heading, colon outside the bold, H4
#: sub-sections (this repo's ADR-009..016).
_ADOPTED = (
    "# Decision Log\n\n"
    "### ADR-009: Adopted\n\n"
    "- **Status**: accepted (retroactive, llm-inferred)\n"
    "- **Date**: 2026-05-02\n\n"
    "#### Context\nStatus quo.\n\n"
    "```\n- **Status:** accepted\n```\n"
)


def _log(root: Path) -> Path:
    return root / ".shipwright" / "agent_docs" / "decision_log.md"


def _seed(root: Path, text: str) -> Path:
    path = _log(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _append(root: Path, title: str, **extra) -> int:
    return append_decision(
        root, section_ref="Build — x", commit_hash="abc", context="c",
        decision="d", consequences="q", title=title, **extra,
    )


def _entry(text: str, ref: str):
    return next(e for e in parse_entries(text) if e.ref == ref)


def _status_lines(text: str, ref: str) -> list[str]:
    return [line for _, line in _entry(text, ref).body if "**Status" in line]


def test_both_sides_are_written_and_f2_f3_pass(tmp_path):
    _append(tmp_path, "Old")
    _append(tmp_path, "Other")
    _append(tmp_path, "New", supersedes=["ADR-001,ADR-002"])
    text = _log(tmp_path).read_text(encoding="utf-8")
    new = _entry(text, "ADR-003")
    assert new.supersedes == ("ADR-001", "ADR-002")
    for ref in ("ADR-001", "ADR-002"):
        assert _status_lines(text, ref) == ["- **Status:** superseded"]
        assert _entry(text, ref).superseded_by == ("ADR-003",)
    assert check_adr_status_valid(tmp_path).ok
    assert check_adr_supersession_exists(tmp_path).ok
    headers = {h.id: h for h in parse_adr_headers(text)}
    assert headers["ADR-001"].status == "superseded"
    assert headers["ADR-001"].superseded_by == ("ADR-003",)


def test_an_existing_status_line_is_replaced_never_doubled(tmp_path):
    _seed(tmp_path, _ADOPTED)
    _append(tmp_path, "New", supersedes="ADR-9")
    text = _log(tmp_path).read_text(encoding="utf-8")
    assert _status_lines(text, "ADR-009") == ["- **Status:** superseded"]
    assert "```\n- **Status:** accepted\n```" in text, "a fenced example is not a field"
    assert "- **Date**: 2026-05-02" in text
    # the new entry spells the target as its heading does, so F3 resolves it
    assert "- **Supersedes:** ADR-009" in text
    assert check_adr_status_valid(tmp_path).ok and check_adr_supersession_exists(tmp_path).ok


@pytest.mark.parametrize("old", [
    "### ADR-001: X\n**Status**\naccepted\n\nbody\n",
    "## ADR-001 | 2026-01-01 | build | Commit abc\n\n### Status\nAccepted\n\n### Context\nc\n",
    "### ADR-001: X\nStatus: accepted\n",
])
def test_every_old_status_shape_ends_with_exactly_one_status(old):
    out = mark_superseded(old, ["ADR-001"], "ADR-002")
    entry = _entry(out, "ADR-001")
    assert entry.status == "superseded"
    assert "accepted" not in out.lower()
    assert out.count("**Status:** superseded") == 1


def test_a_prose_line_that_starts_with_status_is_neither_read_nor_removed():
    prose = "### ADR-001: X\n#### Context\nStatus: rejected requests get 429.\n"
    assert _entry(prose, "ADR-001").status == ""
    assert "Status: rejected requests get 429." in mark_superseded(prose, ["ADR-001"], "ADR-002")


def test_marking_twice_by_the_same_successor_changes_nothing():
    once = mark_superseded("### ADR-001: X\n- **Date:** 2026-01-01\n", ["ADR-001"], "ADR-002")
    assert mark_superseded(once, ["ADR-001"], "ADR-002") == once


def test_crlf_text_keeps_its_line_endings():
    out = mark_superseded("### ADR-001: X\r\n- **Date:** 2026-01-01\r\n", ["ADR-001"], "ADR-002")
    assert out.count("\r\n") == 4 and out.replace("\r\n", "").count("\n") == 0


@pytest.mark.parametrize("bad", ["", "ADR-", "DR-001", "ADR-1;ADR-2", "ADR-1,", "nine", ["ADR-1", 2]])
def test_a_malformed_target_is_refused(bad):
    with pytest.raises(SupersedeError):
        parse_targets(bad)


@pytest.mark.parametrize("log, why", [
    ("### ADR-001: X\n", "is not in decision_log.md"),
    ("```\n### ADR-005: Quoted\n```\n", "is not in decision_log.md"),
    ("### ADR-005: A\n\n### ADR-005: B\n", "appears 2 times"),
    ("### ADR-005: A\n- **Superseded-by:** ADR-007\n\n### ADR-007: B\n", "already superseded by ADR-007"),
    ("### ADR-005: A\n\n### ADR-007: B (supersedes ADR-005)\n", "already superseded by ADR-007"),
])
def test_a_target_that_cannot_be_replaced_is_refused_without_a_bypass_hint(log, why):
    with pytest.raises(SupersedeError, match=why) as caught:
        resolve_targets(log, ["ADR-005"])
    message = str(caught.value).lower()
    for invitation in ("without --supersedes", "by hand", "edit decision_log", "remove", "omit"):
        assert invitation not in message


def test_a_refused_append_writes_nothing(tmp_path):
    _append(tmp_path, "Old")
    before = _log(tmp_path).read_bytes()
    with pytest.raises(SupersedeError):
        _append(tmp_path, "New", supersedes="ADR-001,ADR-099")
    assert _log(tmp_path).read_bytes() == before


def test_a_sentence_about_superseding_retires_nothing(tmp_path):
    log = (
        "### ADR-001: Old\n\n### ADR-002: New\n- **Context:** Supersedes: ADR-001 was considered.\n"
        "```\n- **Supersedes:** ADR-001\n```\n"
    )
    assert resolve_targets(log, ["ADR-001"]) == ["ADR-001"]


def test_a_bare_link_line_that_goes_on_as_a_sentence_is_prose():
    log = "### ADR-001: Old\n\n### ADR-002: New\nSupersedes: ADR-001 was considered.\n"
    assert resolve_targets(log, ["ADR-001"]) == ["ADR-001"]
    listed = "### ADR-001: Old\n\n### ADR-002: New\nSupersedes: ADR-001\n"
    with pytest.raises(SupersedeError):
        resolve_targets(listed, ["ADR-001"])


def test_a_status_sub_heading_stays_inside_its_compact_entry():
    log = "### ADR-001: X\n### Status\nRejected\n\n### Context\nc\n\n### Notes\noutside\n"
    entry = _entry(log, "ADR-001")
    assert entry.status == "rejected" and "outside" not in [t for _, t in entry.body]
    out = mark_superseded(log, ["ADR-001"], "ADR-002")
    assert "Rejected" not in out and _entry(out, "ADR-001").status == "superseded"


# ------------------------------------------------------------- check F3


@pytest.mark.parametrize("value", ["ADR-099", "the newer one"])
def test_f3_fails_on_a_superseded_by_that_names_no_existing_decision(tmp_path, value):
    _seed(tmp_path, f"### ADR-001: X\n- **Status:** superseded\n- **Superseded-by:** {value}\n")
    result = check_adr_supersession_exists(tmp_path)
    assert not result.ok and "ADR-001 ->" in result.detail


# ------------------------------------------- installed layout, real processes


def _run(tool: str, project: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(_SCRIPTS / "tools" / tool), "--project-root", str(project), *args],
        cwd=project, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )


_FIELDS = ("--section", "s", "--context", "c", "--decision", "d", "--consequences", "q")


def test_cli_round_trip_in_a_project_outside_the_installation(tmp_path):
    """Drop, release aggregation and index tool as processes, run from the project."""
    project = tmp_path / "customer project"
    _seed(project, _ADOPTED)

    bad = _run("write_decision_drop.py", project, "--run-id", "iterate-x", "--title", "N",
               "--supersedes", "ADR-404", "--kind", "decision", *_FIELDS)
    assert bad.returncode == 1 and "ADR-404" in bad.stderr
    assert not (project / ".shipwright" / "agent_docs" / "decision-drops").exists()

    direct = _run("write_decision_log.py", project, "--commit", "abc", "--title", "N",
                  "--supersedes", "nonsense", *_FIELDS)
    assert direct.returncode == 2 and _log(project).read_text(encoding="utf-8") == _ADOPTED

    good = _run("write_decision_drop.py", project, "--run-id", "iterate-x", "--title", "N",
                "--supersedes", "ADR-009", "--kind", "decision", *_FIELDS)
    assert good.returncode == 0, good.stderr
    released = _run("aggregate_decisions.py", project)
    assert released.returncode == 0, released.stderr

    text = _log(project).read_text(encoding="utf-8")
    assert _entry(text, "ADR-009").superseded_by == ("ADR-010",)
    docs = _log(project).parent
    assert "ADR-009" not in (docs / "decision_log_index.md").read_text(encoding="utf-8")
    assert "(superseded by ADR-010)" in (docs / "decision_log_index_superseded.md").read_text(encoding="utf-8")


def _drop(root: Path, name: str, supersedes) -> Path:
    path = root / ".shipwright" / "agent_docs" / "decision-drops" / f"{name}_001.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "run_id": name, "date": "2099-01-01", "section": "s", "title": name,
        "decision": "d", "supersedes": supersedes,
    }), encoding="utf-8")
    return path


def test_release_keeps_a_drop_it_cannot_apply_and_numbers_stay_gapless(tmp_path):
    from tools.aggregate_decisions import aggregate

    _seed(tmp_path, "### ADR-001: Old\n")
    _drop(tmp_path, "iterate-a", ["ADR-001"])
    second = _drop(tmp_path, "iterate-b", ["ADR-001"])  # same target, same release
    broken = _drop(tmp_path, "iterate-c", {"ADR-001": True})
    bare_string = _drop(tmp_path, "iterate-g", "ADR-001")  # not the array the writer writes
    missing = _drop(tmp_path, "iterate-d", ["ADR-500"])
    _drop(tmp_path, "iterate-e", None)  # a key with no value is malformed too
    plain = tmp_path / ".shipwright" / "agent_docs" / "decision-drops" / "iterate-f_001.json"
    plain.write_text(json.dumps({"run_id": "iterate-f", "date": "2099-01-01", "section": "s",
                                 "decision": "d", "title": "iterate-f"}), encoding="utf-8")

    result = aggregate(tmp_path)

    assert result["adr_numbers"] == [2, 3] and result["aggregated"] == 2
    assert second.exists() and broken.exists() and bare_string.exists() and missing.exists() and not plain.exists()
    assert any("already superseded by ADR-002" in e for e in result["errors"])
    assert len([e for e in result["errors"] if "NOT aggregated" in e]) == 5
    text = _log(tmp_path).read_text(encoding="utf-8")
    assert _entry(text, "ADR-001").superseded_by == ("ADR-002",)
    assert check_adr_supersession_exists(tmp_path).ok


def test_a_drop_that_replaces_nothing_carries_no_list_and_a_new_target_is_a_new_drop(tmp_path):
    from tools.write_decision_drop import write_decision_drop

    _seed(tmp_path, "### ADR-001: Old\n")
    args = dict(run_id="iterate-x", section="s", title="t", context="c", decision="d", consequences="q",
                kind="decision")
    first = write_decision_drop(tmp_path, supersedes="none", **args)
    assert "supersedes" not in json.loads(first.read_text(encoding="utf-8"))
    second = write_decision_drop(tmp_path, supersedes="ADR-1", **args)
    assert second != first
    assert json.loads(second.read_text(encoding="utf-8"))["supersedes"] == ["ADR-001"]
    assert write_decision_drop(tmp_path, supersedes="ADR-001", **args) == second
