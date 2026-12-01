"""File selection and initial ownership for the events replay gate."""

import re
from pathlib import Path

from scripts.lib.suite_root_plan import RootPlan

# Deliberately broad: a miss silently shrinks the gate.
EVENT_RELATED = re.compile(
    r"shipwright_events|record_event|events_log|events_layout|read_events|EVENT_FILE|"
    r"ensure_current|finalize_iterate|events\.jsonl|append_event|latest_event_dt|"
    r"finalized_run_ids|work_completed|phase_completed|event_context|attach_commit"
)
_UNIT_S4 = re.compile(
    r"finalize|record_event|attach_commit|completion_writer|newline_integrity|iterate_entry|"
    r"append_|commit_event_followup|event_seeder|phase_history|decision_drop|convert_configs|"
    r"verif|tests_block|test_evidence|f11|seal")
_UNIT_S2 = re.compile(r"ledger_anchor|reader|read_events|latest_event|record_boundary|events_log|position")


def classify_unit(test_id: str) -> str:
    """Initial owner of a known failure (hand-editable in the JSON afterwards)."""
    low = test_id.lower()
    if _UNIT_S4.search(low):
        return "S4"
    if _UNIT_S2.search(low):
        return "S2"
    return "S3"


def select_files(plan: RootPlan) -> list[Path]:
    """Event-related `test_*.py` files of one root (fixture trees are data)."""
    out = []
    for path in sorted(plan.root.rglob("test_*.py")):
        rel = path.relative_to(plan.root).parts
        if "fixtures" in rel or "node_modules" in rel or ".venv" in rel:
            continue
        try:
            if EVENT_RELATED.search(path.read_text(encoding="utf-8", errors="replace")):
                out.append(path)
        except OSError:
            continue
    return out
