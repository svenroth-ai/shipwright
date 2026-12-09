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
from lib.conversion_ids import is_retire_unit, retire_unit_for, unit_for_row, wave_unit
from lib.conversion_stops import dependents
from lib.findings_disposition import analyse

__all__ = ["render", "unit_label"]

_NAMES = {"T0": "inventory of what the plugin does", "Ts": "test seams", "T1": "recording harness for today's behaviour", "Tp": "tests for the promises",
          "Tq": "review of unbound tests", "Tw": "short instruction text", "Tr": "registration, guide and bloat entry", "Tz": "final conversion check"}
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
    if is_retire_unit(unit_id):
        return f"retirement of finding {unit_id[3:]}"
    found = wave_unit(unit_id)
    return {"Wf": "fix of finding {}", "Ww": "handling of gate {}", "Wt": "removal of test {}"}[found[0]].format(found[1]) if found else unit_id


def _unit_of(row: object) -> str:
    """The wave unit of a finding or gate row; a row of no known shape names no unit (so it is reported, never matched)."""
    try:
        return unit_for_row(str(row))
    except ValueError:
        return f"for row {row}"


def _num(x: float) -> str:
    return f"{x:g}" if isinstance(x, (int, float)) else str(x)


def _units(units: list[dict], prs: dict, results: dict) -> list[str]:
    rows = ["| What it did | Result | Pull request | Tests passed |", "|---|---|---|---|"]
    for u in units:
        r = results.get(u["id"])
        rows.append(f"| {unit_label(u['id'])} | {u.get('status', '?')} | {prs.get(u['id'], 'none recorded')} | {f'{r[0]} of {r[1]}' if r and r[1] else 'not recorded'} |")
    return rows


_COST = ("tests", "test_seconds", "prompt_lines", "gates")   # measures where a larger number is a cost: growth is said, never listed as a saving


def _delta(sav: dict, a_key: str, b_key: str, k: str) -> str:
    """The change of measure ``k`` from one measurement to another in words; run time across two hosts is not a change at all."""
    a, b = sav[a_key], sav[b_key]
    if k == "test_seconds" and not (a.get("host") and a.get("host") == b.get("host")):   # comparable only when both name the same host
        return f"not comparable (measured on {a.get('host') or 'unknown host'} and on {b.get('host') or 'unknown host'})"
    d = round(b[k] - a[k], 3)
    if d == 0:
        return "no change"
    if k in _COST:
        return f"grew by {_num(d)}" if d > 0 else f"fell by {_num(-d)}"
    return f"{'+' if d > 0 else ''}{_num(d)}"


def _savings(sav: dict) -> list[str]:
    """The measurements side by side; where a cost grew (tests, run time, instruction lines, gates) it says so in plain words, and where it only
    differs by host it says that, so growth is never shown as a saving and a host difference never as a change."""
    has_before = isinstance(sav.get("before"), dict)
    head = ["", *(["Before the conversion"] if has_before else []), "At the final check", "After the fix wave", "Change since the final check", *(["Change since before"] if has_before else [])]
    rows = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    grew: list[str] = []
    for k in MEASURES:
        a, b = sav["tz"][k], sav["after_wave"][k]
        cells = [_LABELS[k], *([_num(sav["before"][k])] if has_before else []), _num(a), _num(b), _delta(sav, "tz", "after_wave", k), *([_delta(sav, "before", "after_wave", k)] if has_before else [])]
        rows.append("| " + " | ".join(cells) + " |")
        for src in (["before"] if has_before else []) + ["tz"]:
            d = _delta(sav, src, "after_wave", k)
            if k in _COST and d.startswith("grew"):
                grew.append(f"{_LABELS[k]} {d} (from {'before the conversion' if src == 'before' else 'the final check'} to after the fix wave)")
    hosts = {p: (sav[p].get("host") or "unknown host") for p in (["before"] if has_before else []) + ["tz", "after_wave"]}
    rows += ["", "Where the test run time was measured: " + ", ".join(f"{p.replace('_', ' ')} on {h}" for p, h in hosts.items()) + "."]
    if len(set(hosts.values())) > 1 or "unknown host" in hosts.values():
        rows.append("Seconds measured on different hosts, or on an unknown host, are not compared: they say nothing about a saving or a cost.")
    return rows + (["", "**Growth, not a saving:** " + "; ".join(grew) + "."] if grew else [])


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


def released_ids(units: list[dict]) -> set[str]:
    """The units the red-twice rule released (programme section 5): a unit that failed after a retry (``attempt`` of 1 or more) or carries
    ``decided_by: "rule"``, and every unit that depends on it, directly or through others, that is not merged. They are terminal and reported, not open
    points. Nothing has to stamp the loop rows: the loop's own attempt count and ``depends_on`` are the source."""
    roots = {u["id"] for u in units if u.get("status") in ("failed", "held") and (u.get("decided_by") == "rule" or (u.get("status") == "failed" and int(u.get("attempt") or 0) >= 1))}
    state = {u["id"]: u.get("status") for u in units}
    out = set(roots)
    for r in roots:
        out |= {d for d in dependents(units, r) if state.get(d) != "merged"}
    return out


def _gate_rows(rows: list[dict], resolved: dict, late: list[str], units: list[dict]) -> list[str]:
    state = {u["id"]: u.get("status") for u in units}
    out = ["| Gate | Decision | Done |", "|---|---|---|"]
    for r in rows:
        do = "later" if r["id"] in late else _answer(resolved, r["id"]).get("do", "later")
        note = " (found after the first approval: left for later)" if r["id"] in late else ""
        unit = state.get(_unit_of(r["id"]))
        done = "yes" if unit == "merged" else ("no: " + str(unit)) if unit else "nothing to do" if do in ("later", "nothing") else "no unit found"
        out.append(f"| {r['id']}: {r['name']} | {_DO[do]}{note} | {done} |")
    return out


