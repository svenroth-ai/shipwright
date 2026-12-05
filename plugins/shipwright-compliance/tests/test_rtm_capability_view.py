"""RTM rework (intent pyramid U6a1): rows grouped by capability, one honest status, a short page.

Pins what the brief's "done when" asks for - a summary under 60 lines and no FR paragraph in
any cell - on a fixture shaped like shipwright itself (24 FRs under 9 capabilities), plus the
grouping, scenario and status behaviour behind it.
"""

from __future__ import annotations

from pathlib import Path

from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.rtm_generator import generate
import pytest


_INTENT = """---
intent_version: 1
product: Demo
---

## Intent

- INT-01: Demo does things. [assumption]

## Non-goals

- NG-01: Not a thing. [assumption]

## Capabilities

- CAP-01 Build new: Build it. [assumption]
- CAP-02 Verify: Check it. [assumption]

## Key scenarios

- SCN-01: You build and check. [assumption]
"""

_SPEC = """# Spec

## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.01, FR-01.02 |
| SCN-02 | FR-01.02 |
"""


def _project(tmp_path: Path, *, intent: bool = True, spec: bool = True) -> Path:
    if intent:
        (tmp_path / ".shipwright" / "planning").mkdir(parents=True, exist_ok=True)
        (tmp_path / ".shipwright" / "planning" / "intent.md").write_text(_INTENT, encoding="utf-8")
    if spec:
        d = tmp_path / ".shipwright" / "planning" / "01-a"
        d.mkdir(parents=True, exist_ok=True)
        (d / "spec.md").write_text(_SPEC, encoding="utf-8")
    return tmp_path


def _req(fr: str, cap: str = "", name: str = "", text: str = "A paragraph. " * 30):
    return RequirementInfo(id=fr, text=text, name=name or f"Title of {fr}", priority="Must",
                           split="01-a", spec_path=".shipwright/planning/01-a/spec.md", capability=cap)


def _ev(i: int, frs, ts="2026-06-01T00:00:00Z", passed=5, total=5):
    return WorkEvent(id=f"evt-{i:08x}", timestamp=ts, source="iterate", description=f"work {i}",
                     tests_passed=passed, tests_total=total, affected_frs=list(frs))


def _data(tmp_path, reqs, events):
    d = ComplianceData(project_root=tmp_path, timestamp="2026-06-30T00:00:00Z")
    d.requirements, d.work_events = reqs, events
    return d


def _summary(out: str) -> list[str]:
    return out.split("## Verification Timeline")[0].splitlines()


@pytest.mark.covers("FR-01.10/AC18")
def test_rows_are_grouped_by_capability_with_names_from_intent(tmp_path):
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01"), _req("FR-01.02", "CAP-02")],
                         [_ev(1, ["FR-01.01", "FR-01.02"])]))
    assert "| **CAP-01 Build new** (1 of 1 tested) | | | | |" in out
    assert "| **CAP-02 Verify** (1 of 1 tested) | | | | |" in out
    assert out.index("CAP-01 Build new") < out.index("FR-01.01") < out.index("CAP-02 Verify") < out.index("FR-01.02")


@pytest.mark.covers("FR-01.10/AC18")
def test_an_fr_without_a_capability_lands_in_unassigned_last(tmp_path):
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01"), _req("FR-01.02", ""), _req("FR-01.03", "CAP-9")],
                         [_ev(1, ["FR-01.01"])]))
    assert out.rindex("**Unassigned**") > out.index("CAP-01 Build new")
    assert out.count("**Unassigned**") == 1                      # blank and a malformed id share the group


@pytest.mark.covers("FR-01.10/AC18")
def test_a_spec_without_the_column_renders_one_flat_table(tmp_path):
    root = _project(tmp_path, intent=False)
    out = generate(_data(root, [_req("FR-01.01"), _req("FR-01.02")], [_ev(1, ["FR-01.01"])]))
    assert "**Unassigned**" not in out and "**CAP-" not in out
    assert "| Requirement | Status |" in out


@pytest.mark.covers("FR-01.10/AC18")
def test_scenarios_come_from_the_scenario_paths_table(tmp_path):
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01"), _req("FR-01.02", "CAP-01"), _req("FR-01.03", "CAP-01")],
                         [_ev(1, ["FR-01.01", "FR-01.02", "FR-01.03"])]))
    rows = {l.split("|")[1].split("]")[0].lstrip(" ["): l.split("|")[5].strip()
            for l in out.splitlines() if l.startswith("| [FR-")}
    assert rows == {"FR-01.01": "SCN-01", "FR-01.02": "SCN-01, SCN-02", "FR-01.03": "—"}


@pytest.mark.covers("FR-01.10/AC18")
def test_the_status_is_one_phrase_never_covered_next_to_missing(tmp_path):
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01")], [_ev(1, ["FR-01.01"])]))
    assert "COVERED" not in out and "MISSING" not in out and "NO TESTS" not in out


