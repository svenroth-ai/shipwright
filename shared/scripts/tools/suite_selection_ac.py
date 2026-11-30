#!/usr/bin/env python3
"""F0 diff-driven unit selection - the run's acceptance criteria and the skip hint
(trg-7fc66a2e, iterate-2026-11-30-f0-followups).

Two gates read only what F0 EXECUTED: the diff-coverage gate (a changed line covered only
by a test in a skipped unit reads uncovered) and the F11 cross-layer gate (an acceptance
criterion whose tests live in a skipped unit reads MISSING). Both are false STOPs - CI runs
every unit and would pass - so:

* ``ac_units`` - every unit holding a ``test_*.py`` that carries the tag of one of the
  run's frozen acceptance criteria (``.shipwright/planning/iterate/<run_id>/ac-record.jsonl``,
  written before the build) runs, whatever the diff reaches. A tag is
  ``covers("FR-01.11/AC58")`` (or the dotted id); both forms are matched as ONE tag, so two
  tags in one file never pair up. No record adds nothing (the diff decides); a record that
  exists but cannot be read raises, and the selection then runs every unit. Limits: Python
  ``test_*.py`` only (the gate also reads Playwright/Vitest evidence), and the resume's own
  re-selection does not apply this rule (its reused units keep their earlier evidence).
* ``skip_hint`` - when a gate still fails and units were skipped, the failure names them
  and the switch that runs everything (the F11 layer verifier carries the same hint).

Only widens: no rule here can remove a unit the diff selection chose.
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

#:``FR-01.11.AC58`` / ``FR-01.11/AC58`` -> (``FR-01.11``, ``AC58``).
_AC_ID = re.compile(r"(FR-\d+(?:\.\d+)*)[./](AC\d+)")
_RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class AcRecordError(ValueError):
    """The run HAS a frozen record that cannot be read: the caller runs every unit."""


def record_acs(project_root: Path, run_id: str | None) -> set[tuple[str, str]]:
    """(requirement, criterion) pairs of the run's CURRENT freeze - the last line (earlier
    lines are superseded). No run id or no record: empty (the diff decides). A record whose
    last line cannot be read raises - stricter than ``lib.ac_record``, which falls back to
    an earlier line: here doubt means a full run."""
    if not run_id or not _RUN_ID.fullmatch(run_id):  # allowlist: never a path ("C:x", "..")
        return set()
    path = Path(project_root) / ".shipwright" / "planning" / "iterate" / run_id / "ac-record.jsonl"
    if not path.exists():
        return set()
    try:
        lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        record = json.loads(lines[-1])
        items = record["items"]
        if not isinstance(items, list):
            raise TypeError("items is not a list")
    except (OSError, UnicodeDecodeError, IndexError, ValueError, KeyError, TypeError) as exc:
        raise AcRecordError(f"{path.name} of {run_id} is unreadable ({exc})") from exc
    out: set[tuple[str, str]] = set()
    for item in items:
        for key in ("ac", "restores_ac"):
            value = item.get(key) if isinstance(item, dict) else None
            match = _AC_ID.fullmatch(value) if isinstance(value, str) else None
            if match:
                out.add((match.group(1), match.group(2)))
    return out


def _tagged(toks: frozenset[str], fr: str, ac: str) -> bool:
    return f"{fr}/{ac}" in toks  # one tag token (``suite_selection_refs._REQ_TAG``)


def ac_units(project_root: Path, run_id: str | None, index) -> dict[str, str]:
    """unit -> why it must run: it holds a test tagged with one of the run's criteria."""
    acs = sorted(record_acs(project_root, run_id))
    chosen: dict[str, str] = {}
    for unit_id, files in sorted(getattr(index, "test_files", {}).items()):
        hit = next(((fr, ac) for fr, ac in acs for toks in files if _tagged(toks, fr, ac)), None)
        if hit:
            chosen[unit_id] = (f"holds tests of {hit[0]}/{hit[1]}, an acceptance criterion "
                               f"of run {run_id}")
    return chosen


def skip_hint(failed: bool, selection) -> list[str]:
    """Lines added to a FAILED gate when the selection skipped units."""
    skipped = sorted(getattr(selection, "skipped", None) or {})
    if not failed or not skipped:
        return []
    from scripts.tools.suite_selection import ENV_FULL  # lazy: that module imports this one
    return [f"NOTE: F0 skipped {len(skipped)} unit(s) by its diff-driven selection, so their "
            f"tests did not run here: {', '.join(skipped)}. If the missing coverage lives "
            f"there, re-run with {ENV_FULL}=1 (or run_test_suite.py --full)."]
