"""Who approved a change to a frozen file (iterate frozen-file-authority).

A frozen plugin (today: changelog) keeps ``approved_deltas.json``: one entry per approved change of a locked file. The freeze check
(``shared/testkit/golden_trace.py``) accepts an entry whose ``approver`` and ``date`` are not empty and never reads the text, so
the approval was a sentence the run wrote about itself. Every NEW entry now also carries ``authority = {kind, ref}`` and code
resolves it against something that existed BEFORE the unit. Pure functions; the git reads sit in the verifier that calls these.

Class of a change, by code, from the path of the frozen file and the other paths of the diff:

1. ``prose``: a skill or reference text, and no trace, promise lock or scenario of the SAME plugin moves with it. The iterate itself
   is the authority (``kind: iterate``, ``ref`` = this run id). A prose pin is not prose: the pins are the replay's oracle.
2. ``behaviour``: traces, scenarios, pins, tests and harness code that is not a guard. Needs a decision made before the unit:
   ``brief_decision`` (a ``FC-nn`` row of the frozen-changes table of a brief on the base commit), ``iterate_confirmation`` (this
   run's AC record holds an operator-confirmed ``change`` or ``remove`` that was answered by the operator or inline; never in an
   unattended unit, where the AC mode is ``auto`` and every change passes unconfirmed), or ``chat`` (an exception with a ``reason``; listed in the report).
3. A change that contradicts a confirmed intent element is not decided here: the intent change level and the F11 guard for confirmed
   elements (U2c) own it.
4. ``guard``: the freeze test, the lock writer, the freeze harness, the lock files, the deltas file, and what decides whether the
   freeze test runs at all (pytest config and conftests). Never automatic: a changed guard file needs an entry for ITS path with
   ``chat`` and a ``reason``, also when the lock was simply re-pinned and no hash entry was needed.

Limit, stated: ``chat``, the quoted ``approver`` and the AC record are text the run wrote or a guard against accident. This module
makes the other kinds checkable and the exceptions countable; CODEOWNERS and the PR review stay the backstop.
"""

from __future__ import annotations

import fnmatch
import re
from typing import Any, Callable, Mapping, Sequence

__all__ = ["DELTAS_NAME", "KINDS", "classify", "delta_problems", "guard_problems", "inline_only", "new_deltas", "parse_frozen_changes", "render_report", "unapproved_edits"]

KINDS = ("iterate", "brief_decision", "iterate_confirmation", "chat")
DELTAS_NAME = "approved_deltas.json"
_GUARD_NAMES = frozenset({
    "golden_trace.py", "golden_lock.py", "promise_lock.py", "promise_hash.py", "test_trace_freeze.py", "test_golden_driver_freeze.py",
    "golden.lock.json", "promise.lock.json", DELTAS_NAME, "conftest.py", "test_scenario_index.py", "test_promises_meta.py", "pytest.ini", "tox.ini", "setup.cfg",
})
_GUARD_GLOBS = ("plugins/*/pyproject.toml",)   # addopts and testpaths decide whether the freeze test runs at all
_MOVES_BEHAVIOUR = (".trace.json", "promise.lock.json", "scenarios.json", "promise_list.json")
_FC_ROW = re.compile(r"^\|\s*(FC-\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|")
_BRIEF_PATH = re.compile(r"^\.shipwright/planning/campaigns/[A-Za-z0-9._-]+-BRIEF\.md$")


def _norm(path: object) -> str:
    return str(path or "").replace("\\", "/")


def scope(path: str) -> str:
    """``plugins/<name>`` for a plugin file, else ``""``: a trace of another plugin does not move this plugin's prose."""
    parts = path.split("/")
    return "/".join(parts[:2]) if parts[0] == "plugins" and len(parts) > 2 else ""