@pytest.mark.covers("FR-01.10/AC18")
def test_the_summary_is_short_and_no_cell_holds_an_fr_paragraph(tmp_path):
    """24 FRs under 9 capabilities - shipwright's own shape - stay under 60 lines."""
    root = _project(tmp_path)
    reqs = [_req(f"FR-01.{i:02d}", f"CAP-{(i - 1) % 9 + 1:02d}") for i in range(1, 25)]
    events = [_ev(i, [f"FR-01.{i:02d}"], passed=5, total=6) for i in range(1, 19)]   # 6 never verified
    out = generate(_data(root, reqs, events))
    summary = _summary(out)
    assert len(summary) < 60, len(summary)
    cells = [c.strip() for l in summary if l.startswith("|") for c in l.split("|")]
    assert max(len(c) for c in cells) < 200          # a title is 80 characters; the paragraph is 390
    assert "A paragraph." not in "\n".join(summary)


@pytest.mark.covers("FR-01.10/AC18")
def test_the_attention_list_is_capped_and_says_how_many_more(tmp_path):
    root = _project(tmp_path)
    reqs = [_req(f"FR-01.{i:02d}", "CAP-01") for i in range(1, 11)]
    out = generate(_data(root, reqs, [_ev(1, ["FR-01.01"])]))
    block = out.split("## Needs attention")[1].split("##")[0]
    assert block.count("\n- ") == 6                    # five FRs + the "and N more" line
    assert "… and 4 more in the table below" in block


@pytest.mark.covers("FR-01.10/AC18")
def test_the_verdict_is_the_first_line_after_the_provenance(tmp_path):
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01"), _req("FR-01.02", "CAP-01")], [_ev(1, ["FR-01.01"])]))
    first = next(l for l in out.splitlines() if l.startswith("**"))
    assert first == "**1 of 2 requirements are tested and current; 1 needs attention: 1 never verified.**"
    assert out.index(first) < out.index("## Needs attention")


@pytest.mark.covers("FR-01.10/AC18")
def test_the_timeline_is_folded_and_the_page_is_deterministic(tmp_path):
    root = _project(tmp_path)
    data = _data(root, [_req("FR-01.01", "CAP-01")], [_ev(i, ["FR-01.01"], ts=f"2026-06-{i:02d}T00:00:00Z") for i in range(1, 15)])
    out = generate(data)
    assert out == generate(data)
    assert out.count("<details>") == 1 and "showing 10 of 14" in out


@pytest.mark.covers("FR-01.10/AC18")
def test_a_stale_capability_id_keeps_its_group_without_a_name(tmp_path):
    """A CAP the FR table names but intent.md no longer has (renumbered, retired) is not hidden:
    it stays a visible group under its own id, the nameless label is the signal (audit group P
    reports the dangling reference)."""
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-07")], [_ev(1, ["FR-01.01"])]))
    assert "| **CAP-07** (1 of 1 tested) | | | | |" in out


@pytest.mark.covers("FR-01.10/AC18")
def test_the_event_behind_last_verified_is_pinned_when_newer_events_ran_no_tests(tmp_path):
    root = _project(tmp_path)
    events = [_ev(1, ["FR-01.01"], ts="2026-06-01T00:00:00Z")]                       # the only tested run
    events += [_ev(i, ["FR-01.01"], ts=f"2026-06-{i:02d}T00:00:00Z", passed=0, total=0) for i in range(2, 14)]
    out = generate(_data(root, [_req("FR-01.01", "CAP-01")], events))
    assert '<a id="evt-00000001"></a>' in out and "2026-06-01 ([iter](#evt-00000001))" in out


@pytest.mark.covers("FR-01.10/AC18")
def test_a_project_with_no_events_keeps_the_legacy_view_the_gates_read(tmp_path):
    """The pre-commit coverage gate and Cmp2 parse the legacy 'Traceability coverage' line."""
    root = _project(tmp_path)
    out = generate(_data(root, [_req("FR-01.01", "CAP-01")], []))
    assert "| Traceability coverage |" in out and "## Requirements by capability" not in out


@pytest.mark.covers("FR-01.10/AC18")
def test_a_collided_display_id_never_reads_as_plainly_tested(tmp_path):
    root = _project(tmp_path)
    import json
    m = root / ".shipwright" / "compliance" / "test-traceability.json"
    m.parent.mkdir(parents=True, exist_ok=True)
    node = {"id": "FR-01.01", "coverage": {"unit": "ok"}, "tests": {"unit": [{"executed": "pass"}]}}
    m.write_text(json.dumps({"schema_version": 4, "requirements": {"01::FR-01.01": node, "02::FR-01.01": node}}), encoding="utf-8")
    out = generate(_data(root, [_req("FR-01.01", "CAP-01")], [_ev(1, ["FR-01.01"])]))
    assert "ambiguous" in out
