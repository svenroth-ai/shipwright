"""The Test Evidence report's per-requirement drill-down (intent pyramid U6a2).

The RTM (``traceability-matrix.md``) is the one-page view: one honest status per
requirement and the folded history. ``test-evidence.md`` used to repeat that history as a
row per work event (hundreds of rows). It now carries what the RTM page does not: for each
requirement the latest test result, the state of each test layer (unit / integration /
end-to-end, from the traceability manifest), how many events touched it, and the link to
the requirement's row in the RTM.

The status words are the RTM's own (``build_rows``, one shared layer index), so the two documents
cannot disagree on a requirement's status. (Without recorded work events the report keeps its
legacy body and no drill-down: the RTM's legacy view reads the sections there, not these rows.)
Sibling leaf modules plus two shared helpers (path set up here); never imports ``test_evidence`` or ``rtm_generator``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.lib._rtm_capability_view import STATUS_WORDS, build_rows, fr_title
from scripts.lib._rtm_layer_columns import layer_states, load_layer_index
from scripts.lib._rtm_links import fr_anchor_id
from scripts.lib._rtm_timeline import shown_event_ids
from scripts.lib.event_display import event_anchor

# shared/scripts holds markdown_table and tests_block (outside the `lib/` namespace, ADR-045).
_SHARED_SCRIPTS = Path(__file__).resolve().parents[4] / "shared" / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

if TYPE_CHECKING:
    from scripts.lib.data_collector import ComplianceData

RTM = "traceability-matrix.md"
_LAYERS = ("unit", "integration", "e2e")


def _events_per_fr(data) -> dict[str, int]:
    counts: dict[str, int] = {}
    for we in data.work_events:
        for fr_id in we.affected_frs:
            counts[fr_id] = counts.get(fr_id, 0) + 1
    return counts


def _last_verified(latest, shown: frozenset) -> str:
    """``<date> (iter|build)``; ``iter`` links to the RTM timeline row when the RTM carries one."""
    if latest is None:
        return "—"
    date = latest.timestamp[:10]
    if latest.source != "iterate":
        return f"{date} (build)"
    frag = event_anchor(latest.id, RTM) if latest.id in shown else None
    return f"{date} ([iter]({frag}))" if frag else f"{date} (iter)"


def drilldown_section(data: ComplianceData) -> list[str]:
    """``## Per-Requirement Drill-down`` - one row per requirement; ``[]`` without requirements."""
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (test_evidence)
    from tests_block import progression_result  # noqa: PLC0415 - shared skip-vs-fail SSOT (FR-01.10 AC12)

    layer_idx = load_layer_index(data.project_root)
    rows = build_rows(data, layer_idx)
    if not rows:
        return []
    shown = shown_event_ids(data)
    counts = _events_per_fr(data)
    lines = [
        "## Per-Requirement Drill-down",
        "",
        STATUS_WORDS,
        "",
        "One row per requirement. *Tests passing* is `passed/total` of the latest run that executed "
        "tests (`(diff run)`: only part of the tests ran); the layer columns come from the traceability manifest, read exactly as the RTM status reads it "
        "(`ok` = a passing test is recorded, `tagged, not run` = tests exist but no result is recorded, "
        "`none tagged` = a required layer without a tagged test, `failed` = a recorded failure, "
        "`n/a` = layer not required, `—` = unknown). "
        f"*Events* links to the requirement's row in the [RTM]({RTM}).",
        "",
        "| Requirement | Status | Tests passing | Result | Unit | Integration | E2E | Events | Last verified |",
        "|-------------|--------|---------------|--------|------|-------------|-----|--------|---------------|",
    ]
    for r in rows:
        states = layer_states(layer_idx, r.req.id)
        layers = [states.get(layer, "—") for layer in _LAYERS]
        n = counts.get(r.req.id, 0)
        events = f"[{n}]({RTM}#{fr_anchor_id(r.req.id)})" if n else "0"
        # Skip-aware: a gap to the total is skipped tests, never a failure (FR-01.10 AC12); an explicit
        # skip count with a residual still reads FAIL (as the D4 detective does), even beside Tested.
        result = (
            progression_result(r.latest.tests_passed, r.latest.tests_total,
                               r.latest.tests_skipped, data.baseline_failure_count)
            if r.latest else "—"
        )
        lines.append(
            f"| {escape_cell(f'{r.req.id} {fr_title(r.req)}')} | {escape_cell(r.status)} | {escape_cell(r.tests)} "
            f"| {escape_cell(result)} | {layers[0]} | {layers[1]} | {layers[2]} | {events} "
            f"| {_last_verified(r.latest, shown)} |"
        )
    return [*lines, ""]


__all__ = ["drilldown_section"]