def classify(path: object, changed_paths: Sequence[str]) -> str:
    """``"guard"`` | ``"prose"`` | ``"behaviour"`` for one frozen file of the diff."""
    p = _norm(path)
    if p.rsplit("/", 1)[-1] in _GUARD_NAMES or any(fnmatch.fnmatchcase(p, g) for g in _GUARD_GLOBS):
        return "guard"
    if "/skills/" in p and p.endswith(".md"):
        same = [c for c in map(_norm, changed_paths) if c.endswith(_MOVES_BEHAVIOUR) and scope(c) == scope(p)]
        if not same:
            return "prose"
    return "behaviour"


def parse_frozen_changes(brief_text: str) -> dict[str, dict[str, str]]:
    """``{FC-nn: {unit, files, decision}}`` from the table rows ``| FC-nn | unit | file globs (comma) | decision ref |``.

    A row inside a code fence is an example, not a decision, and is skipped.
    """
    rows: dict[str, dict[str, str]] = {}
    fenced = False
    for line in (brief_text or "").splitlines():
        text = line.strip()
        if text.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        m = None if fenced else _FC_ROW.match(text)
        if m:
            rows[m.group(1)] = {"unit": m.group(2).strip(), "files": m.group(3).strip(), "decision": m.group(4).strip()}
    return rows


def new_deltas(base: Sequence[Mapping[str, Any]], head: Sequence[Mapping[str, Any]]) -> list[dict]:
    """The entries of ``head`` that ``base`` does not hold (an entry is the same when every key is equal)."""
    old = [dict(d) for d in base if isinstance(d, Mapping)]
    return [dict(d) for d in head if isinstance(d, Mapping) and dict(d) not in old]


def _brief_problem(auth: Mapping[str, Any], delta: Mapping[str, Any], read_base: Callable[[str], str | None], unit: str) -> str | None:
    path, _, fc = str(auth.get("ref") or "").partition("#")
    if not path or not fc:
        return "brief_decision ref must read '<brief path>#FC-nn'"
    if not _BRIEF_PATH.match(path):
        return f"{path} is not a campaign brief (.shipwright/planning/campaigns/<name>-BRIEF.md; findings and iterate files are written by runs, not approved)"
    text = read_base(path)
    if text is None:
        return f"brief {path} is not on the base commit: a decision made inside the unit is no decision before it"
    row = parse_frozen_changes(text).get(fc)
    if row is None:
        return f"{fc} is not a row of the frozen-changes table of {path} at the base commit"
    target = _norm(delta.get("scenario"))
    if not any(fnmatch.fnmatchcase(target, g.strip().strip("`")) for g in row["files"].split(",") if g.strip()):
        return f"{fc} does not name {target} (it names: {row['files']})"
    if row["unit"] not in ("*", unit):
        return f"{fc} belongs to unit {row['unit']}, this run is unit '{unit or 'none'}'"
    return None


def _confirmation_problem(run_id: str, ac_records: Sequence[Mapping[str, Any]], unattended: bool) -> str | None:
    if unattended:
        return "an unattended unit runs the AC mode auto, where every change passes unconfirmed: use brief_decision"
    last = ac_records[-1] if ac_records else {}
    items, decisions = last.get("items") or [], last.get("decisions") or []
    for i, it in enumerate(items):
        if not (isinstance(it, Mapping) and it.get("kind") in ("change", "remove") and it.get("decided_by") == "operator" and it.get("confirmed") is True):
            continue
        via = decisions[i].get("answered_via") if i < len(decisions) and isinstance(decisions[i], Mapping) else None
        if via in ("operator", "inline"):
            return None
    return f"the AC record of {run_id} holds no operator-confirmed change or remove item answered by the operator or inline"


def inline_only(ac_records: Sequence[Mapping[str, Any]]) -> bool:
    """True when the confirmed change/remove items rest on answers typed in the chat, none on the signed operator channel."""
    last = ac_records[-1] if ac_records else {}
    items, decisions = last.get("items") or [], last.get("decisions") or []
    via = [decisions[i].get("answered_via") for i, it in enumerate(items)
           if isinstance(it, Mapping) and it.get("kind") in ("change", "remove") and it.get("confirmed") is True and i < len(decisions) and isinstance(decisions[i], Mapping)]
    return "operator" not in via and "inline" in via


