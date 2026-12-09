"""The stop function of a generated plugin conversion campaign (campaign dfp-generator, unit G9).

Between gate 1 and the final report a campaign is autonomous and stops only on a real conflict. :func:`evaluate` is the one place that says which
facts stop it, and why; it reads an *observation* (plain facts a runner or the orchestrator gathered) and returns the stops, each with its source
rule. It decides nothing about the facts themselves and asks nobody: a stop is the instruction to ask the operator, never to answer for them.

======================================  =====================================================================================================
condition                               what stops
======================================  =====================================================================================================
``replay_model_disagreement``           the replay and the real model disagree about today's behaviour (P7, stop 2): the operator decides, never the runner
``trace_moved_without_delta``           a trace field moved and no approved delta names exactly that scenario and field (P9)
``unit_red_twice``                      a unit failed twice: it is released together with every unit that depends on it (programme section 5)
``t1_tp_red``                           T1 or Tp is red: the campaign stops, stop 2 never runs without a lock (programme section 5)
``p17a_unclear``                        a unit met something that may be a bug or a change (P17a): ask in plain words; an unknown class counts as unclear
``ac_record_kind``                      a conversion unit's AC record holds a kind other than ``unchanged``, or an ``exempt`` item nobody listed (programme section 2.1)
``ac_outside_scope``                    an AC of the record belongs to an FR outside the definition's ``scope_frs``
``promise_lock_trip``                   a promise-lock check tripped (P21), except the four authorized changes below
======================================  =====================================================================================================

**Authorized lock changes (P21, exactly these):** inside a fix-wave unit (``unit`` is ``Wf-F-nn`` or ``Ww-W-nn``), a change to ``promise.lock.json``,
``golden.lock.json``, ``approved_deltas.json`` or a ``REQUIRED`` file of the freeze test, **each citing a gate-approved ``F-nn`` / ``W-nn`` id** (``cites`` of
the trip; the id must be in ``approved_ids``, the operator's recorded answers). The wave checker (``conversion_wave``) ties the citation to the unit's own id.
A test-removal unit (``Wt-T-nn``, dfp-binding G13) is not one of them: every lock trip in it stops. The same holds for a retire unit (``Rt-F-nn``, runs before Ts/T1): it may
record the AC kinds ``change`` and ``remove`` and that is all, since its lock trips stop (no lock exists before Tp writes it).
Everything else that trips the lock stops: in a conversion unit before the wave a lock trip always stops (only the operator's own stop-2 iterate writes the
locks, outside the campaign), and it does not help to cite an approved id there. When ``golden_dir`` is given a lock file counts only inside that folder.

**Fail closed on missing facts.** Every key of the observation must be present: an empty list or ``false`` is the caller's positive statement that nothing
happened, a missing key is an error (a stop function that treats "not told" as "nothing to stop" would pass exactly when the caller forgot). ``partial=True``
lifts that for the keys a caller could not know yet (the command line fills ``scope_frs``, ``required`` and ``approved_ids`` from the definition and the
record). **An unknown key is refused** too. Pure functions.
"""

from __future__ import annotations

import posixpath
import re

from lib.conversion_ids import FINDING_OR_GATE_ROW as ID_RE, LOCK_EXEMPT_UNIT as _WAVE_UNIT, RETIRE_UNIT as _RETIRE_UNIT   # one place for the id shapes; Wt is in neither

__all__ = ["CONDITIONS", "LOCK_FILES", "evaluate", "fr_of", "lock_change_exempt", "dependents"]

LOCK_FILES = ("promise.lock.json", "golden.lock.json", "approved_deltas.json")
_AC = re.compile(r"^(FR-\d+\.\d+)(?:[/.]AC\d+)?$")
_CLASSES = ("bug", "unclear", "new")
_OPTIONAL = {"golden_dir"}
_KEYS = {"replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "ac_records", "listed_exempt", "scope_frs", "unit",
         "lock_trips", "required", "approved_ids"} | _OPTIONAL

CONDITIONS = {
    "replay_model_disagreement": "P7 (stop 2): the operator decides, never the runner",
    "trace_moved_without_delta": "P9: a trace field moves only with an approved delta",
    "unit_red_twice": "programme section 5: a unit red twice is released with its dependents",
    "t1_tp_red": "programme section 5: T1 or Tp red stops the campaign",
    "p17a_unclear": "P17a: unclear whether it is a bug or a change, ask in plain words",
    "ac_record_kind": "programme section 2.1: a conversion unit records `unchanged` only; an unlisted `exempt` stops the unit",
    "ac_outside_scope": "definition scope_frs: an AC outside the converted plugin's FRs",
    "promise_lock_trip": "P21: the promise lock trips unless an authorized change",
}


def fr_of(ac: object) -> str | None:
    """``FR-01.11`` of ``FR-01.11/AC21`` or ``FR-01.11.AC21`` (and of a bare FR id), else None."""
    m = _AC.match(str(ac))
    return m.group(1) if m else None


def _stop(condition: str, detail: str, action: str = "stop") -> dict:
    return {"condition": condition, "source": CONDITIONS[condition], "action": action,
            "decided_by": "rule" if action == "release_with_dependents" else "operator", "detail": detail}


def dependents(units: list[dict], root: str) -> list[str]:
    """Every unit that depends on ``root``, directly or through others, sorted."""
    out: set[str] = set()
    todo = [root]
    while todo:
        cur = todo.pop()
        for u in units:
            if cur in (u.get("depends_on") or []) and u.get("id") not in out:
                out.add(u["id"])
                todo.append(u["id"])
    return sorted(out)