def render(*, plugin: str, units: list[dict], prs: dict, results: dict, findings_text: str, titles: dict, closure: dict, resolved: dict, rows: list[dict],
           savings: dict | None, orphans: list[str] | None, probes: object = None, tests: tuple[list[str], list[str]] = ((), ()),
           closing: list[str] | None = None) -> tuple[str, list[str]]:
    """``(document, problems)``; ``problems`` is empty exactly when the campaign can be closed. ``tests``: the lines and problems of the test section
    (``conversion_final_tests.section``); ``closing``: the lines of the closing checklist (``conversion_closing.section``), shown after the open points and never one of them."""
    problems = [f"finding {i} has no answer line" for i in closure["open_findings"]] + closure["findings_problems"] \
        + [f"gate {i} has no decision" for i in closure["weight_without_decision"]]
    by_rule = released_ids(units)
    released = [u for u in units if u.get("status") in ("failed", "held") or u["id"] in by_rule]
    problems += [f"unit {u['id']} is {u.get('status')}, not merged" for u in units if u.get("status") != "merged" and u["id"] not in by_rule]
    merged = {u["id"] for u in units if u.get("status") == "merged"}
    problems += [f"the removal of {r.get('row')} is recorded (removed/{r.get('row')}.json) but its fix-wave unit {_unit_of(r.get('row'))} is not merged" for r in (savings or {}).get("removed", [])
                 if isinstance(r, dict) and _unit_of(r.get("row")) not in merged] if isinstance(savings, dict) and isinstance(savings.get("removed", []), list) else []
    have = {u["id"] for u in units}
    for i, v in resolved["findings"].items():
        if v == "fix" and _unit_of(i) not in have:
            problems.append(f"{i}: answered fix, but the loop has no fix-wave unit {_unit_of(i)}")
        if v == "retire" and retire_unit_for(i) not in have:
            problems.append(f"{i}: answered retire, but the loop has no retire unit {retire_unit_for(i)}")
    for i in resolved["weight"]:
        do = _answer(resolved, i).get("do")
        if do in ("write_promise", "remove", "remove_if_tp_test") and _unit_of(i) not in have:
            problems.append(f"{i}: answered {do}, but the loop has no fix-wave unit {_unit_of(i)}")
    bad_do = [r["id"] for r in rows if _answer(resolved, r["id"]).get("do", "later") not in _DO]
    problems += [f"gate {i} has an answer this report does not know" for i in bad_do]
    problems += savings_problems(savings) if savings is not None else ["savings.json is missing: no measurement was recorded (Tz writes `tz`; the orchestrator measures `after_wave` after the last wave unit has merged)"]
    if orphans is None:
        problems.append('orphans.json is missing: the orphan list was not prepared (Tz writes {"orphans": [...]}, an empty list when there are none)')
    elif not isinstance(orphans, list) or any(not isinstance(o, str) for o in orphans):   # a library caller's own value: the command validates the file before it gets here
        problems.append('orphans.json must be {"orphans": [<test names>]}')
        orphans = []
    rep = analyse(findings_text)
    out = [f"# Final report: conversion of {plugin}", "", "## What was built", "", *_units(units, prs, results), "", "## What it saved", ""]
    out += _savings(savings) if not savings_problems(savings) else ["The measurements are incomplete (see the list of open points at the end)."]
    out += ["", "## What the fix wave removed", ""] + (_removed(savings) if savings and not savings_problems(savings) else ["Not available until the measurements are complete."])
    out += _evidence(probes)
    out += list(tests[0])
    problems += list(tests[1])
    summary = (f"{len(rep.findings)} findings, {len(rep.closed)} answered, {len(rep.open) - len(closure.get('findings_default_later', []))} open. "
               f"Left for later: {len(rep.deferred) + len(closure.get('findings_default_later', []))}. Handed to a unit or a card: {len(rep.assigned)}. Decided by you: {len(rep.operator_decisions)}.")
    out += ["", "## Findings", "", summary]
    out += [f"- {i}: {titles.get(i, i)}" for i in rep.deferred] or ["Nothing was left for later."]
    out += [f"- {i}: found after the first approval, left for later" for i in closure.get("findings_default_later", [])]
    if released:
        out += ["", "## Units that were released", "", "These units failed or were put on hold and are not part of the result. Read them before you accept it:",
                *[f"- {unit_label(u['id'])}: {u.get('failure_reason') or u.get('status')}" + (" (failed after a retry: treated as released)" if u["id"] in by_rule else "") for u in released]]
    out += ["", "## Gates and checks that protected no promise", "", *(_gate_rows([r for r in rows if r["id"] not in bad_do], resolved, closure["weight_default_later"], units) if rows else ["There were none."])]
    out += ["", "## What I need from you", ""]
    if problems:
        out += ["The campaign cannot be closed yet. Open points:", *[f"- {p}" for p in problems], "", "Nothing to answer until these are settled."]
    elif orphans:
        out += ["These tests belong to code that no longer exists. Should they be removed? Answer yes or no for the whole list.", "", *[f"- {o}" for o in orphans]]
    else:
        out += ["Nothing. There are no orphans, no open findings and no gate without a decision."]
    out += list(closing or [])
    body = "\n".join(out) + "\n"
    return body + "\n" + glossary_section(body), problems
