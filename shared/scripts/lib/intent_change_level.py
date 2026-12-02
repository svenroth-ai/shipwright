"""The LEVEL of a change, decided by code from the diff (campaign intent-pyramid U2c, brief sections 4 and 6a).

Four levels, highest wins: ``none`` (no requirement text moved), ``fr_ac`` (a ``spec.md`` or the recorded spec impact
names FRs), ``cap_scn`` (a capability or key scenario of ``intent.md`` was added, reworded or removed) and ``intent``
(the intent text or a non-goal changed). Only the human-owned levels (``cap_scn``, ``intent``) need the person: the
changed elements that still exist are named in ``needs_question`` (the U2a2 builder's ``--diff`` mode builds that question),
a removed element in ``removed`` (the builder has nothing to ask about it; F11 still wants a record naming it).

A status flip with the same text is not a change of the element (``element_hash`` ignores the status). A project with no
``intent.md`` on either side has no human-owned level: the answer says ``intent_md: not applicable`` and the level comes
from the specs alone. Pure over parsed documents; :func:`old_intent_from_ref` is the one place that reads git.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from lib.intent_confirmation import element_hash, elements_of
from lib.intent_parser import INTENT_RELPATH, parse_intent

LEVELS = ("none", "fr_ac", "cap_scn", "intent")
_KIND_LEVEL = {"INT": "intent", "NG": "intent", "CAP": "cap_scn", "SCN": "cap_scn"}
_REF_BAD = re.compile(r"^-")


class RefUnresolved(ValueError):
    """``--base-ref`` is not a commit of this repository (a repo with no remote has no ``origin/<default>``)."""


def _level_of(eid: str) -> str:
    return _KIND_LEVEL.get(eid.split("-")[0], "intent")


def element_changes(old_doc: dict | None, doc: dict | None) -> list[dict]:
    """Every element whose id, name or text differs between the two documents: ``{id, change, level, was_confirmed}``."""
    old = {e["id"]: e for e in elements_of(old_doc)} if old_doc else {}
    new = {e["id"]: e for e in elements_of(doc)} if doc else {}
    out = []
    for eid in sorted({*old, *new}):
        if eid not in old:
            change = "added"
        elif eid not in new:
            change = "removed"
        elif element_hash(old[eid]) != element_hash(new[eid]):
            change = "changed"
        elif old[eid]["status"] == "confirmed" and new[eid]["status"] != "confirmed":
            change = "demoted"             # the same text, no longer confirmed: what the human decided moved
        else:
            continue
        out.append({"id": eid, "change": change, "level": _level_of(eid),
                    "was_confirmed": bool(old.get(eid) and old[eid]["status"] == "confirmed"),
                    "status": new[eid]["status"] if eid in new else None})
    return out


def spec_changed(paths: list[str]) -> bool:
    """True when a changed path is a product ``spec.md`` under the planning folder (an iterate's own spec and fixtures are not)."""
    for raw in paths:
        p = raw.replace("\\", "/")
        if p.startswith(".shipwright/planning/") and p.rsplit("/", 1)[-1] == "spec.md" and "/iterate/" not in "/" + p:
            return True
    return False


def classify(old_doc: dict | None, doc: dict | None, *, spec_touched: bool = False, fr_ids: tuple[str, ...] = ()) -> dict:
    """The change level and the elements that need a question. ``spec_touched`` / ``fr_ids``: the spec side of the diff."""
    changes = element_changes(old_doc, doc)
    level = "fr_ac" if spec_touched or fr_ids else "none"
    for ch in changes:
        if LEVELS.index(ch["level"]) > LEVELS.index(level):
            level = ch["level"]
    applicable = old_doc is not None or doc is not None
    return {
        "level": level,
        "intent_md": "applicable" if applicable else "not applicable (no intent declared)",
        "elements": changes,
        # an element added as `assumption` needs no question (the brief lets an agent add one); everything else that still exists does
        "needs_question": [c["id"] for c in changes if c["change"] not in ("removed", "demoted")
                           and not (c["change"] == "added" and c["status"] == "assumption")],
        "demoted": [c["id"] for c in changes if c["change"] == "demoted"],
        "removed": [c["id"] for c in changes if c["change"] == "removed"],
        "spec_changed": bool(spec_touched or fr_ids),
    }


def _git(root: Path, *argv: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-c", "core.quotePath=false", "-C", str(root), *argv], capture_output=True, text=True, encoding="utf-8", timeout=30, check=False)
    except subprocess.SubprocessError as exc:
        raise ValueError(f"git did not answer ({type(exc).__name__})") from exc


def old_intent_from_ref(root: Path, ref: str) -> dict | None:
    """The parsed ``intent.md`` at ``ref``; ``None`` for a real commit that has no such file; ``ValueError`` otherwise."""
    if _REF_BAD.match(ref) or _git(root, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").returncode != 0:
        raise RefUnresolved(f"--base-ref {ref!r} is not a commit of this repository")
    listed = _git(root, "ls-tree", "--name-only", ref, "--", INTENT_RELPATH)
    if listed.returncode != 0:
        raise ValueError(f"git could not list {ref!r}")
    if not listed.stdout.strip():
        return None
    shown = _git(root, "show", f"{ref}:{INTENT_RELPATH}")
    if shown.returncode != 0:
        raise ValueError(f"git could not read {INTENT_RELPATH} at {ref!r}")
    return parse_intent(shown.stdout)


def changed_paths(root: Path, ref: str) -> list[str]:
    """Paths that differ between ``ref`` and the working tree, plus untracked files (a new spec is a spec change)."""
    diff = _git(root, "diff", "--name-only", ref, "--")
    other = _git(root, "ls-files", "--others", "--exclude-standard")
    if diff.returncode != 0 or other.returncode != 0:
        raise ValueError("git could not list the changed paths")
    return sorted({*diff.stdout.split("\n"), *other.stdout.split("\n")} - {""})


__all__ = ["LEVELS", "RefUnresolved", "changed_paths", "classify", "element_changes", "old_intent_from_ref", "spec_changed"]