def delta_problems(delta: Mapping[str, Any], *, run_id: str, changed_paths: Sequence[str], read_base: Callable[[str], str | None],
                   ac_records: Sequence[Mapping[str, Any]] = (), unit: str = "", unattended: bool = False) -> list[str]:
    """Everything wrong with the authority of ONE new delta; ``[]`` when it resolves."""
    target = _norm(delta.get("scenario"))
    auth = delta.get("authority")
    if not isinstance(auth, Mapping) or auth.get("kind") not in KINDS or not str(auth.get("ref") or "").strip():
        return [f"{target}: a new delta needs authority {{kind, ref}} with kind one of {', '.join(KINDS)}"]
    kind, ref, cls = auth["kind"], str(auth["ref"]).strip(), classify(target, changed_paths)
    reason = str(auth.get("reason") or "").strip()
    out: list[str] = []
    if cls == "guard":
        if kind != "chat" or not reason:
            out.append(f"{target}: a change of the guard itself is never automatic: kind chat with the operator's explicit words as reason")
        return out
    if kind == "chat":
        return [] if reason else [f"{target}: kind chat is an exception and needs a reason"]
    if kind == "iterate":
        if cls != "prose":
            out.append(f"{target}: kind iterate covers prose that moves no trace, promise or scenario; this is {cls}")
        elif ref != run_id:
            out.append(f"{target}: kind iterate names this run ({run_id}), not {ref}")
        return out
    if kind == "brief_decision":
        msg = _brief_problem(auth, delta, read_base, unit)
    elif kind == "iterate_confirmation":
        msg = _confirmation_problem(run_id, ac_records, unattended) if ref == run_id else f"iterate_confirmation names this run ({run_id}), not {ref}"
    else:
        msg = None
    return [f"{target}: {msg}"] if msg else out


def guard_problems(touched: Sequence[str], new: Sequence[Mapping[str, Any]]) -> list[str]:
    """Each changed guard file needs a NEW entry for its own path with kind ``chat`` and a reason (a re-pin writes no hash entry)."""
    covered = {_norm(d.get("scenario")) for d in new
               if isinstance(d.get("authority"), Mapping) and d["authority"].get("kind") == "chat" and str(d["authority"].get("reason") or "").strip()}
    return [f"{p}: a guard file changed (or entries left the deltas file) with no operator entry for it: a re-pin or a lock rewrite needs a delta "
            "for this path, kind chat, with the operator's own words as reason" for p in sorted({_norm(t) for t in touched}) if p not in covered]


def render_report(rows: Sequence[tuple[Mapping[str, Any], str]]) -> list[str]:
    """One line per delta: ``file | class | kind ref``; exceptions (chat, guard, an answer typed in the chat) are marked so a reader sees them first."""
    lines = []
    for delta, cls in rows:
        auth = delta.get("authority") if isinstance(delta.get("authority"), Mapping) else {}
        kind, ref = auth.get("kind", "none"), auth.get("ref", "")
        mark = "EXCEPTION " if kind in ("chat", "none") or cls == "guard" or auth.get("inline") else ""
        lines.append(f"{mark}{_norm(delta.get('scenario'))} | {cls} | {kind} {ref}".rstrip())
    return sorted(lines, key=lambda s: (not s.startswith("EXCEPTION"), s))


def unapproved_edits(new_hashes: Mapping[str, str | None], entries: Mapping[str, Sequence[Mapping[str, Any]]]) -> list[str]:
    """A frozen file whose head content no entry approves. ``new_hashes``: path -> sha256 at head (``None`` = deleted);
    ``entries``: path -> the head entries of its deltas file. Independent of pytest: a run cannot switch this check off."""
    out = []
    for path, now in sorted(new_hashes.items()):
        if now is None:
            out.append(f"{path}: a frozen file is deleted")
        elif not any(isinstance(e, Mapping) and _norm(e.get("scenario")) == path and e.get("after") == now for e in entries.get(path, ())):
            out.append(f"{path}: a frozen file changed and no approved delta names this content (after = {now[:12]}...): the freeze test is not the only check")
    return out
