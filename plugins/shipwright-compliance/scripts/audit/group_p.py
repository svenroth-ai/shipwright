"""Group P — Intent pyramid coherence (detective-only, ADVISORY).

Cross-checks the human-owned ``.shipwright/planning/intent.md`` against the AI-owned
side of the pyramid: the ``Capability`` column of each spec's FR table and the
``## Scenario paths`` table (brief ``2026-11-27-intent-pyramid``, sections 3 and 9).

- P0 — ``intent.md`` parses (``lib/intent_parser.py``) and follows ``intent.schema.json``
  (the rules the parser hands off: status words, id padding, no ids inside a text, ...);
  when it does not parse at all, P1-P6 skip
- P1 — each (live) FR names exactly one Capability, and that CAP exists in ``intent.md``
- P2 — each CAP has at least one FR
- P3 — each CAP that has FRs has at least one SCN, derived: SCN -> paths -> FR -> CAP,
  never stored (a CAP without any FR is P2 alone, so one defect is one finding)
- P4 — each scenario path names real (live) FRs
- P5 — each scenario path names a scenario that exists in ``intent.md``
- P6 — information only: element counts and the longest sentence. There is NO size rule.

Each seeded violation is caught by exactly one rule: an FR that names zero, several or
an unknown CAP is P1 alone and counts toward no CAP (so it can never also trip P2/P3
for a CAP that has other FRs); a path row that already fired P4 (unknown or retired FR)
or P5 (unknown SCN) still counts as the CAP's link, so P3 does not echo it.
Three documented exceptions show one fact under two rules (each pinned by a test): a padding error
in a CAP id (P0, P1, P2), a blank Capability on a CAP's only FR (P1, P2) and an unknown FR on a
CAP's only path (P3, P4).


**No Capability column yet:** producers only write the column from U2b on. While no spec
carries it, P1 reports ONE line and P2/P3 are ``skip`` (not applicable), instead of one hit
per FR and per CAP.

**Advisory by construction:** no P finding ever carries ``status="fail"``, so group P can
not move ``AuditReport.any_fail``, ``run_audit``'s exit code or the dashboard verdict. A
hit is ``pass`` with a detail starting ``advisory —`` (the convention of group I).
**Not applicable without ``intent.md``:** a repo that never declared an intent gets
``skip`` on every check, never a finding. Element status (confirmed or assumption) does
not change any rule here; reading a ``confirmed`` without a record as ``assumption`` is U2a1.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from scripts.audit.audit_adapters import _SHARED_SCRIPTS, SOURCE_DETECTIVE_ONLY, Finding, load_shared_lib

_PREVIEW_CAP = 5
_ERROR_CAP = 160
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")
_NOT_APPLICABLE = "not applicable: no .shipwright/planning/intent.md (no intent declared)"
_SECTION_KEYS = ("intent", "non_goals", "capabilities", "scenarios")

_CHECKS: tuple[tuple[str, str], ...] = (
    ("P0", "intent.md parses and follows the schema"),
    ("P1", "FR names exactly one Capability"),
    ("P2", "Capability has at least one FR"),
    ("P3", "Capability has at least one scenario through the paths"),
    ("P4", "Scenario path names real FRs"),
    ("P5", "Scenario path names real scenarios"),
    ("P6", "Intent size (information, no rule)"),
)


def _finding(check_id: str, name: str, status: str, detail: str) -> Finding:
    return Finding(
        group="P", check_id=check_id, name=name, severity="LOW",
        source=SOURCE_DETECTIVE_ONLY, status=status, detail=detail,
    )


def _hits(index: int, hits: list[str], ok: str, noun: str) -> Finding:
    check_id, name = _CHECKS[index]
    if not hits:
        return _finding(check_id, name, "pass", ok)
    more = f" (+{len(hits) - _PREVIEW_CAP} more)" if len(hits) > _PREVIEW_CAP else ""
    return _finding(check_id, name, "pass",
                    f"advisory — {len(hits)} {noun}: {', '.join(hits[:_PREVIEW_CAP])}{more}")


def _read_specs(project_root: Path) -> tuple[dict[str, list[tuple[str, bool]]], dict[str, str], list]:
    """(live FR id -> [(Capability cell, column present)] per spec, retired FR id -> cell, path rows)."""
    reader = load_shared_lib("fr_table_reader")
    paths = load_shared_lib("scenario_paths")
    iter_spec_files = load_shared_lib("planning_discovery").iter_spec_files
    live: dict[str, list[tuple[str, bool]]] = {}
    retired: dict[str, str] = {}
    rows: list = []
    for spec in iter_spec_files(project_root / ".shipwright" / "planning", guard="is_dir",
                                sort=True, include_iterate=False, require="is_file"):
        try:
            content = spec.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for row in reader.read_fr_rows(content):
            if row.removed:
                retired.setdefault(row.id, row.capability_cell)
            else:
                live.setdefault(row.id, []).append((row.capability_cell, row.capability_from_named_col))
        rows.extend(paths.parse_scenario_paths(content))
    return live, retired, rows


def _schema_errors(doc: dict) -> list[str] | None:
    """Schema-owned rules the parser hands off (status words, id padding, no ids in a text, ...).

    ``None`` = the schema could not be checked (jsonschema missing): reported, never read as clean.
    """
    try:
        import jsonschema
    except ImportError:  # the plugin depends on jsonschema; a stripped install says so instead of a false green
        return None
    schema_path = _SHARED_SCRIPTS.parent / "schemas" / "intent.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    errors = jsonschema.Draft202012Validator(schema).iter_errors(doc)
    out = []
    for err in sorted(errors, key=lambda e: [str(p) for p in e.absolute_path]):
        where = "/".join(str(p) for p in err.absolute_path) or "(file)"
        out.append(f"{where}: {err.message}"[:_ERROR_CAP])
    return out


def _longest_sentence(doc: dict) -> tuple[int, str]:
    best, where = 0, ""
    for key in _SECTION_KEYS:
        for el in doc[key]:
            for sentence in _SENTENCE_SPLIT_RE.split(el["text"]):
                words = len(sentence.split())
                if words > best:
                    best, where = words, el["id"]
    return best, where


def _size_info(doc: dict, fr_count: int, scn_without_path: int) -> Finding:
    longest, where = _longest_sentence(doc)
    assumed = sum(1 for k in _SECTION_KEYS for el in doc[k] if el["status"] != "confirmed")
    detail = (
        f"{len(doc['intent'])} intent, {len(doc['non_goals'])} non-goals, "
        f"{len(doc['capabilities'])} capabilities, {len(doc['scenarios'])} scenarios, "
        f"{fr_count} live FRs; {assumed} element(s) not confirmed; "
        f"{scn_without_path} scenario(s) without a path; "
        f"longest sentence {longest} words" + (f" ({where})" if where else "")
    )
    return _finding("P6", _CHECKS[6][1], "pass", detail)


def _assign(live: dict[str, list[tuple[str, bool]]], caps: set[str], column_exists: bool):
    """(CAP -> its FR ids, the P1 hits). An FR with no valid single CAP counts toward no CAP."""
    bad: list[str] = []
    frs_of: dict[str, set[str]] = {cap: set() for cap in caps}
    for fid, cells in live.items():
        values = {cell for cell, named in cells if named}   # a column-less spec holds no value, only a gap
        if len(values) > 1:
            bad.append(f"{fid} (differs across specs: {' vs '.join(sorted(v or 'none' for v in values))})")
            continue
        if not all(named for _cell, named in cells):
            if column_exists:
                bad.append(f"{fid} (spec has no Capability column)")
            continue
        tokens = load_shared_lib("scenario_paths").id_tokens(next(iter(values)))
        if len(tokens) == 1 and tokens[0] in caps:
            frs_of[tokens[0]].add(fid)
        else:
            bad.append(f"{fid} ({', '.join(tokens) if tokens else 'none'})")
    return frs_of, bad


def run(project_root: Path, _config: dict[str, Any] | None, _data: Any) -> list[Finding]:
    """Run every P check. No ``intent.md`` is ``skip`` (not applicable), never a finding."""
    parser = load_shared_lib("intent_parser")
    try:
        doc = parser.read_intent(project_root)
    except (ValueError, OSError) as exc:
        return [_finding("P0", _CHECKS[0][1], "pass",
                         f"advisory — intent.md does not parse: {str(exc)[:_ERROR_CAP]}")] + [
            _finding(cid, name, "skip", "intent.md does not parse (see P0)") for cid, name in _CHECKS[1:]
        ]
    if doc is None:
        return [_finding(cid, name, "skip", _NOT_APPLICABLE) for cid, name in _CHECKS]

    live, retired, path_rows = _read_specs(project_root)
    caps = {el["id"] for el in doc["capabilities"]}
    scns = {el["id"] for el in doc["scenarios"]}
    column_exists = any(named for cells in live.values() for _cell, named in cells)
    frs_of, bad_fr = _assign(live, caps, column_exists)

    cap_of = {fid: cap for cap, fids in frs_of.items() for fid in fids}
    for fid, cell in retired.items():
        tokens = load_shared_lib("scenario_paths").id_tokens(cell)
        if fid not in live and len(tokens) == 1:   # a retired FR still names where its path led; P4 reports it
            cap_of.setdefault(fid, tokens[0])
    reached: set[str] = set()
    bad_fr_paths: list[str] = []
    bad_scn_paths: list[str] = []
    for row in path_rows:
        if row.scn not in scns and (row.scn or "(empty)") not in bad_scn_paths:
            bad_scn_paths.append(row.scn or "(empty)")
        for fr in row.frs:
            if fr not in live and f"{row.scn}->{fr}" not in bad_fr_paths:
                bad_fr_paths.append(f"{row.scn}->{fr}")
            if fr in cap_of:    # a row already reported by P4/P5 still links the CAP: one defect, one finding
                reached.add(cap_of[fr])
    order = [el["id"] for el in doc["capabilities"]]

    schema_errors = _schema_errors(doc)
    if schema_errors is None:
        p0 = _finding("P0", _CHECKS[0][1], "pass", "advisory — intent.md parses; schema rules not checked (jsonschema unavailable)")
    else:
        p0 = _hits(0, schema_errors, "intent.md parses and follows the schema", "schema rule(s) broken by intent.md")

    if column_exists or not live:
        p1 = _hits(1, bad_fr, "every live FR names exactly one existing CAP",
                   "FR(s) naming no CAP, several or an unknown one")
        coverage = [
            _hits(2, [c for c in order if not frs_of[c]], "every CAP has at least one FR", "CAP(s) without an FR"),
            _hits(3, [c for c in order if frs_of[c] and c not in reached],
                  "every CAP has at least one scenario", "CAP(s) without a scenario path"),
        ]
    else:
        p1 = _finding("P1", _CHECKS[1][1], "pass",
                      f"advisory — no spec carries a Capability column yet ({len(live)} live FR(s) unassigned)")
        na = "not applicable: no spec carries a Capability column yet"
        coverage = [_finding("P2", _CHECKS[2][1], "skip", na), _finding("P3", _CHECKS[3][1], "skip", na)]

    return [
        p0,
        p1, *coverage,
        _hits(4, bad_fr_paths, "every path names live FRs", "path step(s) naming an unknown or retired FR"),
        _hits(5, bad_scn_paths, "every path names a scenario of intent.md", "path row(s) naming an unknown scenario"),
        _size_info(doc, len(live), len(scns - {row.scn for row in path_rows if row.frs})),
    ]
