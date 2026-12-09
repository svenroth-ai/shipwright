"""The one place for the unit and row ids of a generated plugin conversion campaign (campaign dfp-binding, unit G13).

Rows: ``F-nn`` a finding, ``W-nn`` a gate (weight), ``T-nn`` a test the panel resolved. Units of the fix wave: ``Wf-F-nn`` fixes a finding, ``Ww-W-nn``
handles a gate, ``Wt-T-nn`` removes one test.

**``Wt`` is deliberately not lock-exempt.** ``LOCK_EXEMPT_UNIT`` and ``FINDING_OR_GATE_ROW`` (what the stop function reads as "a fix-wave unit citing an
approved id") name ``Wf``/``Ww`` and ``F``/``W`` only: a ``Wt`` unit records ``unchanged`` AC items only and every lock trip in it stops the campaign.
**``Rt-F-nn`` (retire unit) is neither a wave unit nor lock-exempt**: it runs BEFORE Ts/T1 (strike, with evidence, what the operator approved to retire), its AC
record may hold ``change`` and ``remove`` items, and every lock trip in it stops. ``wave_unit`` is the other reading: any unit of the wave, ``Wt`` included, for labels, reports and the checker's dispatch. Pure functions.
"""

from __future__ import annotations

import re

__all__ = ["FINDING_OR_GATE_ROW", "LOCK_EXEMPT_UNIT", "RETIRE_UNIT", "is_finding_or_gate_row", "is_lock_exempt_unit", "is_removal_unit", "is_retire_unit",
           "is_test_row", "removal_arm_refusal", "retire_unit_for", "unit_for_row", "wave_unit"]

FINDING_OR_GATE_ROW = re.compile(r"^[FW]-\d{2,4}\Z")
LOCK_EXEMPT_UNIT = re.compile(r"^(?:Wf-F|Ww-W)-\d{2,4}\Z")
RETIRE_UNIT = re.compile(r"^Rt-F-\d{2,4}\Z")
_TEST_ROW = re.compile(r"^T-\d{2,4}\Z")
_REMOVAL_BRANCH = re.compile(r"^iterate/campaign-.*-Wt-T-\d{2,4}(?:-|\Z)", re.IGNORECASE)
_WAVE = re.compile(r"^(Wf|Ww|Wt)-([FWT])-(\d{2,4})\Z")
_LETTER = {"Wf": "F", "Ww": "W", "Wt": "T"}
_PREFIX = {v: k for k, v in _LETTER.items()}


def is_finding_or_gate_row(row: object) -> bool:
    return bool(FINDING_OR_GATE_ROW.match(str(row)))


def is_test_row(row: object) -> bool:
    return bool(_TEST_ROW.match(str(row)))


def wave_unit(unit_id: object) -> tuple[str, str] | None:
    """``("Wf", "F-01")``, ``("Ww", "W-02")`` or ``("Wt", "T-03")`` for a unit of the fix wave (prefix and row letter must agree), else None."""
    m = _WAVE.match(str(unit_id))
    if not m or _LETTER[m.group(1)] != m.group(2):
        return None
    return m.group(1), f"{m.group(2)}-{m.group(3)}"


def unit_for_row(row: str) -> str:
    """The wave unit of a row id (``W-02`` -> ``Ww-W-02``); raises ``ValueError`` for anything that is not a row id."""
    if not (is_finding_or_gate_row(row) or is_test_row(row)):
        raise ValueError(f"{row!r} is not a row id (F-nn, W-nn or T-nn)")
    return f"{_PREFIX[row[0]]}-{row}"


def is_retire_unit(unit_id: object) -> bool:
    return bool(RETIRE_UNIT.match(str(unit_id)))


def retire_unit_for(finding: str) -> str:
    """The retire unit of a finding id (``F-03`` -> ``Rt-F-03``); ``ValueError`` for anything that is not an ``F-nn``."""
    if not re.match(r"^F-\d{2,4}\Z", str(finding)):
        raise ValueError(f"{finding!r} is not a finding id (F-nn)")
    return f"Rt-{finding}"


def is_lock_exempt_unit(unit_id: object) -> bool:
    """True only for ``Wf`` and ``Ww``: the units whose approved changes may trip a lock."""
    return bool(LOCK_EXEMPT_UNIT.match(str(unit_id)))


def is_removal_unit(unit_id: object) -> bool:
    found = wave_unit(unit_id)
    return found is not None and found[0] == "Wt"

def removal_arm_refusal(branch: str, campaign_defers: bool) -> str:
    """Why delivery must not touch a test-removal unit's branch (``""``: it may go on). Only campaign step 3g merges such a branch, after judging the
    removal again; where the campaign already defers the merge nothing is armed anyway."""
    if campaign_defers or not _REMOVAL_BRANCH.match(branch or ""):
        return ""
    return f"{branch} removes a test: auto-merge is never armed for it, only campaign step 3g merges it, after checking the removal again"
