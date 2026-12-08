"""The RTM's one-page view: requirements grouped by capability, one honest status each.

Intent pyramid U6a1 (``2026-11-27-intent-pyramid`` brief, sections 6a/6b). ``rtm_generator``
used to print an 11-column table with whole FR paragraphs in the cells, a ``COVERED``
status next to a ``MISSING`` layer glyph, and a ``first -> latest`` progression nobody
read. This module replaces that table:

* the first line is one plain sentence with the verdict and what needs attention;
* gaps come before passes (``## Needs attention``);
* one table, rows grouped by capability (CAP) and then FR, the FR as a **title only**
  (the ``Name`` column, at most :data:`MAX_TITLE` characters, never the description);
* four columns after the requirement: **Status** in plain words, **Tests passing**
  (``passed/total`` of the latest event that ran tests), **Last verified**, **Scenario**.

**One status.** The status folds every signal the old table spread over four columns
(work events, the reconciliation helper, open triage items, the layer coverage of the
traceability manifest) into ONE phrase, in this precedence: an open finding, never
verified, needs re-verification, work with no test run, a failure recorded in the latest
run, a required layer without a passing test, tested. ``Tested`` is only ever printed when nothing above applies, so the
table can no longer say "covered" next to "missing".

Age is informational, never a penalty (cc3/AR-05): nothing here consults a date to decide
a status. The per-FR history lives in ``_rtm_timeline`` (folded, newest 10).

Stdlib + the sibling leaf modules; never imports ``rtm_generator`` (no cycle).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.lib._rtm_layer_columns import layer_problems, load_layer_index
from scripts.lib._rtm_links import fr_anchor_id
from scripts.lib._rtm_reconciliation_render import _compute_reconciliation_safe, _evt_anchor_ref
from scripts.lib._rtm_status import latest_tested_event, open_triage_by_fr, render_triage_links

# shared/scripts holds tests_block (outside the `lib/` namespace, ADR-045).
_SHARED_SCRIPTS = Path(__file__).resolve().parents[4] / "shared" / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from tests_block import residual_failures  # noqa: E402

if TYPE_CHECKING:
    from scripts.lib._rtm_layer_columns import LayerIndex
    from scripts.lib.data_collector import ComplianceData

MAX_TITLE = 80
_ATTENTION_CAP = 5
_UNASSIGNED = "Unassigned"
_CAP_RE = re.compile(r"^CAP-\d{2,}$")
_LAYER_WORDS = {"unit": "unit", "integration": "integration", "e2e": "end-to-end"}

TESTED = "Tested"
NOT_VERIFIED = "Never verified"
NO_TEST_RUN = "Work recorded, no test run"
NEEDS_REVERIFY = "Needs re-verification"
FAILING = "Failing"


def fr_title(req) -> str:
    """The FR as a title only: its ``Name`` (else the requirement text), one line, <= MAX_TITLE."""
    raw = " ".join((getattr(req, "name", "") or req.text or req.id).split())
    return raw if len(raw) <= MAX_TITLE else raw[: MAX_TITLE - 1].rstrip() + "…"


@dataclass(frozen=True)
class FrRow:
    """One requirement as the table shows it."""

    req: object
    status: str          # plain words; carries a markdown link when a finding is open
    ok: bool             # True only for TESTED
    tests: str           # "passed/total" of the latest tested event, or an em dash
    latest: object       # the latest tested WorkEvent, or None
    scenarios: tuple[str, ...]
    capability: str      # a CAP id, or _UNASSIGNED


def _scenarios(project_root: Path, requirements) -> dict[str, list[str]]:
    try:
        from scripts.lib.collectors._test_links_scenarios import scenarios_by_requirement  # noqa: PLC0415
    except ImportError:
        return {}

    entries = []
    for spec_path in sorted({r.spec_path for r in requirements if r.spec_path}):
        try:
            entries.append(((project_root / spec_path).read_text(encoding="utf-8"), spec_path))
        except OSError:
            continue
    return scenarios_by_requirement(entries)


def capability_names(project_root: Path) -> dict[str, str]:
    """``CAP-nn -> short name`` from ``intent.md``; empty when the project has none or it does not parse."""
    try:
        from scripts.lib.collectors._lib_loader import load_shared_lib  # noqa: PLC0415

        doc = load_shared_lib("intent_parser").read_intent(project_root)
    except (ImportError, OSError, ValueError):
        return {}
    return {c["id"]: c.get("name", "") for c in (doc or {}).get("capabilities", [])}


def _layer_gap(layer_idx, fr_id: str) -> str:
    """The honest layer remark for a tested FR: what has no tagged test, what failed, else ``""``."""
    if fr_id in layer_idx.collisions:       # a fanned bare tag credits every node sharing the id: do not claim "Tested"
        return "its traceability evidence is ambiguous (the id appears on several entries)"
    untagged, failed = layer_problems(layer_idx, fr_id)
    parts = []
    if untagged:
        parts.append("no " + " or ".join(_LAYER_WORDS[l] for l in untagged) + " test tagged to it")
    if failed:
        parts.append("a failing " + " and ".join(_LAYER_WORDS[l] for l in failed) + " test")
    return " and ".join(parts)


def build_rows(data: ComplianceData, layer_idx: LayerIndex | None = None) -> list[FrRow]:
    """One :class:`FrRow` per requirement, in the requirements' own order (``layer_idx``: reuse an already built layer index)."""
    fr_events: dict[str, list] = {}
    for we in data.work_events:
        for fr_id in we.affected_frs:
            fr_events.setdefault(fr_id, []).append(we)
    triage = open_triage_by_fr(data.project_root)
    rec = _compute_reconciliation_safe(data.work_events)
    if layer_idx is None:
        layer_idx = load_layer_index(data.project_root)
    scenarios = _scenarios(data.project_root, data.requirements)

    rows = []
    for req in data.requirements:
        events = fr_events.get(req.id, [])
        tested = [we for we in events if we.tests_total and we.tests_total > 0]
        latest = latest_tested_event(tested) if tested else None
        tests = f"{latest.tests_passed}/{latest.tests_total}" if latest else "—"
        if latest and latest.tests_scope == "diff":
            tests += " (diff run)"
        failed = residual_failures(latest.tests_passed, latest.tests_total, latest.tests_skipped) if latest else 0
        findings = render_triage_links(triage.get(req.id, []))
        gap = _layer_gap(layer_idx, req.id) if latest else ""
        failing = f"{FAILING}: {failed} test{'' if failed == 1 else 's'} in the latest run"
        if findings:
            status = "Open finding → " + findings
        elif not events:
            status = NOT_VERIFIED
        elif rec.status(req.id) == "needs_reverification":
            status = NEEDS_REVERIFY          # more specific than "no test run": behaviour changed, nothing re-ran it
        elif latest is None:
            status = NO_TEST_RUN
        elif failed:
            status = failing
        elif gap:
            status = f"Tested, but {gap}"
        else:
            status = TESTED
        if failed and status != failing:  # an open finding or stale proof must not hide the failures
            status = f"{status} · {failing}"
        cap = req.capability if _CAP_RE.match(getattr(req, "capability", "") or "") else _UNASSIGNED
        rows.append(FrRow(req, status, status == TESTED, tests, latest,
                          tuple(scenarios.get(req.id, ())), cap))
    return rows


