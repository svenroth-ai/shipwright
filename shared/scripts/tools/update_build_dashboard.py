#!/usr/bin/env python3
"""Generate .shipwright/agent_docs/build_dashboard.md from pipeline state and event log.

Covers all pipeline phases (project through deploy), not just build.
Called by individual phase SKILLs at completion and by the Stop hook with status=paused.
"""
import argparse, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.config import collect_all_build_sections, read_config, read_events
from lib.events_log import latest_event_dt
from lib.events_read import sorted_by_ts
from lib.handoff_phase_status import FAILED_STATUSES, FINISHED_STATUSES, INTERRUPTED_STATUSES, status_of
from event_classification import normalize_intent
from markdown_table import escape_cell
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[1] / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p); from tests_block import skip_suffix  # shared skip-vs-fail SSOT


def _cell_or_dash(value: str | None) -> str:
    """Render a table-cell value, substituting the em-dash placeholder only
    when `value` is explicitly `None` — never on an empty string.

    An empty string is a real, common value for several `work_completed`
    fields (e.g. `commit` before F6 lands — the majority of this repo's own
    events) and must keep rendering as an empty cell, exactly as when the
    key is present with a normal value. Only a `null` in the source JSON
    (missing key or explicit `None`) gets the placeholder. Using truthiness
    (`value or "—"`) here silently reformats every empty-but-legitimate row
    — see iterate-2026-08-23-dashboard-null-commit.
    """
    return "—" if value is None else value


def _deterministic_now(project_root: Path) -> str:
    """Banner timestamp derived from events.jsonl, not wall-clock.

    See iterate-2026-05-22-deterministic-render-timestamps — using
    `datetime.now()` caused the rendered dashboard to drift on every
    Stop hook even when the underlying data was unchanged.
    """
    dt = latest_event_dt(project_root)
    if dt is None:
        return "(no events)"
    return dt.strftime("%Y-%m-%d %H:%M UTC")


STEP_LABELS = {
    1: "Read spec", 2: "Install deps", 3: "Write tests (red)",
    4: "Implement (green)", 5: "Refactor", 6: "Code review",
    7: "Apply fixes", 8: "Commit", 9: "Decision log",
    10: "Update state", 11: "Handoff check", 12: "Complete",
}

PIPELINE_PHASES = ["project", "design", "plan", "build", "test", "changelog", "compliance", "deploy"]


def _dashboard_header(now: str, sid: str, run_id: str | None) -> str:
    """The `> Updated: ... | Session: ...` banner line.

    When an iterate run_id is supplied (finalize_iterate F5b) it is
    appended as `| Run: {run_id}`. F5b renders the dashboard BEFORE the
    F6 commit + F7 event, so the new commit SHA cannot be in it — the
    run_id is the deterministic marker the finalization verifier
    (check_build_dashboard_has_run_id) keys on. Other callers (Stop hook,
    non-iterate phases) pass run_id=None and the line is unchanged.
    """
    line = f"> Updated: {now} | Session: {sid}"
    if run_id:
        line += f" | Run: {run_id}"
    return line


def format_status(section: dict, current_section: str | None, current_step: int | None, detail: str | None) -> str:
    """Format a section's status for the dashboard table."""
    name, status = section.get("name", "?"), section.get("status", "pending")
    if name == current_section and current_step:
        label = STEP_LABELS.get(current_step, f"step {current_step}")
        return f"**step {current_step}/12 — {label}**"
    return {"complete": "complete", "in_progress": "in_progress",
            "paused": "paused", "failed": "FAILED"}.get(status, "pending")


_SPLIT_ELIGIBLE_PHASES = frozenset({"plan", "build"})


