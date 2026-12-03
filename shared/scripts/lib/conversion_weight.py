"""The weight inventory (campaign dfp-generator, unit G5; new behaviour, programme rule P18 weight list, P22).

Lists the plugin's gates, verifiers, checks and hooks (located by the definition's ``enforcement_sources``) and names
each entry's anchor: an FR/AC id, a constitution rule, a required check, or a CODEOWNERS path. An entry with no anchor is
**weight without a promise**. A rule or quality gate is anchored by its rule, so never weight (P22). An entry that serves
several plugins (outside the plugin's root, or a shared script) is listed with ``shared`` and is never ``removable`` from
a single plugin's campaign, and a hook is never removable (keep and write its promise). Ordinary tests are not listed here (P18: they stay anchored to their module).
"""

from __future__ import annotations

import json
import re

from lib.conversion_definition import known_fr_ids
from lib.conversion_weight_sources import entries_for

__all__ = ["codeowners_anchor", "constitution_rules", "weight_inventory"]

_FR_AC = re.compile(r"\bFR-\d+\.\d+(?:[/.]AC\d+)?\b")
_CONVENTIONS = "shared/config/conventions.json"


def _glob_rx(pattern: str) -> re.Pattern:
    anchored = "/" in pattern.rstrip("/")
    core = pattern.strip("/")
    rx = re.escape(core).replace(r"\*\*", "\0").replace(r"\*", "[^/]*").replace("\0", ".*").replace(r"\?", "[^/]")
    return re.compile(("^" if anchored else r"(?:^|.*/)") + rx + r"(?:/.*)?$")


def _specific(pattern: str) -> bool:
    """A named path, not a blanket rule: no wildcard, and a file or a directory below the top level.

    ``shared/``, ``.github/`` and ``plugins/*/scripts/`` put every gate under review; a gate they cover is not thereby promised."""
    if "*" in pattern or "?" in pattern:
        return False
    segs = pattern.strip("/").split("/")
    return len(segs) >= 2 or (not pattern.endswith("/") and "." in segs[-1].lstrip("."))


def codeowners_anchor(text: str, rel: str, plugin_root: str | None = None) -> str | None:
    """The last CODEOWNERS pattern that covers ``rel``, when that pattern names a specific path (:func:`_specific`), else None.

    A pattern that is the plugin's own root, or a directory above it, is a blanket over the whole plugin: no anchor."""
    hit = None
    for line in text.splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and _glob_rx(parts[0]).match(rel):
            hit = parts[0]
    if hit and plugin_root and (plugin_root + "/").startswith(hit.strip("/") + "/"):
        return None
    return hit if hit and _specific(hit) else None


def constitution_rules(view) -> dict[str, list[str]]:
    """``{script path: [rule ids]}`` from the constitution register (empty in a repository without one)."""
    text = view.read(_CONVENTIONS)
    if text is None:
        return {}   # no register here (a customer repository): no constitution anchors
    try:
        rules = json.loads(text)["sections"]["constitution"]["rules"]
        out: dict[str, list[str]] = {}
        for r in rules:
            if not isinstance(r.get("mechanism") or [], list):
                raise TypeError("mechanism is not a list")
            for path in r.get("mechanism") or []:
                out.setdefault(path, []).append(r.get("id", "?"))
    except (ValueError, KeyError, TypeError, AttributeError) as exc:   # present but malformed: a problem, never a silent skip
        raise ValueError(f"{_CONVENTIONS} has no readable constitution register: {exc}") from exc
    return out


def weight_inventory(definition: dict, view, required_checks: set[str] | frozenset[str] = frozenset()) -> dict:
    """``{"entries": [...], "counts": {...}}``; each entry carries ``anchors``, ``weight_without_promise`` and ``removable``."""
    known, spec_seen = known_fr_ids(view)
    rules = constitution_rules(view)
    owners = [t for s in definition["enforcement_sources"] if s["kind"] == "codeowners" for t in [view.read(s["path"])] if t]
    out, entries = [], entries_for(definition, view)
    hook_scripts = {e["script"] for e in entries if e["kind"] == "hook" and e["script"]}   # a hook's script is keep-only under any other kind too
    for e in entries:
        anchors: list[str] = []
        for fr in sorted(set(_FR_AC.findall(e["text"]))):
            if not spec_seen or fr.split("/")[0].split(".AC")[0] in known:
                anchors.append(f"fr:{fr}")
        anchors += [f"constitution:{r}" for r in rules.get(e["script"] or "", [])]
        if e["kind"] == "ci_job" and ({e["name"], *e.get("aliases", [])} & set(required_checks)):
            anchors.append(f"required_check:{sorted({e['name'], *e.get('aliases', [])} & set(required_checks))[0]}")
        for text in owners:
            hit = codeowners_anchor(text, e["script"] or e["source"], definition["plugin_root"])
            if hit:
                anchors.append(f"codeowners:{hit}")
        weight = not anchors
        out.append({"id": e["id"], "kind": e["kind"], "source": e["source"], "name": e["name"], "shared": e["shared"],
                    "anchors": anchors, "weight_without_promise": weight,
                    "removable": weight and not e["shared"] and e["kind"] != "hook" and e["script"] not in hook_scripts})   # a hook is keep-only (brief G7)
    return {"entries": out, "counts": {"entries": len(out), "anchored": sum(not x["weight_without_promise"] for x in out),
                                       "weight_without_promise": sum(x["weight_without_promise"] for x in out),
                                       "shared": sum(x["shared"] for x in out), "removable": sum(x["removable"] for x in out)}}
