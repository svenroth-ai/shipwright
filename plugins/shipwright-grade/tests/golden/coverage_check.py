"""The coverage checks P8a to P8c over ``coverage_map.json`` and the pinned copy of the prose.

(a) every inventory section of class mechanic, ask or judgement names a scenario or says why not;
(b) every fenced command and conditional line of the pinned ``SKILL.md`` names a replayed run or says
why not, and the map names no other line; (c) every criterion of FR-01.18 is judged by an oracle
function and declared by a scenario. Each check returns its problems; ``[]`` is covered.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

from . import GOLDEN_DIR, REPO_ROOT

MAP_PATH = GOLDEN_DIR / "coverage_map.json"
PIN_PATH = GOLDEN_DIR / "pinned_prose" / "SKILL.md.pin"
INVENTORY = REPO_ROOT / ".shipwright/planning/campaigns/dfp-grade-t0/inventory.json"
SPEC = REPO_ROOT / ".shipwright/planning/01-adopted/spec.md"
_COVERED_CLASSES = ("mechanic", "ask", "judgement")
_CONDITIONAL = re.compile(r"(?i)\b(if|when|unless|otherwise|only|without|else|whenever|until|except)\b")
_COMMAND = re.compile(r"^```|^uv run")


def coverage_map() -> dict[str, Any]:
    return json.loads(MAP_PATH.read_text(encoding="utf-8"))


def prose_lines() -> list[str]:
    """The numbers of the pinned prose lines that must be mapped."""
    lines = PIN_PATH.read_text(encoding="utf-8").splitlines()
    return [str(n) for n, line in enumerate(lines, start=1)
            if _CONDITIONAL.search(line) or _COMMAND.search(line)]


def check_p8a(mapping: dict[str, Any], scenario_ids: Iterable[str]) -> list[str]:
    sections = json.loads(INVENTORY.read_text(encoding="utf-8"))["sections"]
    wanted = [s["path"] for s in sections if s["class"] in _COVERED_CLASSES]
    entries, known = mapping["inventory"], set(scenario_ids)
    problems = [f"{p}: names neither a scenario nor a reason" for p in wanted
                if not (entries.get(p, {}).get("scenarios") or entries.get(p, {}).get("not_exercised"))]
    problems += [f"{p}: not a covered inventory section" for p in entries if p not in wanted]
    problems += [f"{p}: unknown scenario {s}" for p, e in entries.items()
                 for s in e.get("scenarios", []) if s not in known]
    return problems


def check_p8b(mapping: dict[str, Any], runs: Iterable[str]) -> list[str]:
    """``runs``: every ``scenario/label`` the harness plays."""
    entries, wanted, known = mapping["lines"], prose_lines(), set(runs)
    problems = [f"line {n}: a command or conditional without an entry" for n in wanted if n not in entries]
    problems += [f"line {n}: no command or conditional there" for n in entries if n not in wanted]
    for number, entry in entries.items():
        if bool(entry.get("replayed")) == bool(entry.get("not_replayed", "").strip()):
            problems.append(f"line {number}: needs replayed runs or a not_replayed reason, one of the two")
        problems += [f"line {number}: unknown run {r}" for r in entry.get("replayed", []) if r not in known]
    return problems


def spec_acs() -> list[str]:
    block = SPEC.read_text(encoding="utf-8").split("### FR-01.18 ", 1)[1].split("\n### FR-", 1)[0]
    return [f"FR-01.18/{ac}" for ac in dict.fromkeys(re.findall(r"\[(AC\d+)\]", block))]


def check_p8c(declared: Iterable[str], judged: Iterable[str]) -> list[str]:
    declared, judged, known = set(declared), set(judged), spec_acs()
    problems = [f"{ac}: no oracle function judges it" for ac in known if ac not in judged]
    problems += [f"{ac}: no scenario asserts it" for ac in known if ac not in declared]
    problems += [f"{ac}: not a criterion of the spec" for ac in sorted((declared | judged) - set(known))]
    return problems
