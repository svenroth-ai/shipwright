"""The final report of a generated plugin conversion campaign (campaign dfp-generator, unit G9).

``render`` turns the campaign's records into one plain-language document: the units with their pull requests and results, what the conversion saved
(P24, measured at Tz and again after the last wave unit), the findings and what became of them (G3), the gates the wave removed and what that saved
(lines, runtime, number of gates), the gates left alone and why. It asks the operator exactly one thing, the orphan list (tests whose code no longer
exists), and only when there is one. When closure fails (``conversion_closure.closure``) or a record is incomplete the report says what is open and
asks nothing: ``render`` returns ``(text, problems)`` and a caller treats a non-empty ``problems`` as "not closed". Unit ids of the conversion's own
units are shown by what they did (the vocabulary is the gate-1 document's, ``conversion_gate1_text``); wave units keep their finding or gate id.
Pure functions; read nothing.
"""

from __future__ import annotations

import re

from lib.conversion_closure import MEASURES, removal_totals, savings_problems
from lib.conversion_gate1_text import glossary_section
from lib.findings_disposition import analyse

__all__ = ["render", "unit_label"]

_NAMES = {"T0": "inventory of what the plugin does", "Ts": "test seams", "T1": "recording harness for today's behaviour", "Tp": "tests for the promises",
          "Tw": "short instruction text", "Tr": "registration, guide and bloat entry", "Tz": "final conversion check"}
_DO = {"write_promise": "kept; the promise it protects was written", "remove": "removed", "remove_if_tp_test": "removed only if its promise test passed the check",
       "later": "left for later", "nothing": "left alone on purpose"}
_LABELS = {"tests": "tests", "test_seconds": "test run time (seconds)", "pins_replaced": "pins replaced", "orphans_removed": "orphans removed",
           "prompt_lines": "lines of instruction text", "gates": "gates, checks and hooks"}


def unit_label(unit_id: str) -> str:
    """What a unit did, in words; the id of a wave unit (a finding or a gate) is kept."""
    if unit_id in _NAMES:
        return _NAMES[unit_id]
    if re.fullmatch(r"T\d+", unit_id):
        return f"move of block {unit_id[1:]} into the plugin's command-line tool"
    m = re.fullmatch(r"(Wf|Ww)-([FW]-\d+)", unit_id)
    return (f"fix of finding {m.group(2)}" if m.group(1) == "Wf" else f"handling of gate {m.group(2)}") if m else unit_id


def _num(x: float) -> str:
    return f"{x:g}" if isinstance(x, (int, float)) else str(x)


def _units(units: list[dict], prs: dict, results: dict) -> list[str]:
    rows = ["| What it did | Result | Pull request | Tests passed |", "|---|---|---|---|"]
    for u in units:
        r = results.get(u["id"])
        rows.append(f"| {unit_label(u['id'])} | {u.get('status', '?')} | {prs.get(u['id'], 'none recorded')} | {f'{r[0]} of {r[1]}' if r and r[1] else 'not recorded'} |")
    return rows


def _savings(sav: dict) -> list[str]:
    rows = ["| | At the final check | After the fix wave | Change |", "|---|---|---|---|"]
    for k in MEASURES:
        a, b = sav["tz"][k], sav["after_wave"][k]
        rows.append(f"| {_LABELS[k]} | {_num(a)} | {_num(b)} | {_num(round(b - a, 3))} |")
    return rows


def _removed(sav: dict) -> list[str]:
    removed = sav.get("removed", [])
    if not removed:
        return ["Nothing was removed."]
    rows = ["| Gate | Kind | Lines saved | Run time saved | Gates saved |", "|---|---|---|---|---|"]
    for r in removed:
        rt = f"{_num(r['runtime_seconds'])} s ({r['runtime_source']})" if r.get("runtime_seconds") is not None else "not measured"
        rows.append(f"| {r['row']}: {r['name']} | {r['kind']} | {_num(r['lines'])} | {rt} | {_num(r['gates'])} |")
    t = removal_totals(removed)
    unmeasured = f"; {t['runtime_not_measured']} of {len(removed)} not measured" if t["runtime_not_measured"] else ""
    return rows + ["", f"Together: {_num(t['lines'])} lines, {_num(t['runtime_seconds'])} seconds of measured run time{unmeasured}, {_num(t['gates'])} gates."]


def _evidence(probes: object) -> list[str]:
    """The probe records, so the operator reads on what evidence a guarding gate was removed (code cannot check that the run was really red)."""
    recs = probes.get("records") if isinstance(probes, dict) and isinstance(probes.get("records"), list) else []
    if not recs:
        return []
    return ["", "Evidence kept for the removals that touched a guarding gate (read it: the report cannot check that the run named was really red):", "",
            *[f"- test {r.get('test_id')} went red when: {r.get('broken_condition')} (run {r.get('red_run_id')})" for r in recs if isinstance(r, dict)]]


def _answer(resolved: dict, row_id: str) -> dict:
    """The gate-1 answer of one weight row; a missing, misshapen or non-object entry reads as no answer (the row then defaults to later)."""
    weight = resolved.get("weight") if isinstance(resolved, dict) else None
    answer = weight.get(row_id) if isinstance(weight, dict) else None
    return answer if isinstance(answer, dict) else {}


def _by_rule(unit: dict) -> bool:
    """A unit the red-twice rule released (``decided_by: "rule"`` stamped on its loop row): terminal and reported, not an open point."""
    return unit.get("status") in ("failed", "held") and unit.get("decided_by") == "rule"


