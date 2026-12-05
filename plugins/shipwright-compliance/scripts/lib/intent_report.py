"""The intent report: what the dashboard says first, and its machine-readable twin.

Intent pyramid U6b (``2026-11-27-intent-pyramid`` brief, sections 6b and 9). The dashboard
used to open with a seven-row grade table and leave the reader to find out, three sections
further down, that the cross-check behind the grade was months old and had failed. This module
computes what the one-page opening says, **by code**, from facts that already exist:

* the **capability table**: for each capability (CAP) of ``intent.md`` the key scenarios (SCN)
  that pass through it, how many of them are proven, how many of its requirements (FR) are
  covered, and how many gaps are open;
* the **grade line**: the Control Grade letter and score plus the contradiction it carries,
  e.g. ``Grade A (92/100), but the cross-check is 121 days old and failed``. The contradiction
  is computed from the audit record and the grade's own dimensions, never written by hand;
* ``intent-report.json``: the same numbers as a published shape
  (``shared/schemas/intent_report.schema.json``), read through ``shared/contracts/compliance.py``.

**Definitions (each pinned by a test, none of them a judgement):**

* *covered* / *tested* FR: the RTM's own status for it is ``Tested`` (``_rtm_capability_view``),
  never a separate opinion;
* a scenario is *proven* when its ``## Scenario paths`` row names at least one live FR and every
  one of those FRs is ``Tested``;
* a scenario belongs to a capability when its path passes an FR of that capability (the
  derivation of audit check P3; the link is never stored);
* *open gaps* of a capability = its FRs not ``Tested`` + the scenarios through it that are not
  proven + one when no scenario passes through it at all.

Age is informational (cc3/AR-05): the cross-check is reported as stale after
:data:`CROSS_CHECK_STALE_DAYS` days, and that never changes the grade, only what the line says.

Rendering lives in ``_intent_report_render``; this module has no markdown in it.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from ._audit_disclosure_render import _day
from ._control_block import build_grade_inputs
from ._rtm_capability_view import _UNASSIGNED, build_rows
from .audit_disclosure import ABSENT, VALID, load_audit_freshness
from .collectors._lib_loader import load_shared_lib
from .control_grade import compute_grade

if TYPE_CHECKING:
    from ._grade_types import GradeReport
    from .audit_disclosure import AuditFreshness
    from .data_collector import ComplianceData

REPORT_VERSION = 1
REPORT_RELPATH = ".shipwright/compliance/intent-report.json"
#: A cross-check older than this is called stale on the grade line. Information, not a gate.
CROSS_CHECK_STALE_DAYS = 30
#: Page one of the dashboard (everything before the page-one marker) stays within this many lines.
PAGE_ONE_MAX_LINES = 40
#: The grade letters whose claim ("this is under control") a stale or failed cross-check contradicts.
_GOOD_GRADES = ("A", "B")


def cross_check(freshness: AuditFreshness, as_of: str) -> dict:
    """The facts about the last whole-project cross-check, as the report states them.

    ``state``: ``never_run`` (no record), ``unknown`` (a record exists but cannot be read, which
    is not the same as never run), ``partial_only`` (runs happened, none covered the whole
    project) or ``checked``. A partial run never displaces the last full one.
    """
    base = {"state": "checked", "last_run": None, "age_days": None, "verdict": None}
    if freshness.status != VALID or freshness.latest is None:
        return {**base, "state": "never_run" if freshness.status == ABSENT else "unknown"}
    record = freshness.latest if freshness.latest.is_full else freshness.latest_full
    if record is None:
        return {**base, "state": "partial_only"}
    day = _day(record.ran_at)
    try:
        age = max((date.fromisoformat((as_of or "")[:10]) - date.fromisoformat(day)).days, 0)
    except ValueError:
        age = None
    return {"state": "checked", "last_run": day, "age_days": age, "verdict": record.verdict}


def _days(n: int) -> str:
    return "1 day" if n == 1 else f"{n} days"


def cross_check_issue(check: dict) -> str | None:
    """What is wrong with the cross-check as one clause, or ``None`` when it is recent and passed."""
    state = check["state"]
    if state == "never_run":
        return "no cross-check has ever run"
    if state == "unknown":
        return "the cross-check record is unreadable"
    if state == "partial_only":
        return "no cross-check has covered the whole project"
    age, failed = check["age_days"], check["verdict"] == "fail"
    stale = age is not None and age > CROSS_CHECK_STALE_DAYS
    if stale and failed:
        return f"the cross-check is {_days(age)} old and failed"
    if stale:
        return f"the cross-check is {_days(age)} old"
    return "the cross-check failed" if failed else None


def _cross_check_fact(check: dict) -> str:
    age = check["age_days"]
    when = "" if age is None else (" today" if age == 0 else f" {_days(age)} ago")
    return f"the cross-check passed{when}"


def grade_block(report: GradeReport, check: dict) -> dict:
    """The grade and the contradiction it carries, with the one-sentence line built from both.

    A contradiction exists only when the letter is good (A or B) and something under it is not:
    a stale or failed cross-check, or a dimension with a gap. A bad grade next to a bad
    cross-check is consistent, so the line joins them with ``;`` instead of ``, but``.
    """
    issues = [i for i in (cross_check_issue(check),) if i]
    gaps = [d.label for d in report.dimensions if d.status == "gap"]
    if gaps:
        issues.append(f"{gaps[0]} shows a gap" if len(gaps) == 1 else f"{len(gaps)} dimensions show a gap")
    if report.gradeable:
        head = f"Grade {report.grade} ({int(report.score)}/100)"      # the floored score, as the control block shows
    else:
        head = "Not gradeable"
    contradicts = bool(issues) and report.gradeable and report.grade in _GOOD_GRADES
    if issues:
        line = f"{head}{', but ' if contradicts else '; '}{'; '.join(issues)}."
    else:
        line = f"{head}; {_cross_check_fact(check)}."
    return {
        "letter": report.grade, "score": int(report.score) if report.gradeable else None,
        "gradeable": report.gradeable, "band": report.band_label, "verdict": report.verdict,
        "contradicts": contradicts, "issues": issues, "line": line,
    }


def _plain(text: str) -> str:
    """``text`` reduced to the characters the intent format allows, so it renders safely anywhere."""
    return re.sub(r"\s+", " ", re.sub(r"[^A-Za-z0-9 .,:;()'\"/!?%-]", " ", text)).strip()


def _read_intent(project_root: Path) -> tuple[dict | None, str]:
    """``(parsed intent.md or None, reason it is not applicable)``."""
    try:
        doc = load_shared_lib("intent_parser").read_intent(project_root)
    except OSError:
        return None, "intent.md could not be read"           # no exception text: it can carry a machine path
    except (ImportError, ValueError) as exc:
        return None, f"intent.md does not parse: {_plain(str(exc))}"[:200]
    if doc is None:
        return None, "no .shipwright/planning/intent.md (no intent declared)"
    return doc, ""


def _scenarios(doc: dict, rows) -> list[dict]:
    members: dict[str, list] = {}
    for r in rows:
        for scn in r.scenarios:
            members.setdefault(scn, []).append(r)
    out = []
    for scn in doc["scenarios"]:
        path = members.get(scn["id"], [])
        out.append({
            "id": scn["id"], "text": scn["text"], "declared_status": scn["status"],
            "frs": [r.req.id for r in path],
            "capabilities": sorted({r.capability for r in path if r.capability != _UNASSIGNED}),
            "proven": bool(path) and all(r.ok for r in path),
            "blocking": [r.req.id for r in path if not r.ok],
        })
    return out


def _status_token(status: str) -> str:
    """The RTM status without the markdown link an open finding carries (``Open finding -> [..](..)``)."""
    return status.split(" →", 1)[0].strip()


def _capabilities(doc: dict, rows, scenarios: list[dict]) -> list[dict]:
    out = []
    for cap in doc["capabilities"]:
        frs = [r for r in rows if r.capability == cap["id"]]
        through = [s for s in scenarios if cap["id"] in s["capabilities"]]
        gaps = [{"kind": "fr", "id": r.req.id, "detail": _status_token(r.status)} for r in frs if not r.ok]
        gaps += [{"kind": "scenario", "id": s["id"], "detail": "not every requirement on its path is tested"}
                 for s in through if not s["proven"]]
        if not through:
            gaps.append({"kind": "no_scenario", "id": cap["id"], "detail": "no key scenario passes through it"})
        out.append({
            "id": cap["id"], "name": cap.get("name", ""), "text": cap["text"], "declared_status": cap["status"],
            "frs_total": len(frs), "frs_tested": sum(r.ok for r in frs),
            "scenarios_total": len(through), "scenarios_proven": sum(s["proven"] for s in through),
            "open_gaps": len(gaps), "gaps": gaps,
        })
    return out


def build_report(data: ComplianceData) -> dict:
    """The whole report as a plain dict (the shape of ``intent_report.schema.json``).

    A pure function of the collected data, the committed audit record and ``intent.md``: no clock,
    so two renders over the same state are byte-identical. ``page_one`` is filled in by the
    renderer once the page exists (``fill_page_one``).
    """
    as_of = (data.timestamp or "")[:10]
    check = cross_check(load_audit_freshness(data.project_root), as_of)
    doc, reason = _read_intent(data.project_root)
    report = {
        "report_version": REPORT_VERSION, "generated": data.timestamp, "run_id": data.run_id,
        "applicable": doc is not None, "reason": reason or None,
        "product": doc["product"] if doc else None,
        "grade": grade_block(compute_grade(build_grade_inputs(data)), check),
        "cross_check": check,
        "capabilities": [], "scenarios": [],
        "unassigned": {"frs_total": 0, "frs_tested": 0, "frs": []},
        "summary": {"capabilities": 0, "capabilities_clear": 0, "scenarios": 0, "scenarios_proven": 0, "scenarios_without_path": 0,
                    "frs": 0, "frs_tested": 0},
        "page_one": None,
    }
    if doc is None:
        return report
    rows = build_rows(data)
    scenarios = _scenarios(doc, rows)
    caps = _capabilities(doc, rows, scenarios)
    declared = {c["id"] for c in doc["capabilities"]}
    loose = [r for r in rows if r.capability not in declared]      # no capability, or one intent.md does not declare
    report.update(capabilities=caps, scenarios=scenarios, unassigned={
        "frs_total": len(loose), "frs_tested": sum(r.ok for r in loose), "frs": [r.req.id for r in loose]})
    report["summary"] = {
        "capabilities": len(caps), "capabilities_clear": sum(c["open_gaps"] == 0 for c in caps),
        "scenarios": len(scenarios), "scenarios_proven": sum(s["proven"] for s in scenarios),
        "scenarios_without_path": sum(not s["frs"] for s in scenarios),
        "frs": len(rows), "frs_tested": sum(r.ok for r in rows),
    }
    return report


def write_report(project_root: Path, report: dict) -> Path | None:
    """Write ``intent-report.json`` beside the dashboard; ``None`` when the project declares no intent.

    A project without a usable ``intent.md`` gets no file (its dashboard still carries the grade
    line), and a stale file left by an earlier ``intent.md`` is removed, so a reader never sees
    a report for an intent that is gone. LF bytes, whatever the platform.

    The file is replaced atomically and durably (``atomic_write.durable_atomic_write``): a reader
    sees the old report or the new one, never half of one.
    """
    path = Path(project_root) / REPORT_RELPATH
    if not report["applicable"]:
        path.unlink(missing_ok=True)
        return None
    load_shared_lib("atomic_write").durable_atomic_write(
        path, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return path


def unpublishable(report: dict) -> list[str]:
    """Why ``report`` must not be published, ``[]`` when it may be.

    Checked BEFORE the dashboard is replaced, so a report that does not match its own published
    shape fails the run loudly instead of leaving a new dashboard next to an old or missing report.
    A report that is not applicable is always publishable (it removes the file). A missing
    ``jsonschema`` cannot check anything and does not block the dashboard.
    """
    if not report["applicable"]:
        return []
    return [p for p in validate_report(report) if "jsonschema is not installed" not in p]


def schema_path() -> Path:
    """The published shape (``shared/schemas/intent_report.schema.json``)."""
    return Path(__file__).resolve().parents[4] / "shared" / "schemas" / "intent_report.schema.json"


def validate_report(doc: object) -> list[str]:
    """Problems of ``doc`` against the published shape, ``[]`` when it validates.

    ``jsonschema`` missing is reported as a problem, never read as valid.
    """
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema is not installed: the report cannot be checked"]
    try:
        shape = json.loads(schema_path().read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"the published shape cannot be read: {type(exc).__name__}"]
    validator = jsonschema.Draft202012Validator(shape)
    return [f"{'/'.join(str(p) for p in e.absolute_path) or '(report)'}: {e.message}"[:200]
            for e in sorted(validator.iter_errors(doc), key=lambda e: [str(p) for p in e.absolute_path])]


__all__ = ["CROSS_CHECK_STALE_DAYS", "PAGE_ONE_MAX_LINES", "REPORT_RELPATH", "REPORT_VERSION",
           "build_report", "cross_check", "cross_check_issue", "grade_block", "schema_path",
           "unpublishable", "validate_report", "write_report"]
