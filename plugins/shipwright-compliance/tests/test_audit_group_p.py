"""Group P (campaign intent-pyramid U1b): advisory intent-pyramid coherence.

Seeded violations are each caught by exactly one rule, a clean fixture is green,
and a legacy repo without intent.md reports "not applicable".
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import group_p  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")  # advisory audit group over the intent pyramid; no AC is claimed

INTENT = """---
intent_version: 1
product: Recipe Box
---

## Intent

- INT-01: Cooks keep recipes. [confirmed]

## Non-goals

- NG-01: Not a delivery service. [confirmed]

## Capabilities

- CAP-01 Collection: Keep recipes in a collection. [confirmed]
- CAP-02 Search: Find a recipe by pantry content. [assumption]

## Key scenarios

- SCN-01: A cook saves a recipe and finds it in the collection. [confirmed]
- SCN-02: A cook lists three ingredients and opens a suggestion. [assumption]
"""

SPEC = """# Spec

| ID | Area | Capability | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|---|
| FR-01.01 | Core | CAP-01 | Save | Must | Saves a recipe. | code | unit |
| FR-01.02 | Core | CAP-01 | List | Must | Lists recipes. | code | unit |
| FR-01.03 | Core | CAP-02 | Search | Must | Searches the pantry. | code | unit |

### Removed Requirements

| ID | Area | Capability | Name | Priority | Description | Basis | Layers |
|---|---|---|---|---|---|---|---|
| FR-01.09 | Core | CAP-01 | Old | Must | Gone. | code | unit |

## Scenario paths

