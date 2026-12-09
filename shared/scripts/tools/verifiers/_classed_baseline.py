"""The recorded set of declared-class tests and the rule that keeps it honest (pure: no git, no files).

``.shipwright/config/shipwright_classed_tests_baseline.json``::

    {"version": 1,
     "classed": {"<file>::<test name>": {"class": "tooling", "reason": "<why this test proves no requirement>"}},
     "moves":   [{"from": "<old id>", "to": "<new id>", "reason": "<why>"}],
     "retired": {"<id>": {"reason": "<why it is no longer classed>"}}}

Ids are ``file::test name`` (the path is part of the id, so a test that moves files is a RENAME, never a quiet
survivor). The ratchet is on the SET, not on a count, so one test declassified and another classed in the same
change cannot pass by leaving the number equal. :func:`judge` takes what the code HONOURS at head (``honoured``,
id -> class), the baseline at the merge-base (``base``) and the baseline at head (``head``), and returns every problem:

* the head baseline lists exactly the honoured set, each entry with the honoured class and a written reason;
* an id that left the set is recorded as ``retired`` (with a reason) or as the ``from`` of a ``move``; an id that
  joined it needs its entry's reason, and a ``move`` pairs one leaver with one joiner of the same class;
* a change that retires an id AND adds one that is no move is a swap and fails - retire in one change, add in another;
* a class changed for an id counts as a new decision: its reason must be rewritten.

Records of earlier changes stay in the file as history and never excuse a later removal (a ``retired`` record counts only when it is new or reworded in this change); only what changed between the two baselines is judged.
"""

from __future__ import annotations

import json
from typing import Callable, NamedTuple

__all__ = ["BASELINE_PATH", "Baseline", "judge", "parse_baseline"]

BASELINE_PATH = ".shipwright/config/shipwright_classed_tests_baseline.json"


class Baseline(NamedTuple):
    classed: dict[str, tuple[str, str]]   # id -> (class, reason)
    moves: list[tuple[str, str, str]]     # (from, to, reason)
    retired: dict[str, str]               # id -> reason


def _text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def parse_baseline(text: str | None, where: str = BASELINE_PATH) -> tuple[Baseline | None, list[str]]:
    """``(baseline, problems)``. ``""`` (absent) is the empty baseline; ``None`` (unreadable) and any malformed
    shape are problems with no baseline - a corrupt file never reads as "nothing recorded"."""
    if text is None:
        return None, [f"{where} could not be read"]
    if not text:
        return Baseline({}, [], {}), []
    if not text.strip():
        return None, [f"{where} exists but holds only whitespace - an empty file is not a baseline"]
    try:
        data = json.loads(text)
    except ValueError as exc:
        return None, [f"{where} is not valid JSON ({exc})"]
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("classed"), dict):
        return None, [f"{where} is not a version 1 file with a classed object"]
    problems: list[str] = []
    classed: dict[str, tuple[str, str]] = {}
    for test, node in data["classed"].items():
        label, reason = (_text(node.get("class")), _text(node.get("reason"))) if isinstance(node, dict) else ("", "")
        if "::" not in test or not label or not reason:
            problems.append(f"{where}: classed entry {test!r} needs a file::test id, a class and a written reason")
        else:
            classed[test] = (label, reason)
    if not isinstance(data.get("moves", []), list) or not isinstance(data.get("retired", {}), dict):
        return None, [f"{where}: moves must be a list and retired an object"]
    moves: list[tuple[str, str, str]] = []
    for node in data.get("moves", []):
        pair = (_text(node.get("from")), _text(node.get("to")), _text(node.get("reason"))) if isinstance(node, dict) else ("", "", "")
        if all(pair):
            moves.append(pair)
        else:
            problems.append(f"{where}: a move needs from, to and a written reason: {node!r}")
    retired: dict[str, str] = {}
    for test, node in data.get("retired", {}).items():
        reason = _text(node.get("reason")) if isinstance(node, dict) else ""
        if reason:
            retired[test] = reason
        else:
            problems.append(f"{where}: retired entry {test!r} needs a written reason")
    return (Baseline(classed, moves, retired) if not problems else None), problems