def _gate_rows(rows: list[dict], resolved: dict, late: list[str], units: list[dict]) -> list[str]:
    state = {u["id"]: u.get("status") for u in units}
    out = ["| Gate | Decision | Done |", "|---|---|---|"]
    for r in rows:
        do = "later" if r["id"] in late else _answer(resolved, r["id"]).get("do", "later")
        note = " (found after the first approval: left for later)" if r["id"] in late else ""
        unit = state.get(f"Ww-{r['id']}")
        done = "yes" if unit == "merged" else ("no: " + str(unit)) if unit else "nothing to do" if do in ("later", "nothing") else "no unit found"
        out.append(f"| {r['id']}: {r['name']} | {_DO[do]}{note} | {done} |")
    return out


def render(*, plugin: str, units: list[dict], prs: dict, results: dict, findings_text: str, titles: dict, closure: dict, resolved: dict, rows: list[dict],
           savings: dict | None, orphans: list[str] | None, probes: object = None) -> tuple[str, list[str]]:
    """``(document, problems)``; ``problems`` is empty exactly when the campaign can be closed."""
    problems = [f"finding {i} has no answer line" for i in closure["open_findings"]] + closure["findings_problems"] \
        + [f"gate {i} has no decision" for i in closure["weight_without_decision"]]
    released = [u for u in units if u.get("status") in ("failed", "held")]
    problems += [f"unit {u['id']} is {u.get('status')}, not merged" for u in units if u.get("status") != "merged" and not _by_rule(u)]
    merged = {u["id"] for u in units if u.get("status") == "merged"}
    problems += [f"the removal of {r.get('row')} is in savings.json but its fix-wave unit Ww-{r.get('row')} is not merged" for r in (savings or {}).get("removed", [])
                 if isinstance(r, dict) and f"Ww-{r.get('row')}" not in merged] if isinstance(savings, dict) and isinstance(savings.get("removed", []), list) else []
    have = {u["id"] for u in units}
    for i, v in resolved["findings"].items():
        if v == "fix" and f"Wf-{i}" not in have:
            problems.append(f"{i}: answered fix, but the loop has no fix-wave unit Wf-{i}")
    for i in resolved["weight"]:
        do = _answer(resolved, i).get("do")
        if do in ("write_promise", "remove", "remove_if_tp_test") and f"Ww-{i}" not in have:
            problems.append(f"{i}: answered {do}, but the loop has no fix-wave unit Ww-{i}")
    bad_do = [r["id"] for r in rows if _answer(resolved, r["id"]).get("do", "later") not in _DO]
    problems += [f"gate {i} has an answer this report does not know" for i in bad_do]
    problems += savings_problems(savings) if savings is not None else ["savings.json is missing: no measurement was recorded (Tz writes `tz`, the last wave unit `after_wave` and `removed`)"]
    if orphans is None:
        problems.append('orphans.json is missing: the orphan list was not prepared (Tz writes {"orphans": [...]}, an empty list when there are none)')
    elif not isinstance(orphans, list) or any(not isinstance(o, str) for o in orphans):
        problems.append('orphans.json must be {"orphans": [<test names>]}')
        orphans = []
    rep = analyse(findings_text)
    out = [f"# Final report: conversion of {plugin}", "", "## What was built", "", *_units(units, prs, results), "", "## What it saved", ""]
    out += _savings(savings) if not savings_problems(savings) else ["The measurements are incomplete (see the list of open points at the end)."]
    out += ["", "## What the fix wave removed", ""] + (_removed(savings) if savings and not savings_problems(savings) else ["Not available until the measurements are complete."])
    out += _evidence(probes)
    summary = (f"{len(rep.findings)} findings, {len(rep.closed)} answered, {len(rep.open) - len(closure.get('findings_default_later', []))} open. "
               f"Left for later: {len(rep.deferred) + len(closure.get('findings_default_later', []))}. Handed to a unit or a card: {len(rep.assigned)}. Decided by you: {len(rep.operator_decisions)}.")
    out += ["", "## Findings", "", summary]
    out += [f"- {i}: {titles.get(i, i)}" for i in rep.deferred] or ["Nothing was left for later."]
    out += [f"- {i}: found after the first approval, left for later" for i in closure.get("findings_default_later", [])]
    if released:
        out += ["", "## Units that were released", "", "These units failed or were put on hold and are not part of the result. Read them before you accept it:",
                *[f"- {unit_label(u['id'])}: {u.get('failure_reason') or u.get('status')}" + (" (released by the rule that stops a unit failing twice)" if _by_rule(u) else "") for u in released]]
    out += ["", "## Gates and checks that protected no promise", "", *(_gate_rows([r for r in rows if r["id"] not in bad_do], resolved, closure["weight_default_later"], units) if rows else ["There were none."])]
    out += ["", "## What I need from you", ""]
    if problems:
        out += ["The campaign cannot be closed yet. Open points:", *[f"- {p}" for p in problems], "", "Nothing to answer until these are settled."]
    elif orphans:
        out += ["These tests belong to code that no longer exists. Should they be removed? Answer yes or no for the whole list.", "", *[f"- {o}" for o in orphans]]
    else:
        out += ["Nothing. There are no orphans, no open findings and no gate without a decision."]
    body = "\n".join(out) + "\n"
    return body + "\n" + glossary_section(body), problems
