"""Intent pyramid U4: the project phase, on two test briefs, writes an intent.md that audit group P finds green.

The intent is written by the shared tool the skill prescribes (``intent_write.py draft``, run as a command), the specs follow the
skill's own FR-table template, and the REAL group P judges the result. A brief is the small structure an interview would have produced:
the test replays its outcome, it does not (cannot) replay the conversation.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import group_p  # noqa: E402

pytestmark = [pytest.mark.covers("FR-01.10"), pytest.mark.covers("FR-01.02/AC16")]  # advisory audit group over the intent pyramid; AC16 is the project-phase promise these briefs prove

_SHARED = PLUGIN_ROOT.parent.parent / "shared" / "scripts" / "tools"
_HEAD = "| ID | Area | Capability | Name | Priority | Description | Basis | Layers |\n|---|---|---|---|---|---|---|---|\n"

BRIEF_A = {
    "intent": {"product": "Recipe Box", "intent": ["Home cooks keep and find their own recipes in one place."],
               "non_goals": ["Not a grocery delivery service."],
               "capabilities": [{"name": "Collection", "text": "Keep recipes in a personal collection."},
                                {"name": "Pantry search", "text": "Find a recipe by what is in the pantry."}],
               "scenarios": ["A cook pastes a recipe and finds it in the collection.", "A cook lists three ingredients and opens a suggestion."]},
    "splits": {"01-core": {"rows": [("FR-01.01", "CAP-01", "Save a recipe"), ("FR-01.02", "CAP-02", "Search by pantry")],
                           "paths": [("SCN-01", "FR-01.01"), ("SCN-02", "FR-01.02")]}},
}
BRIEF_B = {
    "intent": {"product": "Clinic Booking", "intent": ["Patients book and move appointments without a phone call.", "Staff see the day at a glance."],
               "non_goals": ["Not a medical record system.", "Not a payment provider."],
               "capabilities": [{"name": "Booking", "text": "Book, move and cancel an appointment online."},
                                {"name": "Day view", "text": "See every appointment of the day in one list."},
                                {"name": "Reminders", "text": "Remind a patient before the appointment."}],
               "scenarios": ["A patient books a slot and gets a confirmation.", "A receptionist opens the day and sees who is next.",
                             "A patient gets a reminder the day before and cancels."]},
    "splits": {"01-booking": {"rows": [("FR-01.01", "CAP-01", "Book a slot"), ("FR-01.02", "CAP-01", "Move a booking")],
                              "paths": [("SCN-01", "FR-01.01, FR-01.02"), ("SCN-03", "FR-01.02")]},
               "02-staff": {"rows": [("FR-02.01", "CAP-02", "Day list"), ("FR-02.02", "CAP-03", "Send reminder")],
                            "paths": [("SCN-02", "FR-02.01"), ("SCN-03", "FR-02.02")]}},
}


def _spec(rows, paths) -> str:
    body = "".join(f"| {i} | Area | {cap} | {name} | Must | The system SHALL work. | interview | unit |\n" for i, cap, name in rows)
    table = "".join(f"| {scn} | {frs} |\n" for scn, frs in paths)
    return f"## 2. Functional Requirements\n\n{_HEAD}{body}\n## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n{table}"


def _write_project(root: Path, brief: dict, *, with_intent: bool = True) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    if with_intent:      # Step 1b first: the intent exists before any requirement
        draft = root / "draft.json"
        draft.write_text(json.dumps(brief["intent"]), encoding="utf-8")
        done = subprocess.run([sys.executable, str(_SHARED / "intent_write.py"), "draft", "--project-root", str(root), "--from-json", str(draft)],
                              capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
    for name, split in brief["splits"].items():
        (root / ".shipwright" / "planning" / name).mkdir(parents=True, exist_ok=True)
        (root / ".shipwright" / "planning" / name / "spec.md").write_text(_spec(split["rows"], split["paths"]), encoding="utf-8")
    return root


def _findings(root: Path) -> dict:
    return {f.check_id: f for f in group_p.run(root, None, None)}


@pytest.mark.parametrize("brief", [BRIEF_A, BRIEF_B], ids=["recipe-box", "clinic-booking"])
def test_a_project_written_the_skill_way_is_gate_p_green(tmp_path, brief):
    root = _write_project(tmp_path, brief)
    found = _findings(root)
    assert [f.check_id for f in found.values()] == ["P0", "P1", "P2", "P3", "P4", "P5", "P6"]
    assert [cid for cid in ("P0", "P1", "P2", "P3", "P4", "P5") if found[cid].detail.startswith("advisory")] == []
    assert all(f.status == "pass" for f in found.values())
    assert f"{len(brief['intent']['capabilities'])} capabilities" in found["P6"].detail


def test_the_same_requirements_without_the_intent_are_not_applicable_never_a_pass_by_accident(tmp_path):
    found = _findings(_write_project(tmp_path, BRIEF_A, with_intent=False))
    assert {f.status for f in found.values()} == {"skip"}


def test_a_requirement_left_without_a_capability_is_the_one_finding_group_p_reports(tmp_path):
    brief = {**BRIEF_B, "splits": {**BRIEF_B["splits"], "02-staff": {"rows": [("FR-02.01", "CAP-02", "Day list"), ("FR-02.02", "", "Send reminder")],
                                                                      "paths": [("SCN-02", "FR-02.01"), ("SCN-03", "FR-02.02")]}}}
    found = _findings(_write_project(tmp_path, brief))
    assert [cid for cid in ("P0", "P1", "P2", "P3", "P4", "P5") if found[cid].detail.startswith("advisory")] == ["P1", "P2"]  # FR-02.02 names none; CAP-03 then has no FR


_FIRST = (
    "import json, sys\nfrom pathlib import Path\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "from tools.verifiers.intent_first_check import check_intent_first\n"
    "r = check_intent_first(Path(sys.argv[2]))\n"
    "print(json.dumps({'ok': r.ok, 'detail': r.detail}))\n"
)


def _project_check(root: Path) -> dict:
    """The shared project-phase check, run in its own process (its ``lib`` is the shared package, not this plugin's)."""
    done = subprocess.run([sys.executable, "-c", _FIRST, str(PLUGIN_ROOT.parent.parent / "shared" / "scripts"), str(root)],
                          capture_output=True, check=False)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")
    return json.loads(done.stdout.decode("utf-8"))


def _full_app(root: Path) -> Path:
    (root / ".shipwright" / "config").mkdir(parents=True, exist_ok=True)
    (root / ".shipwright" / "config" / "shipwright_project_config.json").write_text('{"scope": "full_app"}', encoding="utf-8")
    return root


def _p123_hits(root: Path) -> list[str]:
    found = _findings(root)
    return [cid for cid in ("P1", "P2", "P3") if found[cid].detail.startswith("advisory")]


@pytest.mark.parametrize("brief", [BRIEF_A, BRIEF_B], ids=["recipe-box", "clinic-booking"])
def test_the_shared_short_form_and_group_p_agree_that_a_clean_brief_is_clean(tmp_path, brief):
    root = _full_app(_write_project(tmp_path, brief))
    assert _project_check(root)["ok"] is True and _p123_hits(root) == []


def test_the_shared_short_form_and_group_p_agree_on_each_seeded_gap(tmp_path):
    """Same defect, same verdict from both: a requirement without a capability, a capability without a requirement, one without a scenario path."""
    gaps = {
        "no-cap": {**BRIEF_A, "splits": {"01-core": {"rows": [("FR-01.01", "CAP-01", "Save"), ("FR-01.02", "", "Search")], "paths": BRIEF_A["splits"]["01-core"]["paths"]}}},
        "no-fr": {**BRIEF_A, "splits": {"01-core": {"rows": [("FR-01.01", "CAP-01", "Save"), ("FR-01.02", "CAP-01", "Search")], "paths": BRIEF_A["splits"]["01-core"]["paths"]}}},
        "no-path": {**BRIEF_A, "splits": {"01-core": {"rows": BRIEF_A["splits"]["01-core"]["rows"], "paths": [("SCN-01", "FR-01.01")]}}},
    }
    for name, brief in gaps.items():
        root = _full_app(_write_project(tmp_path / name, brief))
        assert _project_check(root)["ok"] is False and _p123_hits(root), name
