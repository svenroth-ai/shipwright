"""RTM layer coverage folded into the one status (traceability TT2, reworked by U6a1).

Until U6a1 the RTM printed ``Unit | Integration | E2E`` glyph columns next to a ``COVERED``
status, so one row could say "covered" and "MISSING" at once. The glyphs are gone: the
traceability manifest's layer coverage now decides the ONE status word.

* a REQUIRED layer with no tagged test at all -> ``Tested, but no <layer> test tagged to it``;
* a required layer whose tagged test's recorded run FAILED -> ``... a failing <layer> test``;
* tagged tests that merely have no recorded run (the committed manifest is generated
  without a test run) are NOT a gap - the status stays ``Tested``;
* an FR the manifest does not know claims nothing.

The key lookup (``namespace::FR-id`` from the id alone) stays pinned here; the
collision rule is pinned through the rendered RTM in ``test_rtm_capability_view``.
"""

from __future__ import annotations

import json
from pathlib import Path

from scripts.lib._rtm_layer_columns import layer_problems, layer_states, load_layer_index
from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.rtm_generator import generate
import pytest



def _write_manifest(tmp_path: Path, requirements: dict, **extra) -> None:
    path = tmp_path / ".shipwright" / "compliance" / "test-traceability.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "schema_version": 4, "collector_version": "test", "generated_at": "t",
        "source_commit": "x", "spec_hash": "h", "requirements": requirements,
        "orphans": [], "invalid_tags": [], "invalid_layers": [], "untagged_tests": [],
        **extra,
    }), encoding="utf-8")


def _link(layer, executed="not_run"):
    return {"id": f"t_{layer}", "path": "t", "layer": layer, "status": "enabled",
            "executed": executed, "tag_source": "pytest_marker"}


def _node(fr_id, required, coverage, tests=None):
    return {
        "id": fr_id, "spec_path": "s/spec.md", "title": fr_id, "priority": "Must",
        "status": "active", "required_layers": list(required),
        "required_layers_source": "explicit", "tests": tests or {}, "coverage": coverage,
    }


def _data(tmp_path, *, split="01-auth", fr_id="FR-01.01"):
    data = ComplianceData(project_root=tmp_path, timestamp="2026-06-28T00:00:00Z")
    data.requirements = [
        RequirementInfo(id=fr_id, text="Login works", priority="Must", split=split),
    ]
    data.work_events = [
        WorkEvent(id="evt-00000001", timestamp="2026-06-01T00:00:00Z", source="iterate",
                  tests_passed=5, tests_total=5, affected_frs=[fr_id]),
    ]
    return data


def _status(result: str, fr_id="FR-01.01") -> str:
    rows = [l for l in result.splitlines() if l.startswith(f"| [{fr_id}]")]
    assert rows, f"{fr_id} row missing"
    return [c.strip() for c in rows[0].split("|")][2]   # | Requirement | Status | ...


@pytest.mark.covers("FR-01.10/AC18")
def test_the_layer_glyph_columns_are_gone(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "ok"},
                                                        {"unit": [_link("unit", "pass")]})})
    result = generate(_data(tmp_path))
    assert "| Unit | Integration | E2E |" not in result
    assert "MISSING" not in result


@pytest.mark.covers("FR-01.10/AC18")
def test_all_required_layers_covered_is_plain_tested(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "ok"},
                                                        {"unit": [_link("unit", "pass")]})})
    assert _status(generate(_data(tmp_path))) == "Tested"


@pytest.mark.covers("FR-01.10/AC18")
def test_a_required_layer_with_no_tagged_test_is_named(tmp_path):
    """AC1 — unit-but-no-E2E reads as one honest status, never COVERED next to MISSING."""
    _write_manifest(tmp_path, {
        "01::FR-01.01": _node("FR-01.01", ["unit", "e2e"], {"unit": "ok", "e2e": "MISSING"},
                              {"unit": [_link("unit", "pass")]}),
    })
    assert _status(generate(_data(tmp_path))) == "Tested, but no end-to-end test tagged to it"


@pytest.mark.covers("FR-01.10/AC18")
def test_tagged_tests_without_a_recorded_run_are_not_a_gap(tmp_path):
    """The committed manifest is generated without a test run: every layer reads MISSING
    though tests exist. That is 'not measured', not a traceability gap."""
    _write_manifest(tmp_path, {
        "01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "MISSING"}, {"unit": [_link("unit")]}),
    })
    assert _status(generate(_data(tmp_path))) == "Tested"


@pytest.mark.covers("FR-01.10/AC18")
def test_a_recorded_failure_is_named(tmp_path):
    _write_manifest(tmp_path, {
        "01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "MISSING"},
                              {"unit": [_link("unit", "fail")]}),
    })
    assert _status(generate(_data(tmp_path))) == "Tested, but a failing unit test"