def _phase_tasks_status(phase: str, run_config: dict) -> str | None:
    """Aggregate status of *phase* from ``phase_tasks[]``, or ``None`` if there
    is no CONFIDENT phase_tasks evidence for it: no ``phase_tasks[]`` at all (a
    config that has never been driven by the orchestrator), the phase has not
    been planned yet, or every matching entry is neither finished nor active
    (e.g. still ``backlog``/``awaiting_launch``, or a malformed/non-string
    status). ``None`` tells the caller to fall through (here: render
    "pending") rather than assert a status this reader is not confident of.

    A phase can hold MULTIPLE entries when it is split (``plan``/``build``
    under ``splits_frozen``): it counts as ``complete`` only once every one of
    them is ``done``/``skipped``, and as ``in_progress`` if any of them is
    live or dead, so a partly-finished phase never reads as fully banked.

    For ``plan``/``build`` specifically, "every MATCHING entry finished" is
    not enough on its own: ``phase_state_machine.next_phase_task`` plans only
    ONE split ahead (build/A done → plans plan/B, not build/B — see
    ``plugins/shipwright-run/scripts/lib/phase_state_machine.py``), so mid-way
    through a multi-split run ``phase_tasks[]`` can legitimately hold only
    split A's `build` entry, all finished, while split B's build has not even
    started. Reading that as "build complete" would flip
    ``generate_dashboard``'s Build Summary/Build Sections choice to the
    all-splits-done view while split B is still ahead — doubt review, campaign
    p4-04-retire-write-once-steps sub-iterate s3. When ``splits_frozen`` names
    more splits than this phase has entries for, the phase reads
    ``in_progress`` (genuinely ongoing across splits), never ``complete``.

    Mirrors ``plugins/shipwright-compliance/scripts/lib/mermaid.py``'s
    ``_phase_tasks_status`` (campaign p4-04-retire-write-once-steps,
    sub-iterate s1 established the pattern; s3 ports it here) — that reader
    renders only a tri-state DISPLAY label, not a layout decision, so it does
    not carry this same split-coverage risk and is out of scope here.
    """
    tasks = run_config.get("phase_tasks")
    if not isinstance(tasks, list):
        return None
    matching = [t for t in tasks if isinstance(t, dict) and t.get("phase") == phase]
    if not matching:
        return None
    statuses = [status_of(t) for t in matching]
    if all(s in FINISHED_STATUSES for s in statuses):
        if phase in _SPLIT_ELIGIBLE_PHASES:
            splits_frozen = run_config.get("splits_frozen")
            if isinstance(splits_frozen, list) and splits_frozen:
                seen_splits = {
                    t.get("splitId") for t in matching if isinstance(t.get("splitId"), str)
                }
                if not set(splits_frozen).issubset(seen_splits):
                    return "in_progress"
        return "complete"
    if any(s in (FAILED_STATUSES | INTERRUPTED_STATUSES) for s in statuses):
        return "in_progress"
    return None


def _pipeline_status(run_config: dict, total_sections: int, completed_sections: int) -> str:
    """Format pipeline phase for the status column.

    Authority for progress is ``phase_tasks[]`` (v2) — NOT the write-once
    ``current_step``/``completed_steps`` fields, which ``config_factory``
    stamps once at run creation and the v2 lifecycle never advances
    (campaign p4-04-retire-write-once-steps, sub-iterate s3; mirrors
    mermaid.py's ``_get_phase_status``, sub-iterate s1). Those two fields may
    still be present on the config; this reader no longer consults them —
    including the old ``in_split_loop`` special-case that forced downstream
    phases to "pending" during a plan/build split cycle: that workaround
    existed only because ``completed_steps`` is write-once and could keep
    claiming e.g. "test" complete from an earlier pass while a later split
    looped back through plan/build. A phase with no matching ``phase_tasks[]``
    entries yet for the CURRENT split already reads "pending" here (no
    confident signal), so the same staleness cannot occur.
    """
    def phase_status(phase: str) -> str:
        status = _phase_tasks_status(phase, run_config)
        if status == "complete":
            return "complete"
        if status == "in_progress":
            if phase == "build" and total_sections > 0:
                return f"**{completed_sections}/{total_sections} sections**"
            return "**in progress**"
        return "pending"
    return phase_status


