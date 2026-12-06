"""Rendering for "when did the cross-check last run?".

Two shapes, one fact (:mod:`scripts.lib.audit_disclosure` owns the fact):

- :func:`format_note` — the one-line suffix on every evidence document's
  ``Generated:`` header, so a reader who opens one document in isolation can
  weigh it without hunting for the dashboard.
- :func:`render_consistency_audit` — the dashboard's full section (AR-03).

Both are pure functions of *(durable record, reference date)* — no wall-clock, no
gitignored transient. Regenerating a document therefore only changes it when the
event log or the audit record changed, which is the property the tracked-doc
staleness check depends on. Note the record IS a render input: running the audit
between two regens legitimately changes the documents. That is the feature.

Four states, kept distinct because collapsing them would produce exactly the
false confidence this exists to remove:

===============  ==========================================================
never run        no audit has ever been recorded
unknown          a record exists but is unreadable — *not* "never run"
partial only     runs happened, but the whole project was never checked
checked          the last whole-project cross-check, with its age
===============  ==========================================================
"""

from __future__ import annotations

import sys as _sys
from datetime import date, datetime, timezone
from pathlib import Path

# RELATIVE, deliberately (ADR-045). ``collect_all`` reaches this module as
# ``lib._audit_disclosure_render`` when a caller puts ``…/scripts`` on sys.path —
# the traceability/FR-table tooling does exactly that — and under that package
# root an absolute ``scripts.lib.…`` import does not resolve.
from .audit_disclosure import (
    ABSENT,
    VALID,
    AuditFreshness,
    AuditRecord,
    load_audit_freshness,
)

# The release audit's own record lives in shared/ (the release tools write it, this renders it): same import
# pattern as audit_disclosure.py. The release tools load the same file as `lib.release_audit_record`: compare by value only.
_SHARED_LIB = str(Path(__file__).resolve().parents[4] / "shared" / "scripts" / "lib")
_added = _SHARED_LIB not in _sys.path
if _added:
    _sys.path.append(_SHARED_LIB)
import release_audit_record as _rar  # noqa: E402
if _added:
    _sys.path.remove(_SHARED_LIB)

_LEAD = "Consistency-audit: "
_NEVER = "never run"
_UNKNOWN = "last-run record unreadable (status unknown)"
_ON_DEMAND = (
    "_On demand by design: the audit has no schedule and no CI trigger, so it "
    "never runs on its own"
)


def _day(ran_at: str) -> str:
    """The UTC calendar day of ``ran_at`` (a ``+02:00`` stamp is shifted)."""
    try:
        when = datetime.fromisoformat(ran_at)
    except ValueError:
        return ran_at[:10]
    if when.tzinfo:
        when = when.astimezone(timezone.utc)
    return when.date().isoformat()


def _age_phrase(ran_at: str, as_of: str) -> str:
    """How long before ``as_of`` the run happened; ``""`` when undeterminable.

    Clamped at zero: ``as_of`` is the event-pinned render reference, which can
    legitimately trail a just-completed audit, and a negative age would read as
    nonsense ("checked in 2 days").
    """
    try:
        ran = date.fromisoformat(_day(ran_at))
        ref = date.fromisoformat((as_of or "")[:10])
    except (ValueError, TypeError):
        return ""
    days = (ref - ran).days
    if days <= 0:
        return "same day"
    return "1 day earlier" if days == 1 else f"{days} days earlier"


def _when(record: AuditRecord, as_of: str) -> str:
    age = _age_phrase(record.ran_at, as_of)
    return f"{_day(record.ran_at)}{f' ({age})' if age else ''}"


def _verdict(record: AuditRecord) -> str:
    return "FAIL" if record.verdict == "fail" else "PASS"


def _groups(record: AuditRecord) -> str:
    return f"groups {record.scope}" if record.scope else "scope unspecified"


def format_note(freshness: AuditFreshness, *, as_of: str, release: tuple[str, dict | None] = (_rar.ABSENT, None)) -> str:
    """The third provenance line of every evidence document.

    Terse by design — it sits beside ``Generated:`` and ``Source-State:``, and the
    dashboard's Consistency Audit section carries the long form. Always non-empty
    and always single-line: silence is the state this exists to abolish, and a
    newline would break the header block it rides in. A partial run never
    displaces the last full cross-check — it is reported alongside it.

    ``release`` is the release audit's record (``(status, record)``, see
    :func:`release_audit_record.load`). It leads when present, and the on-demand
    runs follow as a second clause; with no release record the line is unchanged.
    """
    first = _release_clause(release)
    if first:
        rest = _on_demand_clause(freshness, as_of)
        return f"{_LEAD}{first}" + (f"; on demand: {rest}" if rest else "")
    return f"{_LEAD}{_on_demand_clause(freshness, as_of, never=True)}"