@pytest.mark.covers("FR-01.10/AC18")
def test_both_remarks_are_joined_in_one_status(tmp_path):
    _write_manifest(tmp_path, {
        "01::FR-01.01": _node("FR-01.01", ["unit", "e2e"], {"unit": "MISSING", "e2e": "MISSING"},
                              {"unit": [_link("unit", "fail")]}),
    })
    assert _status(generate(_data(tmp_path))) == (
        "Tested, but no end-to-end test tagged to it and a failing unit test")


@pytest.mark.covers("FR-01.10/AC18")
def test_absent_manifest_claims_nothing(tmp_path):
    assert _status(generate(_data(tmp_path))) == "Tested"


@pytest.mark.covers("FR-01.10/AC18")
def test_namespaced_key_resolves_this_rows_own_node(tmp_path):
    """The row matches its OWN namespace::FR entry — another FR does not bleed in."""
    _write_manifest(tmp_path, {
        "01::FR-01.01": _node("FR-01.01", ["e2e"], {"e2e": "ok"}, {"e2e": [_link("e2e", "pass")]}),
        "02::FR-02.02": _node("FR-02.02", ["e2e"], {"e2e": "MISSING"}),
    })
    assert _status(generate(_data(tmp_path, split="01-auth"))) == "Tested"


@pytest.mark.covers("FR-01.10/AC18")
def test_row_resolves_after_its_split_directory_is_renamed(tmp_path):
    """S3's whole point, at the RTM seam: the lookup never sees the split directory."""
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["e2e"], {"e2e": "MISSING"})})
    result = generate(_data(tmp_path, split="99-renamed-away"))
    assert _status(result) == "Tested, but no end-to-end test tagged to it"


@pytest.mark.covers("FR-01.10/AC18")
def test_unknown_fr_gets_no_problems(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "MISSING"})})
    assert layer_problems(load_layer_index(tmp_path), "FR-05.05") == ([], [])


@pytest.mark.covers("FR-01.10/AC18")
def test_local_key_derivation_matches_the_shared_model(tmp_path):
    """Drift guard: ``_rtm_layer_columns`` keeps a local copy of the key derivation so it
    stays dependency-light. Pin it to the shared original so the two cannot diverge.

    Loaded BY PATH rather than via ``sys.path.insert`` (ADR-045): prepending
    ``shared/scripts/lib`` would make every module in it importable under a bare
    top-level name for the rest of the pytest session."""
    import importlib.util  # noqa: PLC0415
    import sys  # noqa: PLC0415

    path = Path(__file__).resolve().parents[3] / "shared/scripts/lib/requirement_model.py"
    spec = importlib.util.spec_from_file_location("requirement_model", path)
    requirement_model = importlib.util.module_from_spec(spec)
    sys.modules["requirement_model"] = requirement_model  # dataclass resolves its module
    spec.loader.exec_module(requirement_model)

    from scripts.lib._rtm_layer_columns import _key_for_id  # noqa: PLC0415
    for fr in ("FR-01.01", "FR-42.99", "FR-07.02"):
        assert _key_for_id(fr) == requirement_model.key_for_id(fr)


@pytest.mark.covers("FR-01.10/AC19")
def test_layer_states_read_the_manifest_as_the_rtm_status_does(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node(
        "FR-01.01", ["unit", "integration"], {"unit": "MISSING", "integration": "MISSING"},
        {"unit": [_link("unit")], "integration": [_link("integration", "fail")]})})
    idx = load_layer_index(tmp_path)
    assert layer_states(idx, "FR-01.01") == {"unit": "tagged, not run", "integration": "failed", "e2e": "n/a"}
    assert layer_states(idx, "FR-09.99") == {}


@pytest.mark.covers("FR-01.10/AC19")
def test_an_unrecognised_coverage_value_is_unknown_not_not_required(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["unit", "e2e"], {"unit": "ok", "e2e": "weird"})})
    assert layer_states(load_layer_index(tmp_path), "FR-01.01") == {"unit": "ok", "integration": "n/a"}


@pytest.mark.covers("FR-01.10/AC19")
def test_an_ambiguous_id_claims_nothing_in_both_readers(tmp_path):
    _write_manifest(tmp_path, {"01::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "MISSING"}),
                               "02::FR-01.01": _node("FR-01.01", ["unit"], {"unit": "MISSING"})})
    idx = load_layer_index(tmp_path)
    assert layer_problems(idx, "FR-01.01") == ([], [])
    assert layer_states(idx, "FR-01.01") == {}
