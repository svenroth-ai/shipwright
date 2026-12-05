"""Project-phase check: the intent exists before the requirements and every requirement hangs under it (intent pyramid U4).

The elicitation order is intent, non-goals, capabilities, scenarios, then FRs and ACs (``requirement-elicitation.md`` section 0).
This check reads the finished phase: a Full Application project with FRs must hold a parseable ``.shipwright/planning/intent.md``,
every live FR must name an existing capability, every capability needs an FR and a scenario path through it. These are the
rules P1-P3 of audit group P in their shortest form (that group reports the full set, advisory); here they are a WARNING until the
gate turns blocking (U11), so a project already under way is never turned red by an upgrade. Extension scope and a project with no
FR rows are "not applicable".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import shipwright_paths as _sp  # noqa: E402
from lib.intent_page import load_context  # noqa: E402
from lib.intent_parser import INTENT_RELPATH, read_intent  # noqa: E402

from .common import CheckResult, Severity  # noqa: E402

__all__ = ["CHECK_NAME", "check_intent_first"]

CHECK_NAME = "intent before requirements"
_SHOW = 5


def _scope(project_root: Path) -> str | None:
    path = _sp.path("project_config", project_root)
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("scope")
    except (OSError, ValueError, AttributeError):
        return None


def _scope_or_none(project_root: Path) -> str | None:
    """The project scope; a root whose layout cannot be resolved is 'not applicable' (an advisory check never stops a phase)."""
    try:
        return _scope(project_root)
    except _sp.LayoutError:
        return None


def _warn(detail: str) -> CheckResult:
    return CheckResult(CHECK_NAME, False, detail, severity=Severity.WARNING.value, strict_exempt=True)      # rollout transition until U11: an upgrade never reds --strict


def _list(items: list[str]) -> str:
    return ", ".join(items[:_SHOW]) + (f" (+{len(items) - _SHOW} more)" if len(items) > _SHOW else "")


def check_intent_first(project_root: Path) -> CheckResult:
    if _scope_or_none(project_root) != "full_app":
        return CheckResult(CHECK_NAME, True, "not applicable: not a Full Application project")
    ctx = load_context(project_root)
    if not ctx.frs:
        return CheckResult(CHECK_NAME, True, "not applicable: no requirements written yet")
    try:
        doc = read_intent(project_root)
    except (ValueError, OSError) as exc:
        return _warn(f"{INTENT_RELPATH} does not parse: {str(exc)[:160]}")
    if doc is None:
        return _warn(f"{INTENT_RELPATH} is missing but {len(ctx.frs)} requirements exist: the intent comes first")
    caps = [c["id"] for c in doc["capabilities"]]
    scns = {s["id"] for s in doc["scenarios"]}
    cap_of = {fr.id: fr.cap for fr in ctx.frs}
    problems = []
    if not caps:
        problems.append("no capability declared")
    loose = [fr.id for fr in ctx.frs if fr.cap not in caps]
    if loose:
        problems.append(f"requirement(s) naming no existing capability: {_list(loose)}")
    unknown = sorted({scn for scn, _frs in ctx.paths if scn not in scns})
    if unknown:
        problems.append(f"scenario path(s) naming a scenario intent.md does not have: {_list(unknown)}")
    reached = {cap_of[f] for scn, frs in ctx.paths if scn in scns for f in frs if f in cap_of}
    bare = [c for c in caps if not any(cap == c for cap in cap_of.values())]
    if bare:
        problems.append(f"capability(ies) without a requirement: {_list(bare)}")
    unreached = [c for c in caps if c not in bare and c not in reached]
    if unreached:
        problems.append(f"capability(ies) without a scenario path: {_list(unreached)}")
    if problems:
        return _warn("; ".join(problems))
    return CheckResult(CHECK_NAME, True, f"{len(caps)} capabilities, {len(scns)} scenarios, {len(ctx.frs)} requirements, all linked")