def judge(honoured: dict[str, str], base: Baseline, head: Baseline,
          same_body: Callable[[str, str], bool] | None = None,
          still_there: Callable[[str], bool] | None = None,
          existed_at_base: Callable[[str], bool] | None = None,
          honoured_base: dict[str, str] | None = None) -> tuple[list[str], list[str]]:
    """``(problems, warnings)``; no problem = the recorded set follows the honoured set with a reason per change.
    ``same_body(old id, new id)`` (the check passes the gate's body digests) makes a ``move`` verifiable: a move is
    one-to-one and keeps the test's normalised body, so an unrelated replacement cannot ride under the label.
    ``existed_at_base(id)`` refuses a move onto an id that already existed at the merge-base (not a new name).
    ``honoured_base`` (id -> class the code honoured at the merge-base; ``None`` = not computed) keeps the base baseline
    honest: a test honoured at base that the base baseline did not list must not vanish or change class unrecorded."""
    problems: list[str] = []
    stale = sorted(set(honoured) - set(head.classed))
    gone = sorted(set(head.classed) - set(honoured))
    problems += [f"{t} is classed at head but is not in the recorded set - record it with a written reason: under "
                 f"classed add \"{t}\": {{\"class\": \"{honoured[t]}\", \"reason\": \"<why it proves no requirement>\"}}"
                 for t in stale]
    problems += [f"{t} is in the recorded set but is no longer classed at head - record it as retired or as a move "
                 "and take it out of the set" for t in gone]
    problems += [f"{t}: the recorded class {head.classed[t][0]!r} is not the honoured class {honoured[t]!r}"
                 for t in sorted(set(honoured) & set(head.classed)) if head.classed[t][0] != honoured[t]]
    added = sorted(set(head.classed) - set(base.classed))
    removed = sorted(set(base.classed) - set(head.classed))
    # a move counts only when it is new or reworded in this change: an earlier record is history, not a licence
    claimed = sorted({(f, t) for f, t, r in head.moves if f in removed and t in added and (f, t, r) not in base.moves})
    once = {x for pair in claimed for x in pair if sum(x in p for p in claimed) == 1}
    problems += [f"move {f} -> {t}: a rename is one-to-one, but {f if f not in once else t} is named by more than one move"
                 for f, t in sorted(claimed) if f not in once or t not in once]
    problems += [f"move {f} -> {t}: the test body differs, so it is not a rename - retire and class in separate changes"
                 for f, t in sorted(claimed) if f in once and t in once and same_body is not None and not same_body(f, t)]
    problems += [f"move {f} -> {t}: {f} still exists at head, so it is not a rename - retire it with a reason"
                 for f, t in sorted(claimed) if still_there is not None and still_there(f)]
    problems += [f"move {f} -> {t}: {t} already existed at the merge-base, so it is not a new name - a rename needs a new id"
                 for f, t in sorted(claimed) if existed_at_base is not None and existed_at_base(t)]
    claimed = [(f, t) for f, t in claimed if not (still_there is not None and still_there(f))
               and not (existed_at_base is not None and existed_at_base(t))]
    moves = {(f, t) for f, t in claimed if f in once and t in once and (same_body is None or same_body(f, t))
             and base.classed[f][0] == head.classed[t][0]}
    moved_from, moved_to = {f for f, _ in moves}, {t for _, t in moves}
    for f, t in sorted(p for p in claimed if p not in moves and base.classed[p[0]][0] != head.classed[p[1]][0]):
        problems.append(f"move {f} -> {t} changes the class: that is a retirement plus an addition, not a move")
    head_pairs = {(f, t) for f, t, _r in head.moves}
    problems += [f"move {f} -> {t} is recorded at the merge-base but missing at head - records of earlier changes are "
                 "history and stay in the file" for f, t, _r in base.moves if (f, t) not in head_pairs]
    problems += [f"{t} is recorded as retired at the merge-base but its record is missing at head - records of earlier "
                 "changes are history and stay in the file" for t in sorted(base.retired)
                 if t not in head.retired and t not in head.classed]
    if honoured_base is not None:
        bootstrap = not (base.classed or base.moves or base.retired)
        problems += _base_out_of_sync(honoured, honoured_base, base, head, bootstrap, same_body, still_there,
                                      existed_at_base)
    dropped = [t for t in removed if t not in moved_from]
    fresh = {t for t, why in head.retired.items() if base.retired.get(t) != why}  # a record from an earlier change is history
    unrecorded = [t for t in dropped if t not in fresh]
    problems += [f"{t} is both classed and listed as retired - take the retired record out when a test is classed again"
                 for t in sorted(set(head.classed) & set(head.retired))]
    problems += [f"{t} left the classed set without a record - add it to retired with a written reason, "
                 "or record a move to its new id" for t in unrecorded]
    new = [t for t in added if t not in moved_to]
    if dropped and new:
        problems.append("one change both retires " + ", ".join(dropped) + " and classes " + ", ".join(new)
                        + ": a swap keeps the number and hides the loss - retire in one change, class in another "
                        "(a rename is a move, recorded under moves)")
    for t in sorted(set(head.classed) & set(base.classed)):
        if base.classed[t][0] != head.classed[t][0] and base.classed[t][1] == head.classed[t][1]:
            problems.append(f"{t}: its class changed from {base.classed[t][0]!r} to {head.classed[t][0]!r} "
                            "but the reason was not rewritten")
    warnings = [f"{t} is newly classed: {head.classed[t][1]}" for t in new]
    warnings += [f"{t} left the classed set: {head.retired[t]}" for t in dropped if t in head.retired]
    warnings += [f"{f} -> {t} is a recorded move: {r}" for f, t, r in head.moves if (f, t) in moves]
    return problems, warnings


