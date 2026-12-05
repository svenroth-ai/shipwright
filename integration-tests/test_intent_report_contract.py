"""The intent report as a published contract (intent pyramid U6b).

``shared.contracts.compliance.read_intent_report`` is how a later reader (the WebUI iterate, adopt)
gets the dashboard's page one as data. Pinned here, through the contract and never through the
plugin's own modules: the surface names, the schema it validates against, ``None`` for "no report",
a loud error for a damaged one, and a real round trip (producer -> file -> contract reader) on a
fixture project.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

_INTENT = """---
intent_version: 1
product: Demo
---

## Intent

- INT-01: Demo does things. [assumption]

## Capabilities

- CAP-01 Build: Build it. [assumption]

## Key scenarios

- SCN-01: You build it. [assumption]
"""

_SPEC = """# Spec

## Functional Requirements

| ID | Name | Capability | Description | Priority |
|---|---|---|---|---|
| FR-01.01 | Build it | CAP-01 | The product builds. | Must |

## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.01 |
"""


@pytest.fixture
def contract():
    from shared.contracts import compliance

    return compliance


@pytest.fixture
def project(tmp_path: Path) -> Path:
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-demo").mkdir(parents=True)
    (plan / "intent.md").write_text(_INTENT, encoding="utf-8")
    (plan / "01-demo" / "spec.md").write_text(_SPEC, encoding="utf-8")
    return tmp_path


@pytest.mark.covers("FR-01.10/AC20")
def test_the_surface_names_the_file_the_version_and_the_published_shape(contract) -> None:
    assert contract.INTENT_REPORT_RELPATH == ".shipwright/compliance/intent-report.json"
    assert contract.INTENT_REPORT_VERSION == 1
    schema = Path(contract.intent_report_schema_path())
    assert schema == REPO_ROOT / "shared" / "schemas" / "intent_report.schema.json" and schema.is_file()
    for name in ("read_intent_report", "validate_intent_report", "INTENT_REPORT_RELPATH"):
        assert name in contract.__all__


@pytest.mark.covers("FR-01.10/AC20")
def test_no_report_is_none_not_an_error(contract, tmp_path: Path) -> None:
    assert contract.read_intent_report(tmp_path) is None


@pytest.mark.covers("FR-01.10/AC20")
def test_the_generated_report_round_trips_through_the_contract(contract, project: Path) -> None:
    contract.run_report(project, contract.collect_all(project), "dashboard")
    report = contract.read_intent_report(project)
    assert report is not None and report["applicable"] and report["product"] == "Demo"
    assert [c["id"] for c in report["capabilities"]] == ["CAP-01"]
    assert report["capabilities"][0]["frs_total"] == 1
    assert report["page_one"]["lines"] <= report["page_one"]["max_lines"]
    assert contract.validate_intent_report(report) == []


@pytest.mark.covers("FR-01.10/AC20")
def test_a_damaged_report_raises_and_names_the_problem(contract, project: Path) -> None:
    contract.run_report(project, contract.collect_all(project), "dashboard")
    path = project / contract.INTENT_REPORT_RELPATH
    good = json.loads(path.read_text(encoding="utf-8"))

    path.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ValueError, match="unreadable"):
        contract.read_intent_report(project)

    path.write_text(json.dumps({**good, "report_version": 2}), encoding="utf-8")
    with pytest.raises(ValueError, match="report_version"):
        contract.read_intent_report(project)

    path.write_text(json.dumps({k: v for k, v in good.items() if k != "capabilities"}), encoding="utf-8")
    with pytest.raises(ValueError, match="published shape"):
        contract.read_intent_report(project)


@pytest.mark.covers("FR-01.10/AC20")
def test_a_reader_ignores_keys_a_later_version_adds(contract, project: Path) -> None:
    contract.run_report(project, contract.collect_all(project), "dashboard")
    path = project / contract.INTENT_REPORT_RELPATH
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "added_later": {"x": 1}}),
                    encoding="utf-8")
    assert contract.read_intent_report(project)["added_later"] == {"x": 1}

@pytest.mark.covers("FR-01.10/AC20")
def test_the_reader_validates_against_the_schema_file_that_ships_with_it(contract, project: Path) -> None:
    schema_file = Path(contract.intent_report_schema_path())
    assert schema_file.parent == REPO_ROOT / "shared" / "schemas"
    required = json.loads(schema_file.read_text(encoding="utf-8"))["required"]
    assert required, "the shipped schema must name the keys a reader can rely on"
    contract.run_report(project, contract.collect_all(project), "dashboard")
    path = project / contract.INTENT_REPORT_RELPATH
    good = json.loads(path.read_text(encoding="utf-8"))
    for key in required:                      # every key the shipped schema requires is enforced by the reader
        path.write_text(json.dumps({k: v for k, v in good.items() if k != key}), encoding="utf-8")
        with pytest.raises(ValueError, match="published shape|report_version"):
            contract.read_intent_report(project)
