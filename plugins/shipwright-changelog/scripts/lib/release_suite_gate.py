"""The release suite gate of ``release.py prepare`` (intent pyramid U8c): no release while a key scenario is red.

Shipwright's own release runs one deterministic test per key scenario of ``intent.md`` (``shared/scripts/tools/run_release_suite.py``)
before the version is chosen and anything is written. The tool is run as a process through the injected runner, like every other
call of ``prepare``, so this plugin imports nothing from the tests it guards.

* **Applicable only to a project that has the suite** (``shared/config/scenario_selection.json``); every other project is untouched
  and no command runs, so a consumer's release behaves as before.
* **A gate, not information** (unlike the drift sweep): a red scenario, a scenario that timed out, bindings that disagree with the
  intent and a suite that could not run at all each stop ``prepare`` with a message that names the scenario. A gate that passes
  when it is broken would be worth nothing, so an unusable answer is red as well.
* **Slower than the budget is red** (``release_suite.budget_minutes`` of the config, 30): the tool kills what is still running at the
  deadline and names it. The way out is knowing and recorded: ``prepare --skip-release-suite "<reason>"``.
* **Offline**: the tool runs the tests without secrets, ``gh`` pointed at a dead host and ``uv --offline``; this module adds nothing
  that reaches the network.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .release_runner import Recorder, uv_script

KEY = "release-suite"
CONFIG_REL = "shared/config/scenario_selection.json"
SUITE_VERSION = 1  # the answer shape this module reads; shared/scripts/tools/run_release_suite.py prints the same number
DEFAULT_BUDGET_MINUTES = 30.0
MAX_BUDGET_MINUTES = 1440.0  # the same bound as run_release_suite.py: a larger value falls back to the default
MARGIN_MINUTES = 10.0  # the runner waits this long beyond the suite's own deadline before it gives up on the tool
_STATUSES = ("passed", "failed", "inconsistent", "not_applicable")


def applicable(root: Path) -> bool:
    return (root / CONFIG_REL).is_file()


def _budget(root: Path) -> float:
    try:
        value = float(json.loads((root / CONFIG_REL).read_text(encoding="utf-8")).get("release_suite", {}).get("budget_minutes", DEFAULT_BUDGET_MINUTES))
    except (OSError, ValueError, AttributeError, TypeError):
        return DEFAULT_BUDGET_MINUTES
    return value if math.isfinite(value) and 0 < value <= MAX_BUDGET_MINUTES else DEFAULT_BUDGET_MINUTES


def _object(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return {}
    return value if isinstance(value, dict) else {}


def run(rec: Recorder, shared: Path, root: Path, skip_reason: str | None = None) -> dict[str, Any] | None:
    """``None`` when the project has no suite. Else ``{status, detail, failed, minutes}``; ``status`` is one of ``passed``,
    ``failed``, ``inconsistent``, ``unavailable`` (the tool gave no usable answer), ``skipped`` (the operator said so, with a reason)."""
    if not applicable(root):
        return None
    if skip_reason:
        return {"status": "skipped", "detail": f"skipped on the operator's word: {skip_reason}", "failed": [], "minutes": 0.0, "reason": skip_reason}
    budget = _budget(root)
    done = rec.run(KEY, uv_script(shared / "scripts" / "tools" / "run_release_suite.py", "--project-root", str(root), "--json"),
                   timeout=(budget + MARGIN_MINUTES) * 60)
    out = _object(done.stdout)
    failed, detail = out.get("failed"), out.get("detail")
    if (out.get("suite_version") != SUITE_VERSION or type(out.get("suite_version")) is not int or out.get("status") not in _STATUSES
            or not isinstance(detail, str) or not isinstance(failed, list) or not all(isinstance(s, str) for s in failed)):
        tail = (done.stderr or done.stdout).strip()[-300:]
        return {"status": "unavailable", "failed": [], "minutes": 0.0,
                "detail": f"the release suite gave no usable answer (exit {done.exit})" + (f": {tail}" if tail else "")}
    status = out["status"]
    rows = out.get("scenarios")
    if status == "passed" and (failed or not isinstance(rows, list) or not rows
                               or not all(isinstance(r, dict) and r.get("status") == "passed" for r in rows)):
        status = "unavailable"  # a green answer must show every scenario it ran, all green: an empty or mixed list proves nothing
    if status == "not_applicable" or (done.exit != 0 and status == "passed"):
        status = "unavailable"  # applicable() said yes: a tool that says no, or an exit code that disagrees with the answer, is no green
    minutes = out.get("minutes") if isinstance(out.get("minutes"), (int, float)) else 0.0
    return {"status": status, "detail": detail[:600], "failed": failed, "minutes": minutes,
            "unbound": sorted(out["unbound"]) if isinstance(out.get("unbound"), dict) else [], "head": out["head"] if isinstance(out.get("head"), str) else "", "dirty": out["dirty"] if isinstance(out.get("dirty"), bool) else None}


def refusal(suite: dict[str, Any] | None) -> str | None:
    """The message that stops ``prepare`` (naming the scenarios), or ``None`` when the release may go on."""
    if suite is None or suite["status"] in ("passed", "skipped"):
        return None
    named = f" Scenarios: {', '.join(suite['failed'])}." if suite["failed"] else ""
    return (f"Release stopped: the key-scenario release suite is not green ({suite['detail']}).{named} Fix it and run prepare again; "
            "to release anyway, knowingly: prepare --skip-release-suite \"<reason>\" (recorded in the run state).")


def notices(suite: dict[str, Any] | None) -> list[str]:
    if suite is None:
        return []
    if suite["status"] == "skipped":
        return [f"Notice: the key-scenario release suite was skipped: {suite['reason']}"]
    unbound = suite.get("unbound") or []
    return [f"Notice: key-scenario release suite: {suite['detail']}"] + ([f"Notice: scenarios without a release test: {', '.join(unbound)}"] if unbound else [])
