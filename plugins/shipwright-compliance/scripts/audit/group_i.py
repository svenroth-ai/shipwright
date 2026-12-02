"""Group I — Requirement Hygiene (detective-only).

Reports FR rows that drift from `shared/fr-authoring.md`: implementation detail
leaking into a requirement's name or description, change-deltas minted as their
own requirement, and duplicate FR IDs.

- I1 — FR name carries a verb / symbol / path / ADR number / iterate slug
- I2 — FR description carries implementation detail
- I3 — FR only describes a change to another FR (fold candidate)
- I4 — the same FR ID used twice anywhere in the catalog
- I5 — a ``Basis`` value outside the closed vocabulary
- I6 — an FR with no acceptance criteria at all (`fr-authoring.md` §3a)
- I7 — an FR criterion that exists but is not `(E) Given ... when ... then ...`
  shaped (`fr-authoring.md` §3b)
- I8 — a `/shipwright-adopt` TBD acceptance-criteria placeholder that has
  survived >= 90 days (git history, no stamped state)
- I9 — a requirement whose recorded changes (`shipwright_events.jsonl`) never
  co-occur with a decision-drop / ADR run_id (M7 "Rewritability" — advisory,
  never a gate; see `shared/scripts/lib/rewritability_links.py` for the
  interpretation this proxies)
- I10 — an FR whose criteria fall into two or more groups that share no test,
  file or wording: it can still be split (`fr-authoring.md` §3c; advisory)

**Advisory by construction, not by luck.** The three prose checks (I1/I2/I3)
never emit ``status="fail"``, because a failing finding feeds
``AuditReport.any_fail`` — which drives ``run_audit``'s exit code and the
compliance dashboard verdict. Legacy specs are expected to carry historical
violations, and the requirement is that they must not redden CI while a spec
cleans up gradually. The counts and IDs still ride in ``detail``, so no signal
is lost; only the verdict is left alone.

I4 is the exception and DOES fail: two rows claiming one FR ID is an objective
defect, not a style opinion. No finding is ever HIGH.

**Reads rows through the shared ``fr_table_reader``** (campaign S4). It used to
scan the table itself, on the argument that the authoritative readers collapse
the table to one semantic body field while hygiene needs Name and Description
kept apart. That argument held for the row SHAPE and is preserved — ``FrRow``
still separates them — but it did not justify a separate scan, and the separate
scan carried two defects of its own (FV-4, FV-5) that went unnoticed precisely
because nothing downstream consumes this group.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.audit.audit_adapters import (
    SOURCE_DETECTIVE_ONLY,
    Finding,
    load_shared_lib,
)
from scripts.audit.group_i_clusters import splittable_full
from scripts.audit.group_i_drift import drift_report
from scripts.audit.group_i_criteria import frs_with_malformed_criteria, frs_without_criteria
from scripts.audit.group_i_rewritability import rewritability_detail
from scripts.audit.group_i_tbd_age import DEFAULT_THRESHOLD_DAYS, frs_with_stale_tbd

# Detectors live in the pure sibling module; re-exported here so callers and
# tests keep a single entry point (`group_i.name_violations`, …).
from scripts.audit.group_i_detectors import (
    description_violations,
    is_fold_candidate,
    name_violations,
)
# The row scanner moved to its own sibling when I6 arrived and this module hit
# its size limit. Re-exported for the same reason as the detectors: callers and
# tests keep addressing `group_i.scan_specs` / `.scan_fr_rows` / `.FrRow`.
from scripts.audit.group_i_rows import FrRow, scan_fr_rows, scan_specs
from scripts.audit.group_i_scan import STATE_ROWS, basis_tally


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------

_PREVIEW_CAP = 5

_CHECKS: tuple[tuple[str, str, str], ...] = (
    ("I1", "FR name carries implementation detail", "LOW"),
    ("I2", "FR description carries implementation detail", "LOW"),
    ("I3", "FR is a change-delta, not a capability", "LOW"),
    ("I4", "Duplicate FR ID in the catalog", "MEDIUM"),
    ("I5", "Malformed Basis value", "MEDIUM"),
    ("I6", "FR without acceptance criteria", "LOW"),
    ("I7", "FR criterion not in the prescribed Given/when/then shape", "LOW"),
    ("I8", "Stale TBD acceptance-criteria placeholder", "MEDIUM"),
    ("I9", "Requirement with no linked rationale (M7 Rewritability)", "LOW"),
    ("I10", "FR can still be split into separate capabilities", "LOW"),
    ("I11", "FR carries criteria that drift away from it (drift check D1-D3)", "LOW"),
)

#: I5's, I6's, I7's, I8's and I9's display names, bound by NAME rather than by
#: `_CHECKS[n][1]`. The positional form silently relabels the check if anyone
#: reorders `_CHECKS`, and all five are referenced away from their tuple.
_I5_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I5")
_I6_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I6")
_I7_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I7")
_I8_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I8")
_I9_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I9")
_I10_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I10")
_I11_NAME = next(name for cid, name, _sev in _CHECKS if cid == "I11")

#: I1/I2/I3 are prose heuristics over legacy specs, so they report WITHOUT
#: ``status="fail"``: a failing finding feeds ``AuditReport.any_fail``, which
#: flips ``run_audit``'s exit code and the dashboard verdict. The requirement is
#: explicit that existing violations must not redden CI — a spec should be able
#: to clean up gradually. The count and IDs still ride in ``detail``, so the
#: signal is fully preserved; only the verdict is left alone.
#:
#: I4 and I5 are excluded: a duplicate FR ID is an objective defect (two rows
#: claiming one identity) and a Basis value outside the closed vocabulary is a
#: typo, never legacy style noise, so both fail for real. `other` is NOT a
#: failure — see `_basis_finding`.
#:
#: I6 is advisory for a different reason than I1–I3. It is not a heuristic over
#: legacy prose: "this row has no criteria" is objective. It stays advisory
#: because the RULE it serves (`fr-authoring.md` §3a — a capability that cannot
#: be given criteria a single delivery would satisfy is too broad and gets
#: divided) is a judgement a human makes. Zero criteria is the observable
#: SIGNAL that the judgement is owed, not the verdict itself, and a signal that
#: reddens CI would be read as the verdict.
#: I7 is advisory for the same reason as I6: whether a criterion is well-shaped
#: is objective (this is not a prose heuristic over legacy specs), but the rule
#: it serves is new (`fr-authoring.md` §3b, added alongside this check) and a
#: spec written before it existed must be able to clean up gradually, same as
#: every other legacy-authoring gap Group I reports. The diff-scoped F11 gate
#: (`shared/scripts/tools/verifiers/fr_hygiene.py`) enforces I1/I2/I7 for real
#: on any row THIS run touches — that is where the teeth are, not here.
#: I8 is advisory for a THIRD reason, distinct from I1-I3/I6/I7: it targets
#: exactly the legacy content a run did NOT touch — a stale TBD is by
#: definition something nobody has come back to — so it must never redden a
#: dormant adopted repo's CI. It is a visibility signal (MEDIUM severity, so it
#: sorts above the LOW prose checks in a dashboard) for triage, never a gate.
#: I9 is advisory by explicit spec instruction, not by inference from the
#: pattern above: M7 in the campaign design spec states "M7 bleibt advisory,
#: kein Hart-Gate" outright — an ADR requirement for every requirement would
#: be bloat, and the check only PROXIES the real question (see
#: `rewritability_links.py`'s module docstring), so a false positive is
#: expected and must never cost a build.
#: I10 is advisory because the cut is a judgement (code shows what is connected,
#: not what is one capability) and legacy catalogs must not redden CI.
#: I11 is advisory because the drift check is lexical: it routes an FR for a reading, it never proves drift.
_ADVISORY_CHECKS = frozenset({"I1", "I2", "I3", "I6", "I7", "I8", "I9", "I10", "I11"})


def _finding(check_id: str, name: str, severity: str, status: str, detail: str) -> Finding:
    cmd = None
    if status == "fail":
        cmd = (
            f"/shipwright-iterate --type change "
            f"\"reword FRs flagged by {check_id} — see shared/fr-authoring.md\""
        )
    return Finding(
        group="I", check_id=check_id, name=name, severity=severity,
        source=SOURCE_DETECTIVE_ONLY, status=status, detail=detail,
        suggested_iterate_cmd=cmd,
    )


def _report(check_id: str, name: str, severity: str, hits: list[str], noun: str) -> Finding:
    if not hits:
        return _finding(check_id, name, severity, "pass", f"no {noun} found")
    preview = ", ".join(hits[:_PREVIEW_CAP])
    suffix = f" (+{len(hits) - _PREVIEW_CAP} more)" if len(hits) > _PREVIEW_CAP else ""
    advisory = check_id in _ADVISORY_CHECKS
    return _finding(
        check_id, name, severity,
        "pass" if advisory else "fail",
        f"{'advisory — ' if advisory else ''}{len(hits)} {noun}: {preview}{suffix}",
    )


def _basis_finding(rows: list[FrRow]) -> Finding:
    """I5 — score every declared ``Basis`` cell against the closed vocabulary.

    Severity is asymmetric by design (SPEC §3.2). A value outside the vocabulary
    FAILS: that is a typo, and a typo is not a special case. ``other`` is
    reported but never fails — it is the escape hatch for a genuine special case,
    and an escape hatch that blocks is not one. A row whose table has no ``Basis``
    column is skipped entirely rather than treated as empty-and-wrong, so
    adopting the column is not a breaking change for specs that predate it.
    """
    declared = [r for r in rows if r.basis_declared]
    if not declared:
        return _finding(
            "I5", _I5_NAME, "MEDIUM", "skip",
            "no Basis column in this spec shape — vocabulary not applicable",
        )

    noun = "malformed Basis value(s)"
    bad, other = basis_tally(declared, load_shared_lib("fr_basis").classify)
    if bad:
        return _report("I5", _I5_NAME, "MEDIUM", bad, noun)
    if other:
        return _finding(
            "I5", _I5_NAME, "MEDIUM", "pass",
            f"advisory — {len(other)} requirement(s) with Basis `other`: "
            + ", ".join(other[:_PREVIEW_CAP]),
        )
    return _report("I5", _I5_NAME, "MEDIUM", [], noun)


def _rewritability_finding(project_root: Path, rows: list[FrRow]) -> Finding:
    """I9 (M7 "Rewritability") — does a requirement's recorded history carry
    a linked rationale (ADR / decision-drop)?

    Advisory unconditionally, by explicit spec instruction rather than by the
    usual "legacy prose can clean up gradually" reasoning the other advisory
    checks rest on — see ``_ADVISORY_CHECKS``' comment and
    ``rewritability_links.py``'s module docstring for the proxy this measures
    and its named limitations. Rendering (including the never-``fail``,
    unreadable-log branch) lives in the pure sibling ``group_i_rewritability``
    — see that module's docstring for why it is a separate file.
    """
    detail = rewritability_detail(project_root, (r.id for r in rows))
    return _finding("I9", _I9_NAME, "LOW", "pass", detail)


def run(
    project_root: Path,
    _config: dict[str, Any] | None,
    _data: Any,
) -> list[Finding]:
    """Run every I-group check. Absent specs SKIP rather than fail."""
    scan = scan_specs(project_root)
    rows = scan.rows
    if scan.state != STATE_ROWS:
        # Still a SKIP for every check — Group I is detective-only and a repo
        # without requirements must not redden CI. What S5 changed is that the
        # detail now names WHICH of the six no-rows states this is, instead of
        # one message that read the same for "no spec yet" and "a well-formed
        # table whose every id was declined".
        return [
            _finding(cid, name, sev, "skip", scan.detail)
            for cid, name, sev in _CHECKS
        ]

    described = [
        f"{r.id} ({'/'.join(description_violations(r.description))})"
        for r in rows if description_violations(r.description)
    ]
    folds = [r.id for r in rows if is_fold_candidate(r.description)]

    # I4 must see retired rows: §4 forbids reusing a removed FR's number. Dedup is
    # GLOBAL, not per-(split, id) — S6: one ID names one requirement across the whole
    # catalog. Stricter: a repo whose splits legally reuse IDs newly FAILs (see note).
    seen: dict[str, int] = {}
    for r in scan_fr_rows(project_root, include_retired=True):
        seen[r.id] = seen.get(r.id, 0) + 1
    dupes = sorted({fid for fid, n in seen.items() if n > 1})

    # The §5 name fence only applies to tables that HAVE a Name column.
    # Greenfield carries a single Requirement sentence instead, so reporting
    # "pass" there would be a false green over names never examined.
    if any(r.name for r in rows):
        named = [
            f"{r.id} ({'/'.join(name_violations(r.name))})"
            for r in rows if r.name and name_violations(r.name)
        ]
        i1 = _report("I1", _CHECKS[0][1], "LOW", named, "FR name(s) carrying implementation detail")
    else:
        i1 = _finding(
            "I1", _CHECKS[0][1], "LOW", "skip",
            "no Name column in this spec shape — §5 name fence not applicable",
        )

    i10_status, i10_detail, i10_evidence = splittable_full(project_root)
    return [
        i1,
        _report("I2", _CHECKS[1][1], "LOW", described, "FR description(s) carrying implementation detail"),
        _report("I3", _CHECKS[2][1], "LOW", folds, "fold candidate(s)"),
        _report("I4", _CHECKS[3][1], "MEDIUM", dupes, "duplicate FR ID(s)"),
        _basis_finding(rows),
        _report("I6", _I6_NAME, "LOW",
                frs_without_criteria(project_root, rows),
                "FR(s) with no acceptance criteria"),
        _report("I7", _I7_NAME, "LOW",
                frs_with_malformed_criteria(project_root, rows),
                "FR(s) with a criterion not in Given/when/then shape"),
        _report("I8", _I8_NAME, "MEDIUM",
                frs_with_stale_tbd(project_root, rows, threshold_days=DEFAULT_THRESHOLD_DAYS),
                f"FR(s) with a TBD placeholder open >= {DEFAULT_THRESHOLD_DAYS} days"),
        _rewritability_finding(project_root, rows),
        _finding("I10", _I10_NAME, "LOW", i10_status, i10_detail),
        _finding("I11", _I11_NAME, "LOW", *drift_report(project_root, i10_evidence)),
    ]