def _base_out_of_sync(honoured: dict[str, str], honoured_base: dict[str, str], base: Baseline, head: Baseline,
                      bootstrap: bool, same_body: Callable[[str, str], bool] | None = None,
                      still_there: Callable[[str], bool] | None = None,
                      existed_at_base: Callable[[str], bool] | None = None) -> list[str]:
    """A test the code honoured at the merge-base that the base baseline never listed is the one loss ``judge`` cannot
    see from the two baselines alone. It must stay classed at head (same class), or be recorded in THIS change: a fresh
    ``retired`` record, or a move away that passes the same checks as any move (same body, the old id gone, a new id
    that is in the head set with the same class). The base baseline may have been empty (the bootstrap change) or
    merely incomplete (a catalog entry added in an earlier change does not grant it in that change)."""
    where = "bootstrap: no baseline at the merge-base" if bootstrap else "baseline out of sync at the merge-base"

    def moved_away(test: str, label: str) -> bool:
        return any(f == test and (f, t, r) not in base.moves and t in head.classed and head.classed[t][0] == label
                   and not (still_there is not None and still_there(f))
                   and not (existed_at_base is not None and existed_at_base(t))
                   and (same_body is None or same_body(f, t)) for f, t, r in head.moves)

    out = []
    for test, label in sorted(honoured_base.items()):
        if test in base.classed:
            continue
        if honoured.get(test) == label and (test in head.classed and head.classed[test][0] == label or not bootstrap):
            continue
        if test in head.retired and base.retired.get(test) != head.retired[test]:
            continue
        if moved_away(test, label):
            continue
        if bootstrap:
            out.append(f"{test} was honoured as {label!r} at the merge-base ({where}) but the recorded set at head "
                       "neither keeps it nor lists it as retired with a reason, nor records a valid move")
        else:
            out.append(f"{test} was honoured as {label!r} at the merge-base but is missing from the base baseline "
                       f"({where}) and is gone or reclassed at head - record it as retired or as a move in this change")
    return out