| SCN | FRs it passes |
|---|---|
| SCN-01 | FR-01.01, FR-01.02 |
| SCN-02 | FR-01.03 |
"""


def _project(tmp_path: Path, spec: str = SPEC, intent: str | None = INTENT) -> Path:
    planning = tmp_path / ".shipwright" / "planning"
    (planning / "01-core").mkdir(parents=True)
    (planning / "01-core" / "spec.md").write_text(spec, encoding="utf-8")
    if intent is not None:
        (planning / "intent.md").write_text(intent, encoding="utf-8")
    return tmp_path


def _run(root: Path) -> dict:
    return {f.check_id: f for f in group_p.run(root, None, None)}


def _hit_ids(findings: dict) -> list[str]:
    return sorted(cid for cid, f in findings.items() if f.detail.startswith("advisory"))


def test_clean_fixture_is_green_and_reports_information(tmp_path: Path) -> None:
    findings = _run(_project(tmp_path))
    assert _hit_ids(findings) == []
    assert all(f.status == "pass" for f in findings.values())
    info = findings["P6"].detail
    assert "1 intent, 1 non-goals, 2 capabilities, 2 scenarios, 3 live FRs" in info
    assert "1 element(s) not confirmed" not in info and "2 element(s) not confirmed" in info
    assert "longest sentence 11 words (SCN-01)" in info


@pytest.mark.parametrize("mutate,rule", [
    (lambda s: s.replace("| FR-01.02 | Core | CAP-01 |", "| FR-01.02 | Core |  |"), "P1"),            # no CAP
    (lambda s: s.replace("| FR-01.02 | Core | CAP-01 |", "| FR-01.02 | Core | CAP-01, CAP-02 |"), "P1"),  # two CAPs
    (lambda s: s.replace("| FR-01.02 | Core | CAP-01 |", "| FR-01.02 | Core | CAP-77 |"), "P1"),      # unknown CAP
    (lambda s: s.replace("| FR-01.03 | Core | CAP-02 |", "| FR-01.03 | Core | CAP-01 |"), "P2"),      # CAP-02 loses its only FR
    (lambda s: s.replace("| SCN-02 | FR-01.03 |", "| SCN-02 |  |"), "P3"),                              # CAP-02 has no scenario
    (lambda s: s.replace("| SCN-01 | FR-01.01, FR-01.02 |", "| SCN-01 | FR-01.01, FR-05.05 |"), "P4"),  # unknown FR
    (lambda s: s.replace("| SCN-01 | FR-01.01, FR-01.02 |", "| SCN-01 | FR-01.01, FR-01.09 |"), "P4"),  # retired FR
    (lambda s: s.replace("| SCN-02 | FR-01.03 |", "| SCN-02 | FR-01.03 |\n| SCN-77 | FR-01.01 |"), "P5"),  # unknown SCN
])
def test_each_seeded_violation_is_caught_by_exactly_one_rule(tmp_path: Path, mutate, rule: str) -> None:
    findings = _run(_project(tmp_path, spec=mutate(SPEC)))
    assert _hit_ids(findings) == [rule], {k: v.detail for k, v in findings.items()}
    assert "fail" not in {f.status for f in findings.values()}  # advisory: never red


def test_legacy_repo_without_intent_is_not_applicable(tmp_path: Path) -> None:
    findings = group_p.run(_project(tmp_path, spec=SPEC.replace(" Capability |", "").replace("| CAP-01 ", ""), intent=None), None, None)
    assert {f.status for f in findings} == {"skip"}
    assert all("not applicable" in f.detail for f in findings)


LEGACY_SPEC = (
    SPEC.replace(" Capability |", "").replace("| CAP-01 ", "").replace("| CAP-02 ", "")
    .replace("|---|---|---|---|---|---|---|---|", "|---|---|---|---|---|---|---|")
)


def test_intent_with_only_legacy_specs_reports_one_line_not_a_hit_per_fr(tmp_path: Path) -> None:
    findings = _run(_project(tmp_path, spec=LEGACY_SPEC))
    assert "no spec carries a Capability column yet (3 live FR(s) unassigned)" in findings["P1"].detail
    assert findings["P2"].status == findings["P3"].status == "skip"
    assert "not applicable" in findings["P2"].detail and findings["P4"].status == "pass"


def test_fr_from_a_spec_without_the_column_is_a_p1_hit_when_another_spec_has_it(tmp_path: Path) -> None:
    root = _project(tmp_path)
    other = root / ".shipwright" / "planning" / "02-more"
    other.mkdir()
    (other / "spec.md").write_text(LEGACY_SPEC.split("### Removed")[0].replace("FR-01.0", "FR-02.0"), encoding="utf-8")
    assert "FR-02.01 (spec has no Capability column)" in _run(root)["P1"].detail


def test_same_fr_with_different_capabilities_across_specs_is_a_p1_hit(tmp_path: Path) -> None:
    root = _project(tmp_path)
    other = root / ".shipwright" / "planning" / "02-more"
    other.mkdir()
    (other / "spec.md").write_text(SPEC.split("### Removed")[0].replace("| FR-01.01 | Core | CAP-01 |", "| FR-01.01 | Core | CAP-02 |"), encoding="utf-8")
    assert "FR-01.01 (differs across specs: CAP-01 vs CAP-02)" in _run(root)["P1"].detail


@pytest.mark.parametrize("old,new,rule", [
    ("| SCN-02 | FR-01.03 |", "| SCN-2 | FR-01.03 |", "P5"),                     # mistyped SCN on the CAP's only path: no P3 echo
    ("| SCN-02 | FR-01.03 |", "| SCN-02 | FR-01.09 |", "P4"),                     # retired FR on the CAP's only path: no P3 echo
])
def test_a_defect_on_a_caps_only_path_is_not_echoed_by_p3(tmp_path: Path, old: str, new: str, rule: str) -> None:
    spec = SPEC.replace("| FR-01.09 | Core | CAP-01 |", "| FR-01.09 | Core | CAP-02 |").replace(old, new)
    findings = _run(_project(tmp_path, spec=spec))
    assert _hit_ids(findings) == [rule], {k: v.detail for k, v in findings.items()}


@pytest.mark.parametrize("old,new", [
    ("Keep recipes in a collection. [confirmed]", "Keep recipes in a collection. [confimed]"),   # status word
    ("Cooks keep recipes.", "Cooks keep recipes (see FR-01.02)."),                    # FR id in human text
])
def test_schema_owned_rules_are_reported_by_p0_alone(tmp_path: Path, old: str, new: str) -> None:
    assert old in INTENT
    findings = _run(_project(tmp_path, intent=INTENT.replace(old, new)))
    assert "schema rule" in findings["P0"].detail
    assert _hit_ids(findings) == ["P0"], {k: v.detail for k, v in findings.items()}


@pytest.mark.parametrize("seed,expected", [
    # Documented exceptions to one-seed-one-rule (ADR known properties): the same fact is seen by two rules.
    ("padding", ["P0", "P1", "P2"]),        # the specs still name CAP-01, which the padded id no longer matches
    ("blank_only_fr", ["P1", "P2"]),        # CAP-02's only FR names no CAP: unassigned AND CAP-02 has no valid FR
    ("unknown_fr_only_path", ["P3", "P4"]), # CAP-02's only path step names an unknown FR: CAP of it unknowable
])
def test_the_three_known_multi_rule_seeds_are_pinned(tmp_path: Path, seed: str, expected: list[str]) -> None:
    intent, spec = INTENT, SPEC
    if seed == "padding":
        intent = INTENT.replace("- CAP-01 Collection:", "- CAP-1 Collection:")
    elif seed == "blank_only_fr":
        spec = SPEC.replace("| FR-01.03 | Core | CAP-02 |", "| FR-01.03 | Core |  |")
    else:
        spec = SPEC.replace("| SCN-02 | FR-01.03 |", "| SCN-02 | FR-01.99 |")
    assert _hit_ids(_run(_project(tmp_path, spec=spec, intent=intent))) == expected


def test_ids_written_with_remarks_or_backticks_are_still_ids(tmp_path: Path) -> None:
    spec = SPEC.replace("| FR-01.01 | Core | CAP-01 |", "| FR-01.01 | Core | `CAP-01` (main) |").replace(
        "| SCN-01 | FR-01.01, FR-01.02 |", "| SCN-01 | `FR-01.01` (save), FR-01.02 |")
    assert _hit_ids(_run(_project(tmp_path, spec=spec))) == []


def test_unparseable_intent_is_reported_once_and_skips_the_rest(tmp_path: Path) -> None:
    findings = _run(_project(tmp_path, intent=INTENT.replace("## Capabilities", "## Wishes")))
    assert findings["P0"].detail.startswith("advisory — intent.md does not parse")
    assert {findings[c].status for c in ("P1", "P2", "P3", "P4", "P5", "P6")} == {"skip"}


def test_no_size_rule_a_huge_intent_stays_green(tmp_path: Path) -> None:
    big = INTENT.rstrip("\n") + "".join(f"\n- SCN-{n}: {'word ' * 300}end. [assumption]" for n in range(10, 70))
    findings = _run(_project(tmp_path, intent=big))
    assert _hit_ids(findings) == []
    assert "longest sentence 301 words" in findings["P6"].detail


def test_group_p_is_registered_and_in_the_default_run() -> None:
    from scripts.audit import audit_detector
    from scripts.audit._registry import register_all

    register_all()
    assert "P" in audit_detector.registered_groups()


@pytest.mark.parametrize("intent", [INTENT, INTENT.replace("## Capabilities", "## Wishes")])
def test_default_run_with_a_seeded_p_hit_or_a_broken_intent_never_reddens_the_audit(tmp_path: Path, intent: str) -> None:
    """Through ``run_all`` (the entry point of run_audit and the Stop hook): P is visible, never a failure."""
    from scripts.audit import audit_detector
    from scripts.audit._registry import register_all

    seeded = SPEC.replace("| SCN-02 | FR-01.03 |", "| SCN-02 | FR-05.05 |")
    root = _project(tmp_path, spec=seeded, intent=intent)
    (root / "shipwright_run_config.json").write_text("{}\n", encoding="utf-8")
    register_all()
    report = audit_detector.run_all(root, only=["P"], data=object(), run_gate=False)
    assert report.groups_run == ["P"] and not report.groups_skipped
    assert not report.any_fail
    assert {f.status for f in report.findings} <= {"pass", "skip"}
    assert any(f.detail.startswith("advisory") for f in report.findings)


def test_an_fr_shared_by_a_spec_with_the_column_and_one_without_is_the_no_column_hit_not_a_conflict(tmp_path: Path) -> None:
    root = _project(tmp_path)
    other = root / ".shipwright" / "planning" / "02-legacy"
    other.mkdir()
    (other / "spec.md").write_text(LEGACY_SPEC.split("### Removed")[0], encoding="utf-8")
    detail = _run(root)["P1"].detail
    assert "FR-01.01 (spec has no Capability column)" in detail and "differs across specs" not in detail


def test_missing_jsonschema_is_reported_not_read_as_clean(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "jsonschema", None)   # import raises ImportError
    detail = _run(_project(tmp_path))["P0"].detail
    assert detail.startswith("advisory —") and "jsonschema unavailable" in detail


def test_a_retired_row_of_a_still_live_fr_never_lends_it_a_capability(tmp_path: Path) -> None:
    spec = SPEC.replace("| FR-01.03 | Core | CAP-02 |", "| FR-01.03 | Core |  |").replace(
        "| FR-01.09 | Core | CAP-01 |", "| FR-01.03 | Core | CAP-02 |")
    findings = _run(_project(tmp_path, spec=spec))
    assert "FR-01.03 (none)" in findings["P1"].detail
    assert "CAP-02" in findings["P2"].detail          # its only live FR has no valid CAP
    assert findings["P3"].detail.startswith("every CAP")   # P3 does not judge a CAP P2 already reported