def generate_pipeline_table(run_config: dict, total_sections: int, completed_sections: int) -> list[str]:
    """Generate the pipeline status table."""
    display_pipeline = list(PIPELINE_PHASES)
    for step in run_config.get("pipeline", []):
        if step not in display_pipeline:
            idx = display_pipeline.index("test") + 1 if step == "security" else len(display_pipeline)
            display_pipeline.insert(idx, step)
    pipeline = display_pipeline
    get_status = _pipeline_status(run_config, total_sections, completed_sections)
    lines = ["## Pipeline", "", "| Phase | Status |", "|-------|--------|"]
    for phase in pipeline:
        lines.append(f"| {phase.capitalize()} | {get_status(phase)} |")
    lines.append("")
    if run_config.get("status") == "needs_validation":
        for issue in run_config.get("validation_issues", []):
            lines.append(f"> **NEEDS DECISION — {issue.get('step', '?')}:** {issue.get('message', '')}")
        lines.append("")
    for note in run_config.get("validation_notes", []):
        lines.append(f"> **NOTE — {note.get('step', '?')}:** {note.get('message', '')}")
    if run_config.get("validation_notes"):
        lines.append("")
    return lines


def _generate_build_summary(all_sections: list[dict], completed_splits: list[str], total_splits: int) -> list[str]:
    """Generate a split summary table when all splits are done."""
    splits: dict[str, list[dict]] = {}
    for sec in all_sections:
        splits.setdefault(sec.get("split", "default"), []).append(sec)
    total_done = sum(1 for s in all_sections if s.get("status") == "complete")
    lines = [f"## Build Summary ({total_done}/{len(all_sections)} sections across {total_splits} splits)",
             "", "| Split | Sections | Unit Tests | Status |", "|-------|----------|-----------|--------|"]
    for split_name, secs in splits.items():
        sec_done = sum(1 for s in secs if s.get("status") == "complete")
        tp, tt = sum(s.get("tests_passed", 0) for s in secs), sum(s.get("tests_total", 0) for s in secs)
        test_str = f"{tp}/{tt}" if tt > 0 else "\u2014"
        lines.append(
            f"| {escape_cell(split_name)} | {sec_done}/{len(secs)} | {escape_cell(test_str)} "
            f"| {'complete' if sec_done == len(secs) else 'in_progress'} |"
        )
    lines.append("")
    return lines


def _results_doc(project_root: Path) -> dict | None:
    try: return json.loads(_sp.path("test_results", project_root).read_text(encoding="utf-8"))
    except _sp.LayoutError as exc: exc.say("dashboard")  # two copies: no table, said aloud (R1e-2)
    except (FileNotFoundError, json.JSONDecodeError): pass


def _generate_test_results(project_root: Path) -> list[str]:
    """Generate test results table from shipwright_test_results.json."""
    if (data := _results_doc(project_root)) is None: return []
    lines = ["## Test Results", "", "| Layer | Passed | Total | Status |", "|-------|--------|-------|--------|"]
    for key, label in [("unit", "Unit"), ("integration", "Integration"), ("pgtap", "pgTAP"), ("smoke", "Smoke"), ("e2e", "E2E"), ("consistency", "Consistency"), ("design_fidelity", "Design Fidelity")]:
        layer = data.get(key, {})
        if layer.get("status") == "skip" or layer.get("skipped") is True:
            lines.append(f"| {label} | \u2014 | \u2014 | SKIP |")
        elif "passed" in layer and "total" in layer:
            p, t = layer["passed"], layer["total"]
            if t == 0: st = "SKIP"
            elif p == t: st = "PASS"
            elif label in ("E2E", "Consistency"): st = "WARNING"
            else: st = "FAIL"
            lines.append(f"| {label} | {p} | {t} | {st} |")
        else:
            lines.append(f"| {label} | \u2014 | \u2014 | SKIP |")
    lines.append("")
    return lines


