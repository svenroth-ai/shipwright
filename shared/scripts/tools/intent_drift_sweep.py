#!/usr/bin/env python3
"""The drift sweep: which requirements have acceptance criteria that talk about something else (intent pyramid U6c).

    uv run shared/scripts/tools/intent_drift_sweep.py --project-root <path>

Read-only and advisory. It runs the code layers of the drift check (D1 per requirement, D2 per criterion, D3 one finding per
requirement with the I10 evidence attached; ``plugins/shipwright-compliance/scripts/audit/group_i_drift.py``, the same code the
audit's check I11 runs) and prints one JSON object. It writes no file, records no audit run and never changes the exit
code of anything: a release (``release.py prepare``) reads it as information.

Output keys: ``sweep_version`` (1), ``status`` (``ok``: the sweep ran; ``skipped``: it ran and could not read the requirements,
``detail`` says why; ``unavailable``: the sweep itself could not start), ``routed`` (requirement ids), ``detail`` (the audit's
own sentence), ``intent`` (``declared`` when ``.shipwright/planning/intent.md`` exists, else ``none``: without it the capability
and non-goal part of D2 is not applicable, the detail says so).

Exit codes: 0 always for a project root that exists (the answer is in ``status``), 2 for a missing project root.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # read-only: importing the compliance modules must not leave __pycache__ beside them

_ROOT = Path(__file__).resolve().parents[3]
_INTENT_RELPATH = ".shipwright/planning/intent.md"  # lib.intent_parser.INTENT_RELPATH; not imported, so a half-synced cache cannot break the tool
SWEEP_VERSION = 1


_BROKEN = "I11 broken"  # group_i_drift's own prefix for a fault inside the check (as opposed to "could not read": nothing to examine)


def _declared(root: Path) -> bool:
    """The grade's rule (``intent_note``): a regular file inside the project; a directory or a symlink that leaves it does not count."""
    path = root / _INTENT_RELPATH
    try:
        return path.resolve().is_relative_to(root.resolve()) and path.is_file()
    except (OSError, RuntimeError, ValueError):  # RuntimeError: a symlink loop on Python 3.10-3.12
        return False


def _result(status: str, detail: str, routed: list[str], root: Path) -> dict:
    return {"sweep_version": SWEEP_VERSION, "status": status, "routed": routed, "detail": detail,
            "intent": "declared" if _declared(root) else "none"}


def classify(status: str, detail: str) -> str:
    """``ok`` for a finished check, ``skipped`` when there was nothing to read, ``unavailable`` when the check itself broke.

    A fault inside I11 reaches this tool as a skip whose detail starts with ``I11 broken``; reading it as ``skipped`` (silent in a
    release) would make a half-synced install look like a project without requirements."""
    if status == "pass":
        return "ok"
    return "unavailable" if detail.startswith(_BROKEN) else "skipped"


_COMPLIANCE = "shipwright-compliance"
_MARKER = ("scripts", "audit", "group_i_drift.py")


def compliance_plugin(base: Path) -> Path:
    """The compliance plugin next to the shared tree ``base``/shared, in the layouts ``release_paths`` names (unlike it, no
    preference for the calling plugin's own version): checkout and the cache's mirror (``plugins/``), the Codex bundle (``origin/``), the installed cache
    (``shipwright-compliance/<version>``, newest first). The first candidate that holds the audit's drift module wins; when none
    does, the checkout path comes back and the import says what is missing."""
    candidates = [base / "plugins" / _COMPLIANCE, base / "origin" / _COMPLIANCE]
    installed = base / _COMPLIANCE
    if installed.is_dir():
        candidates += sorted((v for v in installed.iterdir() if v.is_dir() and not (v / ".orphaned_at").exists()),
                             key=lambda v: tuple(int(n) for n in re.findall(r"\d+", v.name)), reverse=True)
    return next((c for c in candidates if c.joinpath(*_MARKER).is_file()), candidates[0])


def sweep(root: Path) -> dict:
    """The sweep over ``root``. Never raises: a fault is ``status: "unavailable"`` with its type, never a traceback."""
    try:
        plugin = compliance_plugin(_ROOT)
        if str(plugin) not in sys.path:
            sys.path.insert(0, str(plugin))
        from scripts.audit.group_i_clusters import splittable_full
        from scripts.audit.group_i_drift import drift_sweep
        _status, _detail, i10_evidence = splittable_full(root)
        status, detail, routed = drift_sweep(root, i10_evidence)
    except Exception as exc:  # noqa: BLE001 - advisory: a broken sweep must never stop a release
        return _result("unavailable", f"the drift sweep could not run: {type(exc).__name__}: {str(exc)[:120]}", [], root)
    return _result(classify(status, detail), detail, list(routed), root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only drift sweep over a project's requirement criteria.")
    parser.add_argument("--project-root", required=True)
    args = parser.parse_args(argv)
    root = Path(args.project_root).resolve()
    if not root.is_dir():
        print(f"intent_drift_sweep: no such project root: {root.name}", file=sys.stderr)
        return 2
    print(json.dumps(sweep(root)))  # ASCII-only on purpose: a Windows pipe writes the locale code page, the release reads UTF-8
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
