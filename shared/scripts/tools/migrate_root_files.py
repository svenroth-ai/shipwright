#!/usr/bin/env python3
"""Move the root ``shipwright_*`` files into ``.shipwright/config/`` (one-off, per repo; R3 flips the writers).

    migrate_root_files.py --project-root .                    # dry run (default): plan + gates, changes nothing
    migrate_root_files.py --project-root . --apply --flip-version X.Y.Z --gate-confirmed [--rewrite-imports]
    migrate_root_files.py --project-root . --reverse --flip-version X.Y.Z --gate-confirmed [--plugin-downgraded] [--apply]

Per FILE, so an interrupted move converges when run again. Tracked files move with ``git mv``, untracked ones are
renamed; nothing is ever overwritten; locks, ``.tmp`` files and the event log are never touched; the derived
``shipwright_test_results.json`` is not migrated (the next run regenerates it). The run config moves last and a
pointer stub is left at the root. A real run needs every gate (``--flip-version``, plugin at or past it, no ignore
rule hiding a new path, ``--gate-confirmed``, no active iterate run or second worktree); a dry run lists them.
``@shipwright_*`` imports in CLAUDE.md / AGENTS.md are rewritten only with ``--rewrite-imports``.
The tool changes the working tree and the index only: the caller commits.

Prints one JSON object. Exit 0 = done, nothing to do, or a dry run; 1 = refused (data or a gate);
2 = bad arguments, git or filesystem trouble. Page: docs/migrations/root-files-into-config.md.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib import root_files_apply as _apply  # noqa: E402
from lib import root_files_gates as _gates  # noqa: E402
from lib import root_files_plan as _plan  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402


def run(root: Path, *, reverse: bool, apply: bool, flip_version: str | None, gate_confirmed: bool,
        plugin_downgraded: bool, rewrite_imports: bool) -> dict:
    direction = _plan.REVERSE if reverse else _plan.FORWARD
    p = _plan.plan(root, direction)
    found = _apply.imports(root, direction)
    report = {"direction": direction, "moves": [{"from": a, "to": b} for a, b in p.moves],
              "dropped": [a for a, _ in p.drops], "already_moved": p.already, "derived_not_migrated": p.derived_skipped,
              "derived_removed": p.derived_remove, "retired_left_alone": p.retired_skipped, "stub": p.stub,
              "kept_unstaged": p.kept_unstaged, "imports": found}
    if p.collisions:
        return {"status": "refused_name_exists_in_both_places", "files": p.collisions,
                "fix": "same name, different bytes (a line-ending difference counts): keep the one you want, delete the other"}
    if p.refusals:
        return {"status": "refused_" + p.refusals[0]["reason"], "refusals": p.refusals}
    if not p.has_work and not any("from" in i for i in found):
        return {"status": "nothing_to_migrate", **report}
    gates = _gates.gates(root, p, flip_version=flip_version, gate_confirmed=gate_confirmed,
                         plugin_downgraded=plugin_downgraded)
    missing = {k: v["detail"] for k, v in gates.items() if not v["ok"]}
    report.update(gates=gates, missing=missing)
    if not apply:
        return {"status": "dry_run", "ready": not missing, **report}
    if missing:
        return {"status": "refused_gate", **report}
    result = _apply.apply(root, p, flip_version or _gates.FLIP_RELEASE)
    if result["status"] != "migrated":
        return result
    try:
        if rewrite_imports:
            result["imports_rewritten"] = [i for i in _apply.imports(root, direction, rewrite=True) if "from" in i]
        elif any("from" in i for i in found):
            result["imports_pending"] = found
    except (OSError, subprocess.SubprocessError) as exc:
        return {**result, "status": "imports_failed", "error": str(exc)[:300]}
    return result


def main(argv: list[str] | None = None) -> int:
    ensure_utf8_stdout()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--apply", action="store_true", help="really move (default: dry run)")
    ap.add_argument("--reverse", action="store_true", help="roll back: move the files to the repo root again")
    ap.add_argument("--flip-version", help="release that flips the writers (X.Y.Z); goes into the stub text")
    ap.add_argument("--gate-confirmed", action="store_true",
                    help="the operator states readers and writers are on the dual-read version and writes are stopped")
    ap.add_argument("--plugin-downgraded", action="store_true", help="(--reverse) the plugins were rolled back")
    ap.add_argument("--rewrite-imports", action="store_true", help="also rewrite @-imports in CLAUDE.md / AGENTS.md")
    args = ap.parse_args(argv)
    root = Path(args.project_root).resolve()
    if not root.is_dir():
        print(json.dumps({"status": "bad_arguments", "error": f"{root} is not a directory"}))
        return 2
    try:
        result = run(root, reverse=args.reverse, apply=args.apply, flip_version=args.flip_version,
                     gate_confirmed=args.gate_confirmed, plugin_downgraded=args.plugin_downgraded,
                     rewrite_imports=args.rewrite_imports)
    except (OSError, subprocess.SubprocessError) as exc:    # filesystem trouble is exit 2, never a bare traceback (exit 1 means refused)
        result = {"status": "fs_error", "error": str(exc)[:300]}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    status = result["status"]
    if status.startswith("refused"):
        return 1
    return 2 if status in ("git_mv_failed", "move_failed", "collision_midway", "imports_failed", "fs_error") else 0


if __name__ == "__main__":
    sys.exit(main())