def generate_dashboard(
    project_root: Path, phase: str | None = None, section: str | None = None,
    step: int | None = None, detail: str | None = None,
    status: str | None = None, session_id: str | None = None,
    run_id: str | None = None,
) -> str:
    """Generate dashboard markdown content. Uses events if available.

    ``run_id`` (optional) is embedded in the header by iterate finalization
    (F5b) so the finalization verifier has a deterministic marker.
    """
    # Try event-based generation first
    event_dashboard = _generate_from_events(
        project_root, session_id, section, step, detail, run_id
    )
    if event_dashboard is not None:
        return event_dashboard

    # Legacy: config-based generation
    run_config = read_config("run", project_root)
    build_info = collect_all_build_sections(project_root)
    sections = build_info["current"]
    total, completed = len(sections), sum(1 for s in sections if s.get("status") == "complete")
    all_sections = build_info["all"]
    total_all = len(all_sections)
    completed_all = sum(1 for s in all_sections if s.get("status") == "complete")
    current_split = build_info["current_split"]
    completed_splits, total_splits = build_info["completed_splits"], build_info["total_splits"]
    now = _deterministic_now(project_root)
    sid = session_id or os.environ.get("SHIPWRIGHT_SESSION_ID", "unknown")
    # phase_tasks[] is authority here too (see _pipeline_status docstring) —
    # NOT completed_steps, which config_factory stamps once at run creation.
    build_phase_complete = bool(run_config) and _phase_tasks_status("build", run_config) == "complete"
    test_phase_complete = bool(run_config) and _phase_tasks_status("test", run_config) == "complete"

    lines = ["# Shipwright Build Dashboard", _dashboard_header(now, sid, run_id), ""]
    if run_config:
        lines.extend(generate_pipeline_table(run_config, total_all, completed_all))
    if phase and detail:
        lines.append(f"> **Last update ({phase}):** {detail}")
        lines.append("")

    # Build Summary (all splits done) vs Section table (in progress)
    if build_phase_complete and total_splits > 1:
        lines.extend(_generate_build_summary(all_sections, completed_splits, total_splits))
    else:
        split_label = ""
        if current_split:
            splits_done = len(completed_splits)
            if total > 0 and completed == total:
                splits_done += 1
            split_label = f" — Split: {current_split} ({splits_done}/{total_splits} splits)"
        if total > 0:
            lines.append(f"## Build Sections ({completed}/{total} complete){split_label}")
        elif completed_splits and current_split and current_split not in completed_splits:
            lines.append(f"## Build Sections{split_label}")
            lines.append("")
            lines.append(f"Split **{current_split}** — awaiting `/shipwright-plan`. "
                          f"Previous splits: {', '.join(completed_splits)} (archived).")
        elif sections is not None and run_config:
            lines.append(f"## Build Sections{split_label}")
        lines.append("")
        if sections:
            lines.append("| # | Section | Status | Commit |")
            lines.append("|---|---------|--------|--------|")
            for i, sec in enumerate(sections, 1):
                lines.append(
                    f"| {i} | {escape_cell(sec.get('name', '?'))} "
                    f"| {escape_cell(format_status(sec, section, step, detail))} "
                    f"| {escape_cell(sec.get('commit', '--'))} |"
                )
            lines.append("")

    if test_phase_complete:
        lines.extend(_generate_test_results(project_root))

    if section:
        lines.append("## Current Activity")
        activity = f"Section: {section}"
        if step:
            activity += f" — {STEP_LABELS.get(step, f'step {step}')}"
        if detail:
            activity += f" ({detail})"
        lines.append(activity)
        lines.append("")

    # Resume / status info
    next_section = next((s.get("name") for s in sections if s.get("status") != "complete"), None)
    split_done = total > 0 and completed == total
    all_done = split_done and (len(completed_splits) + 1 >= total_splits if total_splits > 0 else True)

    if status == "paused" or (completed < total and total > 0 and not section):
        lines.append("## Resume Info")
        lines.append(f"Next: `/shipwright-run` (auto-resumes from {next_section})" if next_section else "Next: `/shipwright-run`")
        lines.append("")
    elif split_done and all_done:
        lines.append("## Status")
        lines.append("All sections complete. Ready for `/shipwright-test`.")
        lines.append("")
    elif split_done and not all_done:
        lines.append("## Status")
        lines.append(f"Split {current_split} complete. Next: `/shipwright-run` to start next split.")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Event-based dashboard generation
