"""The closure check and the savings records of a generated plugin conversion campaign (campaign dfp-generator, unit G9).

**Closure** is what must be true before the fix wave starts and again before the final report: every finding has exactly one well-formed answer line
(``findings_disposition``, G3), and every row of the weight list has a decision. A row that gate 1 answered has a valid ``action`` and ``intent`` in the
decisions file. A row found after gate 1 (``conversion_decisions.weight_rows`` numbers it past the answered ones) is not in the decisions file and
defaults to ``later``: it is listed as such, never removed (the operator may answer it at stop 3). The same holds for a finding the decisions file never
listed (it appeared after gate 1): it is listed in ``findings_default_later`` and does not hold the closure open; a finding gate 1 DID list and that still has no answer line does. A row that IS in the file but without a valid
answer is a row without a decision and refuses closure. :func:`closure` only reads; it names every open thing.

**Savings** (P24, with the amendment of decision 5a): ``savings.json`` holds two measurements, ``tz`` (taken at Tz) and ``after_wave`` (after the
last wave unit), and the removals of the wave::

    {"version": 1,
     "before": { ...same keys, optional: T0's P24 "before" measurement... },
     "tz": {"tests": n, "test_seconds": x, "pins_replaced": n, "orphans_removed": n, "prompt_lines": n, "gates": n, "host": "windows-native | wsl | ..."},
     "after_wave": { ...same keys... },
     "removed": [{"row": "W-02", "name": "...", "kind": "ci_job", "lines": n, "runtime_seconds": x | null,
                  "runtime_source": "junit | f0 | ci | null", "gates": 1}]}

``host`` (optional, ``current_host()``) names where the test run time was measured: seconds taken on two hosts are not compared (a Windows run
of 277 s against a WSL run of 120 s is a host difference, not a saving), and a measurement without a host is said to be of unknown host. Runtime is JUnit duration for tests and F0 or CI job time for gates; a hook (or anything nobody timed) carries ``null`` and is reported as "not measured".
Pure functions; read nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

from lib import conversion_decisions as cd
from lib.findings_disposition import analyse, malformed_hint

__all__ = ["MEASURES", "closure", "current_host", "savings_problems", "removal_totals"]

MEASURES = ("tests", "test_seconds", "pins_replaced", "orphans_removed", "prompt_lines", "gates")
_SOURCES = ("junit", "f0", "ci")


def current_host() -> str:
    """Where this process runs, in the words a measurement records: ``windows-native``, ``wsl``, ``macos`` or ``linux-native``."""
    if sys.platform == "win32":
        return "windows-native"
    try:
        if "microsoft" in Path("/proc/version").read_text(encoding="utf-8", errors="replace").lower():
            return "wsl"
    except OSError:
        pass
    return "macos" if sys.platform == "darwin" else "linux-native"


def _decided(answer: object) -> bool:
    return isinstance(answer, dict) and answer.get("action") in cd.ACTIONS and answer.get("intent") in cd.INTENTS


def closure(findings_text: str, decisions: dict, weight_report: dict) -> dict:
    """``{"ok", "open_findings", "findings_problems", "weight_without_decision", "weight_default_later", "findings_default_later"}``.

    ``findings_problems`` holds what makes the findings file unreadable or inconsistent (a stray answer line, a repeated id, an unclosed fence)."""
    rep = analyse(findings_text)
    answered = decisions.get("weight") if isinstance(decisions.get("weight"), dict) else {}
    rows = cd.weight_rows(weight_report, {wid: a.get("entry") for wid, a in answered.items() if isinstance(a, dict) and a.get("entry")})
    without = sorted(r["id"] for r in rows if r["id"] in answered and not _decided(answered[r["id"]]))
    without += sorted(wid for wid in answered if wid not in {r["id"] for r in rows})   # an answer for a row the list no longer holds
    late = sorted(r["id"] for r in rows if r["id"] not in answered)
    problems = list(rep.errors) + [f"{i} heads two findings" for i in rep.repeated_ids] + [f"{i} has more than one answer line" for i in rep.duplicates] \
        + [f"{i} has a malformed answer: {'; '.join(v)}{malformed_hint(v)}" for i, v in rep.malformed.items()] + [f"an answer line names {i}, which is not a finding" for i in rep.orphans]
    gate1 = decisions.get("findings") if isinstance(decisions.get("findings"), dict) else {}
    new = [i for i in rep.open if i not in gate1]   # a finding that gate 1 never listed appeared after it: it defaults to later (the spec), exactly like a new weight row
    still_open = [i for i in rep.open if i in gate1]
    problems += [f"{i} was listed at gate 1 but is no longer in the findings file" for i in gate1 if i not in rep.findings]
    return {"ok": not (still_open or problems or without), "open_findings": still_open, "findings_problems": problems,
            "weight_without_decision": without, "weight_default_later": late, "findings_default_later": new}


def savings_problems(data: object) -> list[str]:
    """One line per problem of a savings file; an empty list means both measurements and every removal are complete."""
    if not isinstance(data, dict) or data.get("version") != 1:
        return ['savings.json must be an object with "version": 1']
    out: list[str] = []
    for part in ("before", "tz", "after_wave"):
        m = data.get(part)
        if part == "before" and m is None:   # optional: T0's "before" measurement
            continue
        if not isinstance(m, dict):
            out.append(f"the {part} measurement is missing")
            continue
        out += [f"{part}.{k} must be a number" for k in MEASURES if isinstance(m.get(k), bool) or not isinstance(m.get(k), (int, float))]
        if "host" in m and not (isinstance(m["host"], str) and m["host"].strip()):
            out.append(f"{part}.host must be a non-empty text (where the test run time was measured)")
    removed = data.get("removed", [])
    if not isinstance(removed, list):
        return out + ["removed must be a list"]
    for i, r in enumerate(removed):
        if not isinstance(r, dict):
            out.append(f"removed[{i}] is not an object")
            continue
        out += [f"removed[{i}].{k} is missing" for k in ("row", "name", "kind") if not r.get(k)]
        out += [f"removed[{i}].{k} must be a number" for k in ("lines", "gates") if isinstance(r.get(k), bool) or not isinstance(r.get(k), (int, float))]
        rt = r.get("runtime_seconds")
        if rt is not None and (isinstance(rt, bool) or not isinstance(rt, (int, float))):
            out.append(f"removed[{i}].runtime_seconds must be a number or null")
        if (rt is None) != (r.get("runtime_source") is None) or r.get("runtime_source") not in (*_SOURCES, None):
            out.append(f"removed[{i}]: runtime_source is {'/'.join(_SOURCES)} exactly when runtime_seconds is a number")
        if r.get("kind") == "hook":
            out.append(f"removed[{i}]: a hook is keep-only and is never removed")
    return out


def removal_totals(removed: list[dict]) -> dict:
    """What the wave's removals saved: lines, measured runtime (and how many were not measured), number of gates."""
    timed = [r["runtime_seconds"] for r in removed if r.get("runtime_seconds") is not None]
    return {"lines": sum(r["lines"] for r in removed), "gates": sum(r["gates"] for r in removed), "runtime_seconds": sum(timed),
            "runtime_measured": len(timed), "runtime_not_measured": len(removed) - len(timed)}