def _release_clause(release: tuple[str, dict | None]) -> str:
    status, record = release
    if status == _rar.INVALID:
        return "release audit record unreadable (status unknown)"
    return _rar.line(record) if status == _rar.VALID and record else ""


def _on_demand_clause(freshness: AuditFreshness, as_of: str, *, never: bool = False) -> str:
    """The on-demand part of the note; ``""`` when there is none and the caller does not ask for "never run"."""
    if freshness.status != VALID or freshness.latest is None:
        if not never and freshness.status == ABSENT:
            return ""
        return _NEVER if freshness.status == ABSENT else _UNKNOWN

    latest, full = freshness.latest, freshness.latest_full
    if latest.is_full:
        return f"last run {_when(latest, as_of)} — {_verdict(latest)}"
    if full is None:
        return (
            f"never fully run; latest {_when(latest, as_of)} "
            f"partial ({_groups(latest)})"
        )
    return (
        f"last full run {_when(full, as_of)} — {_verdict(full)}; "
        f"latest {_day(latest.ran_at)} partial ({_groups(latest)})"
    )


def freshness_note(project_root: Path, *, as_of: str) -> str:
    """:func:`format_note` over the project's durable record."""
    return format_note(load_audit_freshness(project_root), as_of=as_of, release=_rar.load(project_root))


def _checks_sentence(record: AuditRecord) -> str:
    checks = record.checks
    total = checks.get("total") if isinstance(checks, dict) else None
    if not isinstance(total, int) or total <= 0:
        return ""
    return (
        f" · {total} checks — {checks.get('pass', 0)} pass, "
        f"{checks.get('fail', 0)} fail, {checks.get('skip', 0)} skip."
    )


def _headline(freshness: AuditFreshness, as_of: str) -> list[str]:
    latest, full = freshness.latest, freshness.latest_full
    if latest is not None and latest.is_full:
        return [
            f"**Last run {_when(latest, as_of)}: {_verdict(latest)}**"
            f"{_checks_sentence(latest)}",
        ]
    if full is None:
        return [
            "**Never fully run — no cross-check has covered the whole project.**",
            "",
            f"The latest run ({_when(latest, as_of)}) checked only "
            f"{_groups(latest)}: {_verdict(latest)}{_checks_sentence(latest)}",
        ]
    return [
        f"**Last full run {_when(full, as_of)}: {_verdict(full)}**"
        f"{_checks_sentence(full)}",
        "",
        f"Since then the only run was a partial one ({_when(latest, as_of)}, "
        f"{_groups(latest)}: {_verdict(latest)}), which does not re-check the "
        "rest of the project.",
    ]


def _release_first(lines: list[str], release_line: str, freshness: AuditFreshness, as_of: str) -> list[str]:
    """The section when the release audit has a record: it leads, the on-demand runs are a second block."""
    lines.extend([f"**{release_line[0].upper()}{release_line[1:]}**", ""])
    rest = _on_demand_clause(freshness, as_of)
    if rest:
        lines.extend([f"On-demand runs: {rest}.", ""])
    lines.extend([
        "_On-demand runs have no schedule and no CI trigger; the release runs its own audit (above)._",
        "",
    ])
    return lines


def render_consistency_audit(project_root: Path, *, as_of: str) -> list[str]:
    """The dashboard's Consistency Audit section (AR-03).

    Rendered from the tracked record ONLY — never from the gitignored
    ``audit-report.*`` files, which are local and not tied to the branch — so the
    tracked dashboard reads identically on every machine.
    """
    lines = ["## 🔎 Consistency Audit", ""]
    freshness = load_audit_freshness(project_root)
    release = _release_clause(_rar.load(project_root))
    if release:
        return _release_first(lines, release, freshness, as_of)

    if freshness.status != VALID or freshness.latest is None:
        if freshness.status == ABSENT:
            head = (
                "**Never run — nothing has cross-checked this evidence against "
                "the project's actual state.**"
            )
            tail = f"{_ON_DEMAND} — invoke `/shipwright-compliance` to establish a first reading._"
        else:
            head = (
                "**Unknown — the last-run record is unreadable, so whether this "
                "evidence was ever cross-checked cannot be established.**"
            )
            tail = (
                f"{_ON_DEMAND}. Re-run `/shipwright-compliance` to replace the "
                "damaged record with a real reading._"
            )
        lines.extend([head, "", tail, ""])
        return lines

    lines.extend(_headline(freshness, as_of))
    lines.extend([
        "",
        f"{_ON_DEMAND}, so this date is how far back the last cross-check "
        "reaches — anything that drifted after it is unmeasured._",
        "",
    ])
    return lines


__all__ = ["format_note", "freshness_note", "render_consistency_audit"]
