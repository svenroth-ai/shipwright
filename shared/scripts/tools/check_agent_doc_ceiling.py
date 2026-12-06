#!/usr/bin/env python3
"""CLI: report each always-loaded agent doc against the fixed byte ceiling (agent-docs C2).

The ceiling, the doc list and the shipped default (report only) live in ``shared/config/conventions.json`` (section
``agent_doc_ceiling``). A project turns blocking on with ``agent_doc_ceiling.blocking: true`` in its
``shipwright_iterate_config.json``. See ``lib.agent_doc_ceiling``.

Usage::

    uv run check_agent_doc_ceiling.py --project-root .            # JSON report; exit 0 unless blocking and over
    uv run check_agent_doc_ceiling.py --project-root . --blocking # force blocking for this run

Exit codes: 0 = report-only, or blocking and every doc fits; 1 = blocking and a doc exceeds the ceiling or cannot be measured;
2 = the shipped section or the project override is unreadable, or the project root is not a directory.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.agent_doc_ceiling import CeilingConfigError, load_ceiling, measure, resolve_blocking  # noqa: E402

DEFAULT_CONVENTIONS = Path(__file__).resolve().parents[2] / "config" / "conventions.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report always-loaded agent docs against the byte ceiling")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--conventions", default=str(DEFAULT_CONVENTIONS), help="conventions.json carrying the agent_doc_ceiling section")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--blocking", dest="forced", action="store_const", const=True, help="exit 1 when a doc exceeds the ceiling")
    mode.add_argument("--report-only", dest="forced", action="store_const", const=False, help="never exit 1")
    args = parser.parse_args(argv)

    if not Path(args.project_root).is_dir():
        print(json.dumps({"error": f"--project-root {args.project_root!r} is not a directory"}), file=sys.stderr)
        return 2

    try:
        cfg = load_ceiling(Path(args.conventions))
        blocking, source = resolve_blocking(args.project_root, cfg["blocking"], args.forced)
    except CeilingConfigError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2

    report = measure(args.project_root, cfg["docs"], cfg["max_bytes"])
    report.update(max_bytes=cfg["max_bytes"], blocking=blocking, blocking_source=source)
    print(json.dumps(report, indent=2))
    return 1 if blocking and (report["any_exceeds"] or report["any_unmeasurable"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
