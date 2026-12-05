"""The RTM's verification history, folded per requirement (newest 10).

Intent pyramid U6a1. The old timeline was one table with a row per work event (hundreds
of rows on a mature project). This one is a ``<details>`` block per requirement with at
most :data:`PER_FR` events, newest first, so the page reads as a summary and the history
is one click away. Older events stay in the event log, which is their record.

Each iterate event keeps its ``<a id="evt-...">`` anchor, emitted ONCE (the first FR block
that shows it, in requirement order), so a link such as the ``Last verified`` cell or the
Test Evidence report's source column still resolves. :func:`shown_event_ids` is the single
answer to "does the RTM carry an anchor for this event?" - the Test Evidence report asks
it so it never links to an event this page folded away.
"""

from __future__ import annotations

import html

from scripts.lib._rtm_capability_view import fr_title
from scripts.lib._rtm_links import commit_cell, resolve_repo_url, timeline_order, utc_date
from scripts.lib._rtm_reconciliation_render import _evt_anchor_ref
from scripts.lib._rtm_status import latest_tested_event
from scripts.lib.event_display import event_display_name

PER_FR = 10


def _by_fr(data) -> dict[str, list]:
    events: dict[str, list] = {}
    for we in timeline_order(data.work_events):          # newest first
        for fr_id in we.affected_frs:
            events.setdefault(fr_id, []).append(we)
    return events


def _newest(events: list) -> list:
    """The newest :data:`PER_FR` events, plus the event the ``Last verified`` cell points at.

    That one is pinned even when ten newer events that ran no tests push it out, so the
    status line never cites a row the folded history no longer carries."""
    keep = events[:PER_FR]
    tested = [e for e in events if e.tests_total and e.tests_total > 0]
    pinned = latest_tested_event(tested) if tested else None
    return keep + [pinned] if pinned is not None and pinned not in keep else keep


def _shown(data) -> list[tuple[object, list]]:
    """``[(requirement, its newest events)]`` for requirements with any events."""
    by_fr = _by_fr(data)
    return [(r, _newest(by_fr[r.id])) for r in data.requirements if by_fr.get(r.id)]


def shown_event_ids(data) -> frozenset[str]:
    """Ids of the canonical iterate events that have an anchor in the rendered timeline."""
    return frozenset(
        we.id for _, events in _shown(data) for we in events
        if we.source != "build" and _evt_anchor_ref(we.id)
    )


def timeline_section(data) -> list[str]:
    """``## Verification Timeline`` - a folded block per requirement; ``[]`` without events."""
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (rtm_generator)
    from event_classification import normalize_intent  # noqa: PLC0415

    blocks = _shown(data)
    if not blocks:
        return []
    repo_url = resolve_repo_url(data.project_root)
    by_fr = _by_fr(data)
    lines = [
        "## Verification Timeline",
        "",
        f"Per requirement, the {PER_FR} most recent work events that touched it (plus the run its Last verified date points at, listed last); the event log keeps the rest.",
        "",
    ]
    anchored: set[str] = set()
    for req, events in blocks:
        total = len(by_fr[req.id])
        more = f" (showing {len(events)} of {total})" if total > len(events) else ""
        lines += [
            "<details>",
            f"<summary>{req.id} {html.escape(fr_title(req))} — {total} event{'s' if total != 1 else ''}{more}</summary>",
            "",
            "| Event | Source | Type | Tests | Commit | Date |",
            "|-------|--------|------|-------|--------|------|",
        ]
        for we in events:
            name = we.section if we.source == "build" else event_display_name(we)
            anchor = ""
            if we.source != "build" and _evt_anchor_ref(we.id) and we.id not in anchored:
                anchored.add(we.id)
                anchor = f'<a id="{we.id}"></a>'
            kind = "section" if we.source == "build" else normalize_intent(we.intent)
            tests = f"{we.tests_passed}/{we.tests_total}" if we.tests_total > 0 else "—"
            lines.append(
                f"| {anchor}{escape_cell(name)} | {escape_cell(we.source)} | {escape_cell(kind)} "
                f"| {escape_cell(tests)} | {escape_cell(commit_cell(we.commit, repo_url))} "
                f"| {escape_cell(utc_date(we.timestamp))} |"
            )
        lines += ["", "</details>", ""]
    return lines


__all__ = ["PER_FR", "shown_event_ids", "timeline_section"]
