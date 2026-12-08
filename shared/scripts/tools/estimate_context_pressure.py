#!/usr/bin/env python3
"""Estimate context window pressure from the measured exchange count, on demand.

Reads the CURRENT session's context-cost summary (context-cost-meter,
``.shipwright/compliance/context-cost/<session_id>.json``, written by the
``track_context_cost.py`` Stop hook) and compares its call count with the
mode's threshold. No skill pauses on this figure; it is a report.

The former tool-call counter source is retired (harness audit 2026-12-08, F5).
``--counter-file`` is still accepted, because a session that loaded the old
build skill still passes it: the answer is then always "no checkpoint".

Usage:
    uv run estimate_context_pressure.py [--threshold <n>] [--mode <mode>]

Modes:
    builder (default): threshold 120
    orchestrator:      threshold 300

Output (JSON):
    {"tool_calls": 142, "threshold": 120, "recommend_checkpoint": true, "mode": "builder",
     "source": "context-cost", "cost_usd": 4.12, "cost_complete": true, "no_data": false}
"""

import argparse
import json
import os
import sys
from pathlib import Path


MODE_THRESHOLDS = {
    "builder": 120,
    "orchestrator": 300,
}


def _resolve_project_root() -> Path:
    """Resolve the project root via ``resolve_project_root()``, which
    auto-descends into a managed subdirectory (F10), else env/cwd."""
    try:
        shared_scripts = str(Path(__file__).resolve().parent.parent)
        if shared_scripts not in sys.path:
            sys.path.insert(0, shared_scripts)
        from lib.project_root import resolve_project_root  # noqa: PLC0415

        return resolve_project_root()
    except (ImportError, ValueError):
        env_root = os.environ.get("SHIPWRIGHT_PROJECT_ROOT")
        return Path(env_root) if env_root else Path.cwd()


def estimate_pressure_context_cost(project_root: Path, threshold: int, mode: str = "builder") -> dict:
    """Read the CURRENT session's context-cost summary and compute pressure.

    Session-scoped, not run-scoped: a context window resets per Claude Code
    session, not per iterate run (a resumable run can span several
    sessions), so this reads only ``<SHIPWRIGHT_SESSION_ID>.json``, never
    another session's file.

    Keyed by ``SHIPWRIGHT_SESSION_ID`` alone — this is a plain Bash-tool-
    invoked script, not a subprocess Claude Code spawns directly, so it has
    no stdin payload and (unlike the ``Stop`` hook / statusline) reliably
    inherits the env var via ``CLAUDE_ENV_FILE`` (see
    ``context_cost_core.resolve_session_id``'s docstring for the full
    writer/reader contract by process class). ``calls`` is reported under
    the historic ``tool_calls`` key; ``source``, ``cost_usd``,
    ``cost_complete`` and ``no_data`` are additive.
    """
    shared_scripts = str(Path(__file__).resolve().parent.parent)
    if shared_scripts not in sys.path:
        sys.path.insert(0, shared_scripts)
    from tools.context_cost_summary import read_summary  # noqa: PLC0415

    # No "unknown" placeholder fallback: a fixed name would pool every
    # session missing this env var into one shared file -- the same
    # collision class context_cost_session.resolve_session_id's own
    # docstring rules out for the Stop-hook process class (external-review
    # finding, iterate-2026-08-07-context-cost-meter). read_summary already
    # degrades a falsy/None session id to its no-data default.
    session_id = os.environ.get("SHIPWRIGHT_SESSION_ID")
    summary = read_summary(project_root, session_id)
    tool_calls = summary.get("calls", 0)

    return {
        "tool_calls": tool_calls,
        "threshold": threshold,
        "recommend_checkpoint": tool_calls >= threshold,
        "mode": mode,
        "source": "context-cost",
        "cost_usd": summary.get("cost_usd", 0.0),
        "cost_complete": summary.get("cost_complete", True),
        "no_data": bool(summary.get("no_data", False)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Estimate context pressure")
    parser.add_argument("--counter-file", default=None, help=argparse.SUPPRESS)
    parser.add_argument(
        "--threshold",
        type=int,
        default=None,
        help="Call-count threshold for checkpoint recommendation (default: mode-dependent)",
    )
    parser.add_argument(
        "--mode",
        choices=list(MODE_THRESHOLDS.keys()),
        default="builder",
        help="Execution mode: 'builder' (120, default) or 'orchestrator' (300)",
    )
    parser.add_argument("--source", choices=["context-cost", "toolcall"], default="context-cost")
    args = parser.parse_args()

    threshold = args.threshold if args.threshold is not None else MODE_THRESHOLDS[args.mode]

    if args.counter_file is not None or args.source == "toolcall":  # retired forms
        result = {"tool_calls": 0, "threshold": threshold, "recommend_checkpoint": False,
                  "mode": args.mode, "source": "retired"}
    else:
        result = estimate_pressure_context_cost(_resolve_project_root(), threshold, args.mode)

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