def verdict_line(rows: list[FrRow]) -> str:
    """The one plain sentence at the top: how many requirements are tested, what is not."""
    total = len(rows)
    ok = sum(r.ok for r in rows)
    if ok == total:
        return f"**All {total} requirements are tested and current.**"
    base = [r.status.split(f" · {FAILING}:")[0] for r in rows]  # a row may carry failures on top
    counts = {
        "with failing tests": sum(r.status.startswith(FAILING) or f"· {FAILING}:" in r.status for r in rows),
        "never verified": sum(s == NOT_VERIFIED for s in base),
        "with work but no test run": sum(s == NO_TEST_RUN for s in base),
        "needing re-verification": sum(s == NEEDS_REVERIFY for s in base),
        "with an open finding": sum(r.status.startswith("Open finding") for r in rows),
        "tested with a gap in the test layers": sum(r.status.startswith("Tested, but") for r in rows),
    }
    detail = ", ".join(f"{n} {words}" for words, n in counts.items() if n)
    verb = "needs" if total - ok == 1 else "need"
    return f"**{ok} of {total} requirements are tested and current; {total - ok} {verb} attention: {detail}.**"


def _fr_ref(req) -> str:
    """The FR id linked to its row in the spec (``../../`` - the report is two levels deep)."""
    return f"[{req.id}](../../{req.spec_path}#{req.id.lower().replace('.', '')})"