# ---------------------------------------------------------------------------


def _read_iterate_test_results(project_root: Path) -> dict | None:
    """Read iterate_latest from shipwright_test_results.json."""
    return data.get("iterate_latest") if (data := _results_doc(project_root)) is not None else None


def _single_line_cell(text: str) -> str:
    """Collapse internal whitespace/newlines to spaces, trim the ends,
    then Markdown-escape `\\`/`|` via the shared `escape_cell` helper.

    Test Status renders as one `" | ".join(parts)` line; an embedded
    newline in a string-shaped layer would otherwise split it, and an
    embedded `|` would otherwise look like an extra field — the same
    WebUI-originated pipe-character failure mode `escape_cell`'s own
    docstring documents for the Recent Changes table.
    """
    return escape_cell(" ".join(text.split()))


def _layer_display(label: str, layer: dict | str | None) -> str | None:
    """Render one Test Status layer, tolerating either documented shape.

    This monorepo's own F5 always writes the structured mapping
    `{"status": ..., "passed": N, "total": N}` (see F5.md). An adopted
    repo's historical F5 evidence (predating that contract) may instead
    carry the same key as a pre-rendered human-readable string — rendered
    here as-is (whitespace-normalized, Markdown-escaped) since it is
    already meant for display (trg-cb7d4938). Any other shape (`None`,
    a number, ...) is silently omitted, same as an absent key.
    """
    if isinstance(layer, dict):
        total = layer.get("total", 0)
        return f"{label}: {layer.get('passed', 0)}/{total}" if total > 0 else None
    if isinstance(layer, str):
        text = _single_line_cell(layer)
        return f"{label}: {text}" if text else None
    return None


def _smoke_display(layer: dict | str | None) -> str | None:
    """Render the Smoke layer, tolerating either documented shape (see _layer_display)."""
    if isinstance(layer, dict):
        status = layer.get("status")
        return f"Smoke: {status}" if status else None
    return _layer_display("Smoke", layer)


def _test_status_from_iterate(project_root: Path, latest_event: dict) -> list[str]:
    """Build Test Status parts from iterate data.

    Prefers layered data from shipwright_test_results.json (iterate_latest).
    Falls back to flat tests dict from the work_completed event.
    """
    layered = _read_iterate_test_results(project_root)
    if layered:
        date_raw = layered.get("date")
        date = date_raw if date_raw is not None else (latest_event.get("ts") or "")[:10]
        parts = [f"Last run: {date}"]
        for label, key in (("Unit", "unit"), ("Integration", "integration"), ("pgTAP", "pgtap"), ("E2E", "e2e")):
            text = _layer_display(label, layered.get(key, {}))
            if text:
                parts.append(text)
        smoke_text = _smoke_display(layered.get("smoke", {}))
        if smoke_text:
            parts.append(smoke_text)
        parts.append("(iterate)")
        return parts

    # Flat fallback from event's tests dict
    tests = latest_event.get("tests") or {}
    if tests.get("total", 0) > 0:
        parts = [f"Last run: {(latest_event.get('ts') or '')[:10]}"]
        parts.append(f"Tests: {tests.get('passed', 0)}/{tests.get('total', 0)}{skip_suffix(tests)}")
        if tests.get("e2e_run"):
            parts.append("(incl. E2E)")
        parts.append("(iterate)")
        return parts

    return []


# ---------------------------------------------------------------------------

