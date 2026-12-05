"""The drift sweep of ``release.py prepare`` (intent pyramid U6c): information next to the other notices, never a gate.

An acceptance criterion that talks about something other than the requirement it sits under is drift; the code layers of the
drift check find it (``shared/scripts/tools/intent_drift_sweep.py``, read-only). A release is a natural moment to look: the
sweep runs once in ``prepare``, its answer goes into the JSON as ``drift_sweep`` and, when it routed requirements or could not
run, into ``notices``. It writes nothing, never changes the exit code, the version or the entries, and a fault of the sweep is
``unavailable`` (the release goes on). The tool is run as a process through the injected runner, like every other call of
``prepare``, so this plugin imports nothing from the compliance plugin.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .release_runner import Recorder, uv_script

KEY = "drift-sweep"
TIMEOUT = 180  # seconds; the sweep reads the specs and test files once, a slow disk must not stall a release for the default 600
SWEEP_VERSION = 1  # the answer shape this module reads; shared/scripts/tools/intent_drift_sweep.py prints the same number
_STATUSES = ("ok", "skipped", "unavailable")
_IDS_SHOWN = 8
_DETAIL_CAP = 600


def _unavailable(why: str) -> dict[str, Any]:
    return {"status": "unavailable", "routed": [], "detail": why, "intent": "none"}


def _object(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):  # RecursionError: JSON nested deeper than the interpreter allows
        return {}
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> bool:
    """A string the release can print: JSON ``\\ud800`` decodes to a lone surrogate, which ``release.py``'s strict UTF-8 output would
    refuse with a traceback after the run state was saved. An answer holding one is not trusted (``unavailable``), not repaired."""
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def run(rec: Recorder, shared: Path, root: Path) -> dict[str, Any]:
    """The sweep's answer, shape-checked. Anything but a well-formed answer is ``unavailable``, never an exception."""
    done = rec.run(KEY, uv_script(shared / "scripts" / "tools" / "intent_drift_sweep.py", "--project-root", str(root)), timeout=TIMEOUT)
    out = _object(done.stdout)
    routed, detail = out.get("routed"), out.get("detail")
    version = out.get("sweep_version")
    if (done.exit != 0 or type(version) is not int or version != SWEEP_VERSION  # `is int`: neither true nor 1.0 is version 1
            or out.get("status") not in _STATUSES or out.get("intent") not in ("declared", "none")
            or not _text(detail) or not isinstance(routed, list) or not all(_text(r) for r in routed)):
        return _unavailable(f"the drift sweep gave no usable answer (exit {done.exit})")
    return {"status": out["status"], "routed": routed, "detail": detail[:_DETAIL_CAP], "intent": out["intent"]}


def notices(sweep: dict[str, Any]) -> list[str]:
    """What the operator sees: the routed requirements, or that the sweep could not run. A clean or skipped sweep says nothing."""
    if sweep["status"] == "unavailable":
        return [f"Notice: the drift sweep could not run ({sweep['detail']}); the release goes on without it"]
    routed = sweep["routed"]
    if not routed:
        return []
    shown = ", ".join(routed[:_IDS_SHOWN]) + (f" and {len(routed) - _IDS_SHOWN} more" if len(routed) > _IDS_SHOWN else "")
    return [f"Notice: drift sweep (information, never a gate): the criteria of {len(routed)} requirement(s) talk about something "
            f"other than the requirement itself: {shown}. Nothing was changed; the audit's check I11 holds the evidence."]