def lock_change_exempt(path: str, cites: object, approved_ids: object, required: object, wave_unit: bool, golden_dir: str | None = None) -> bool:
    """True when a change to ``path`` is an authorized lock change: in a wave unit, a lock file or a ``REQUIRED`` file, citing a gate-approved id."""
    if not wave_unit:
        return False
    tied = bool({c for c in (cites or []) if ID_RE.match(str(c))} & set(approved_ids or []))
    norm = posixpath.normpath(str(path).replace("\\", "/"))
    in_home = golden_dir is None or posixpath.dirname(norm) == posixpath.normpath(golden_dir)
    frozen = (posixpath.basename(norm) in LOCK_FILES and in_home) or norm in {posixpath.normpath(str(r).replace("\\", "/")) for r in (required or [])}
    return frozen and tied


def _items(obs: dict, key: str) -> list[dict]:
    """The list under ``key``, every member an object: anything else is a named refusal, never an AttributeError."""
    if key not in obs:
        return []
    value = obs[key]
    if not isinstance(value, list) or any(not isinstance(x, dict) for x in value):
        raise ValueError(f"observation key {key!r} must be a list of objects")
    return value


def _delta_hit(move: dict, deltas: list[dict]) -> bool:
    return any(d.get("scenario") == move.get("scenario") and d.get("field") == move.get("field") for d in deltas if isinstance(d, dict))


def _ac_problems(obs: dict) -> list[dict]:
    out = []
    listed = set(obs.get("listed_exempt") or [])
    scope = set(obs.get("scope_frs") or [])
    for rec in _items(obs, "ac_records"):
        kind, ac = rec.get("kind"), str(rec.get("ac"))
        wave = all(_WAVE_UNIT.match(str(u)) or _RETIRE_UNIT.match(str(u)) for u in (rec.get("unit", obs.get("unit")), obs.get("unit"))) and (rec.get("unit", obs.get("unit")) == obs.get("unit") or not _RETIRE_UNIT.match(str(obs.get("unit"))))   # a retire unit records only under its own id; the record's unit AND the checked unit must be a wave unit or a retire unit (Rt-F-nn, before Ts/T1): only these write the ac-at-start change/remove item (P21)
        allowed = {"unchanged", "change", "remove"} if wave else {"unchanged"}
        if kind == "exempt":
            if ac not in listed:
                out.append(_stop("ac_record_kind", f"unit {rec.get('unit')}: exempt item {ac} is not on the list of approved exemptions"))
        elif kind not in allowed:
            out.append(_stop("ac_record_kind", f"unit {rec.get('unit')}: AC {ac} is recorded as {kind!r}; this unit may record {', '.join(sorted(allowed))}"))
        if kind != "exempt" and fr_of(ac) not in scope:
            out.append(_stop("ac_outside_scope", f"unit {rec.get('unit')}: {ac} belongs to {fr_of(ac) or 'no FR'}, not one of {', '.join(sorted(scope)) or 'no FR'}"))
    return out


def evaluate(obs: dict, partial: bool = False) -> list[dict]:
    """The stops an observation raises (an empty list means: carry on). Every key must be present unless ``partial`` (see the module text)."""
    if not isinstance(obs, dict):
        raise ValueError("the observation must be a JSON object")
    extra = sorted(set(obs) - _KEYS)
    if extra:
        raise ValueError(f"unknown observation key(s): {', '.join(extra)}")
    missing = sorted(_KEYS - _OPTIONAL - set(obs))
    if missing and not partial:
        raise ValueError(f"missing fact(s): {', '.join(missing)} (say \"nothing\" with an empty list or false; a missing fact is never read as nothing to stop)")
    out: list[dict] = []
    for d in _items(obs, "replay_vs_model"):
        out.append(_stop("replay_model_disagreement", f"scenario {d.get('scenario')}, field {d.get('field')}: replay and model differ; the operator picks today's behaviour"))
    deltas = _items(obs, "approved_deltas")
    for m in _items(obs, "trace_moves"):
        if not _delta_hit(m, deltas):
            out.append(_stop("trace_moved_without_delta", f"scenario {m.get('scenario')}, field {m.get('field')}: moved with no approved delta"))
    units = _items(obs, "units")
    for u in units:
        reds = int(u.get("red_count") or 0)
        if u.get("id") in ("T1", "Tp") and (reds >= 1 or u.get("status") == "red"):
            out.append(_stop("t1_tp_red", f"unit {u['id']} is red"))
        if reds >= 2:
            deps = dependents(units, u["id"])
            out.append(_stop("unit_red_twice", f"unit {u['id']} failed {reds} times; released with {', '.join(deps) or 'no dependents'}", "release_with_dependents"))
    for item in _items(obs, "p17a"):
        cls = item.get("class")
        if cls == "unclear" or cls not in _CLASSES:
            out.append(_stop("p17a_unclear", f"{item.get('item')}: class {cls!r} (bug and new need no question; anything else is asked)"))
    out += _ac_problems(obs)
    for t in _items(obs, "lock_trips"):
        if not lock_change_exempt(t.get("path", ""), t.get("cites"), obs.get("approved_ids"), obs.get("required"),
                                  bool(_WAVE_UNIT.match(str(obs.get("unit")))), obs.get("golden_dir")):
            out.append(_stop("promise_lock_trip", f"{t.get('path')}: the lock tripped and the change is not an authorized one"))
    return out