def attention_section(rows: list[FrRow]) -> list[str]:
    """Gaps first: one line per requirement that is not plainly tested (capped, never silent)."""
    gaps = [r for r in rows if not r.ok]
    if not gaps:
        return []
    lines = ["## Needs attention", ""]
    lines += [f"- {_fr_ref(r.req)} {fr_title(r.req)} — {r.status}" for r in gaps[:_ATTENTION_CAP]]
    if len(gaps) > _ATTENTION_CAP:
        lines.append(f"- … and {len(gaps) - _ATTENTION_CAP} more in the table below")
    return [*lines, ""]


def _cell(text: object) -> str:
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (rtm_generator)

    return escape_cell(text)


def last_verified(latest, shown_events: frozenset) -> str:
    """``<date> (iter|build)``; the ``iter`` token links to the event's timeline row when the RTM carries one."""
    if latest.source != "iterate":
        return f"{latest.timestamp[:10]} (build)"
    frag = _evt_anchor_ref(latest.id) if latest.id in shown_events else None
    return f"{latest.timestamp[:10]} ({f'[iter]({frag})' if frag else 'iter'})"


def capability_table(rows: list[FrRow], names: dict[str, str], shown_events: frozenset) -> list[str]:
    """The one table, rows grouped by capability, then by FR order. No grouping rows without a Capability column."""
    lines = [
        "## Requirements by capability",
        "",
        "| Requirement | Status | Tests passing | Last verified | Scenario |",
        "|-------------|--------|---------------|---------------|----------|",
    ]
    grouped = any(r.capability != _UNASSIGNED for r in rows)
    order = sorted({r.capability for r in rows}, key=lambda c: (c == _UNASSIGNED, c))
    for cap in order if grouped else [None]:
        members = [r for r in rows if cap is None or r.capability == cap]
        if cap is not None:
            label = f"{cap} {names.get(cap, '')}".strip()
            tested = sum(r.ok for r in members)
            lines.append(f"| **{_cell(label)}** ({tested} of {len(members)} tested) | | | | |")
        for r in members:
            cell = f"{_fr_ref(r.req)}<a id=\"{fr_anchor_id(r.req.id)}\"></a> {fr_title(r.req)}"
            lines.append(
                f"| {_cell(cell)} | {r.status} | {r.tests} "
                f"| {last_verified(r.latest, shown_events) if r.latest else '—'} "
                f"| {_cell(', '.join(r.scenarios) or '—')} |"
            )
    return [*lines, ""]


STATUS_WORDS = (
    "Status words: Tested · Failing (the latest run recorded failed tests) · Needs re-verification "
    "(behaviour changed since the last test run) · Never verified · Work recorded, no test run · "
    "Tested, but <gap> (a required test layer has no tagged or no passing test) · Open finding (links the inbox card)."
)

LEGEND = (
    "> **How to read this** — *Status* is one phrase per requirement. " + STATUS_WORDS + " "
    "*Tests passing* is `passed/total` of the latest run that executed tests (unless the status says Failing, a gap "
    "to the total means skipped tests; `(diff run)` means that run executed only part of the tests). *Last verified* is that run's "
    "date; age is informational, not a penalty. *Scenario* lists the key scenarios whose path passes the "
    "requirement (from `## Scenario paths`)."
)


__all__ = ["FrRow", "MAX_TITLE", "STATUS_WORDS", "TESTED", "attention_section", "build_rows", "capability_names",
           "capability_table", "fr_title", "last_verified", "verdict_line", "LEGEND"]