def _generate_from_events(project_root: Path, session_id: str | None = None,
                          section: str | None = None, step: int | None = None,
                          detail: str | None = None,
                          run_id: str | None = None) -> str | None:
    """Generate dashboard from event log. Returns None if no events exist."""
    events = read_events(project_root)
    if not events:
        return None

    now = _deterministic_now(project_root)
    sid = session_id or os.environ.get("SHIPWRIGHT_SESSION_ID", "unknown")
    work_events = [e for e in events if e.get("type") == "work_completed"]
    build_events = sorted_by_ts(e for e in work_events if e.get("source") == "build")
    iterate_events = sorted_by_ts(e for e in work_events if e.get("source") == "iterate")
    phase_events = [e for e in events if e.get("type") == "phase_completed"]
    test_runs = sorted_by_ts(e for e in events if e.get("type") == "test_run")

    lines = ["# Project Activity Dashboard", _dashboard_header(now, sid, run_id), ""]

    # --- Recent Changes (iterate events, newest first) ---
    if iterate_events:
        lines.extend([
            f"## Recent Changes ({len(iterate_events)} iterations)",
            "",
            "| Type | Description | Tests | Commit | FRs | Date |",
            "|------|-------------|-------|--------|-----|------|",
        ])
        for we in reversed(iterate_events):
            # Normalize the Type token: a handful of historical events leaked a
            # free-text description into `intent`; adopted repos seed it from git
            # conventional-commit types. See shared/scripts/event_classification.
            intent = normalize_intent(we.get("intent"))
            desc = _cell_or_dash(we.get("description"))
            tests = we.get("tests") or {}
            new_str = f"+{tests.get('new', 0)} new, " if tests.get("new") else ""
            tests_cell = f"{new_str}{tests.get('passed', 0)}/{tests.get('total', 0)}{skip_suffix(tests)}"
            commit = _cell_or_dash(we.get("commit"))[:7]
            # FRs column: prefer affected_frs; fall back to change_type tag
            # (docs/tooling/compliance/infra) so non-FR iterates show their
            # classification instead of an empty cell. See Iterate C.1.
            affected = we.get("affected_frs") or []
            if affected:
                frs = ", ".join(affected[:3])
            elif we.get("change_type"):
                frs = we["change_type"]
            else:
                frs = ""
            date = (we.get("ts") or "")[:10]
            lines.append(
                f"| {escape_cell(intent)} | {escape_cell(desc)} | {escape_cell(tests_cell)} "
                f"| {escape_cell(commit)} | {escape_cell(frs)} | {escape_cell(date)} |"
            )
        lines.append("")

    # --- Test Status ---
    # Pick freshest source: test_run event vs iterate work_completed
    latest_test_ts = (test_runs[-1].get("ts") or "") if test_runs else ""
    latest_iter_ts = (iterate_events[-1].get("ts") or "") if iterate_events else ""
    use_iterate = bool(iterate_events) and latest_iter_ts > latest_test_ts

    if use_iterate:
        parts = _test_status_from_iterate(project_root, iterate_events[-1])
        if parts:
            lines.extend(["## Test Status", " | ".join(parts), ""])
    elif test_runs:
        latest = test_runs[-1]
        layers = latest.get("layers") or {}
        unit = layers.get("unit") or {}
        e2e = layers.get("e2e") or {}
        smoke = layers.get("smoke") or {}
        parts = [f"Last run: {(latest.get('ts') or '')[:10]}"]
        if unit:
            parts.append(f"Unit: {unit.get('passed', 0)}/{unit.get('total', 0)}")
        if e2e:
            skipped = e2e.get("total", 0) - e2e.get("passed", 0)
            e2e_str = f"E2E: {e2e.get('passed', 0)}/{e2e.get('total', 0)}"
            if skipped:
                e2e_str += f" ({skipped} skipped)"
            parts.append(e2e_str)
        if smoke:
            parts.append(f"Smoke: {smoke.get('status', '—')}")
        lines.extend(["## Test Status", " | ".join(parts), ""])

    # --- Pipeline ---
    if phase_events:
        completed_phases = {e["phase"] for e in phase_events}
        lines.extend(["## Pipeline", "", "| Phase | Status | Completed |", "|-------|--------|-----------|"])
        for phase in PIPELINE_PHASES:
            if phase in completed_phases:
                # LATEST end across the phase's splits (a multi-split phase records
                # one phase_completed per split; the last bounds the phase span) —
                # not the first (iterate-2026-07-11-phase-completed-per-split).
                phase_tss = [e.get("ts") or "" for e in phase_events if e["phase"] == phase]
                ts = max(phase_tss)[:10] if phase_tss else "—"
                lines.append(f"| {phase} | complete | {ts} |")
            else:
                lines.append(f"| {phase} | — | — |")
        lines.append("")

    # --- Build History ---
    if build_events:
        splits_seen: dict[str, list[dict]] = {}
        for we in build_events:
            splits_seen.setdefault(we.get("split") or "default", []).append(we)

        # Merge in completed sections from build config that may be missing from events
        # (defends against event deduplication bugs or skipped record_event calls)
        build_info = collect_all_build_sections(project_root)
        for sec in build_info["all"]:
            if sec.get("status") == "complete":
                split = sec.get("split") or "default"
                if not any(e.get("section") == sec["name"] for e in splits_seen.get(split, [])):
                    splits_seen.setdefault(split, []).append({
                        "section": sec["name"], "commit": sec.get("commit"),
                        "split": split,
                        "tests": {"passed": sec.get("tests_passed", 0), "total": sec.get("tests_total", 0)},
                        "review": {"type": sec.get("review_type", "self")},
                        "affected_frs": [],
                    })

        total_entries = sum(len(secs) for secs in splits_seen.values())
        lines.append(f"## Build History ({total_entries} events)")
        lines.append("")

        for split_name, secs in splits_seen.items():
            first_date = (secs[0].get("ts") or "")[:10] if secs else ""
            lines.extend([
                f"### {split_name} ({len(secs)} sections, {first_date})",
                "",
                "| Section | Tests | Review | Commit | FRs |",
                "|---------|-------|--------|--------|-----|",
            ])
            for we in secs:
                tests = we.get("tests") or {}
                tests_cell = f"{tests.get('passed', 0)}/{tests.get('total', 0)}{skip_suffix(tests)}" if tests.get("total") else "—"
                review = we.get("review") or {}
                review_cell = _cell_or_dash(review.get("type")).replace("-review", "")
                commit = _cell_or_dash(we.get("commit"))[:7]
                frs = ", ".join((we.get("affected_frs") or [])[:3])
                lines.append(
                    f"| {escape_cell(_cell_or_dash(we.get('section')))} | {escape_cell(tests_cell)} "
                    f"| {escape_cell(review_cell)} | {escape_cell(commit)} | {escape_cell(frs)} |"
                )
            lines.append("")

    # --- Current Activity ---
    if section:
        lines.append("## Current Activity")
        activity = f"Section: {section}"
        if step:
            activity += f" — {STEP_LABELS.get(step, f'step {step}')}"
        if detail:
            activity += f" ({detail})"
        lines.append(activity)
        lines.append("")

    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description="Update build dashboard")
    p.add_argument("--project-root", required=True)
    p.add_argument("--phase")
    p.add_argument("--section")
    p.add_argument("--step", type=int, choices=range(1, 13))
    p.add_argument("--detail")
    p.add_argument("--status", choices=["in_progress", "complete", "paused", "failed"])
    p.add_argument("--session-id")
    p.add_argument("--run-id", help="Iterate run id — embedded in the dashboard header (F5b)")
    a = p.parse_args()
    project_root = Path(a.project_root).resolve()
    content = generate_dashboard(project_root, phase=a.phase, section=a.section,
                                 step=a.step, detail=a.detail, status=a.status,
                                 session_id=a.session_id, run_id=a.run_id)
    agent_docs = project_root / ".shipwright" / "agent_docs"
    agent_docs.mkdir(parents=True, exist_ok=True)
    (agent_docs / "build_dashboard.md").write_text(content, encoding="utf-8")
    print(json.dumps({"success": True, "dashboard": str(agent_docs / "build_dashboard.md")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
