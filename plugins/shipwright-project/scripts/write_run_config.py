#!/usr/bin/env python3
"""Write shipwright_run_config.json for a new project.

Called by the shipwright-project plugin's intro gate when the user picks
"Full Pipeline" and no run_config exists yet.

Detects the stack profile from package.json (simple heuristic: presence of
'next' dep -> supabase-nextjs). Errors clearly if no detectable stack.

Usage:
    uv run write_run_config.py --project-root /path/to/project [--brief-dir brief]

``--brief-dir`` names a Brief package (shared/scripts/lib/brief_dir_intake.py): it is
verified (hash + approval) BEFORE anything is written (exit 5 if refused), its ``profile``
wins over detection, and ``brief_dir`` + the approved hash are stored in the config so a
resume finds and re-verifies it.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[3] / "shared" / "scripts" / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402


def _build_v1_style_phase_task_seed(now: str) -> dict[str, Any]:
    """A full-shape ``phase_tasks[]`` "project" entry, ``awaiting_launch``.

    Mirrors ``plugins/shipwright-run/scripts/lib/orchestrator_pkg/
    config_factory.py``'s ``build_v1_phase_task`` field-for-field (not
    imported: that would be the ADR-045 cross-plugin ``lib``-namespace
    collision — this plugin and ``shipwright-run`` each resolve their own
    ``lib`` package, and `create_config`'s own docstring documents the same
    tradeoff for the reverse direction). External code review, sub-iterate
    s5 (this campaign): a bare ``{"phase": ..., "splitId": ..., "status":
    ...}`` literal omits every field ``run_config.v2.schema.json``'s
    ``PhaseTask.required`` mandates (``phaseTaskId``, ``sessionUuid``,
    ``version``, ``title``, ``slashCommand``, ``prerequisites``,
    ``executionCount``, ``createdAt``) — and since ``_upsert_v1_phase_task``
    only ever mutates ``status``/``startedAt``/``completedAt`` on a match, an
    incomplete seed here stays incomplete for the life of the run, unlike
    every other ``phase_tasks[]`` producer this campaign's writers use.
    """
    return {
        "phaseTaskId": "ptk-" + uuid.uuid4().hex[:8],
        "phase": "project",
        "splitId": None,
        "sessionUuid": str(uuid.uuid4()),
        "version": 1,
        "status": "awaiting_launch",
        "title": "project",
        "description": (
            "Advanced via the v1 update_step path (standalone / legacy / "
            "adopted run, no orchestrator session)."
        ),
        "slashCommand": "/shipwright-project",
        "prerequisites": [],
        "claimedBySessionUuid": None,
        "claimAttemptedAt": None,
        "executionCount": 0,
        "createdAt": now,
        "awaitingLaunchAt": None,
        "startedAt": None,
        "completedAt": None,
        "result": None,
        "errors": [],
    }


def detect_profile(project_root: Path) -> str | None:
    """Detect stack profile from package.json deps. Returns profile name or None."""
    pkg = project_root / "package.json"
    if not pkg.exists():
        return None
    try:
        data = json.loads(pkg.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
    if "next" in deps:
        return "supabase-nextjs"
    return None


def write_run_config(project_root: Path, profile: str) -> Path:
    """Write shipwright_run_config.json with initial state."""
    config_path = _sp.path("run_config", project_root)
    if config_path.exists():
        raise FileExistsError(f"shipwright_run_config.json already exists at {config_path}")
    now = datetime.now(timezone.utc).isoformat()
    config = {
        "contractVersion": 1,
        "pipeline": ["project", "design", "plan", "build", "test", "changelog", "deploy", "compliance"],
        "status": "pending",
        # A full-shape v1-style phase_tasks[] seed for "project" — NOT just a
        # comment saying "the next writer creates it" (external code review,
        # OpenAI HIGH): the old current_step="project" this replaces was the
        # ONLY signal the Stop-hook phase-completion fallback had if Step 8's
        # explicit `update-step --status complete` call never ran (session
        # died first). Without a seed here, that fallback has nothing to key
        # on for a project created this way until the explicit call lands.
        # `_upsert_v1_phase_task` finds and updates this same entry in place
        # (matches on phase + splitId=None); campaign
        # p4-04-retire-write-once-steps, sub-iterate s5.
        "phase_tasks": [_build_v1_style_phase_task_seed(now)],
        "profile": profile,
        "standalone": False,
        "created_at": now,
        "updated_at": now,
    }
    _sp.ensure_parent(config_path, project_root)  # the new place may not exist yet (R3)
    config_path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    return config_path


def _load_brief_dir_intake():
    """Shared package intake, loaded by file path (ADR-045: this plugin owns its own ``lib``)."""
    path = Path(__file__).resolve().parents[3] / "shared" / "scripts" / "lib" / "brief_dir_intake.py"
    name = "_shipwright_project_brief_dir_intake"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    sys.modules[name] = mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def main() -> int:
    parser = argparse.ArgumentParser(description="Write shipwright_run_config.json for a new project")
    parser.add_argument("--project-root", required=True, type=Path)
    parser.add_argument("--profile", type=str, help="Override auto-detected profile")
    parser.add_argument("--brief-dir", type=str, default=None, help="Brief package directory (project-relative)")
    args = parser.parse_args()

    project_root: Path = args.project_root.resolve()
    if not project_root.is_dir():
        print(f"ERROR: not a directory: {project_root}", file=sys.stderr)
        return 1

    bdi = _load_brief_dir_intake() if args.brief_dir else None
    package_profile = None
    if bdi:
        try:
            intake = bdi.intake_dir(args.brief_dir, project_root)
            package_profile = intake["profile"]
            for warning in intake.get("warnings") or []:  # advisory (kit tokens of the visual guidelines): never blocks
                print(f"WARNING: {warning}", file=sys.stderr)
            if args.profile and args.profile != package_profile:
                raise bdi.BriefRefused("config_mismatch", f"--profile {args.profile!r} differs from the "
                                       f"approved brief profile {package_profile!r}")
        except bdi.BriefRefused as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            for issue in getattr(exc, "issues", []) or []:  # e.g. invalid_content: which capability, which dimension
                print(f"  - {issue.get('capability') or '(brief)'}: {issue.get('code')}: {issue.get('message')}", file=sys.stderr)
            return 5

    profile = args.profile or package_profile or detect_profile(project_root)
    if not profile:
        print(
            "ERROR: could not detect stack profile from package.json. "
            "Pass --profile explicitly (e.g., --profile supabase-nextjs).",
            file=sys.stderr,
        )
        return 2

    from lib.profile_check import check_profile, describe

    try:
        check_profile(profile, project_root)
    except ImportError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"ERROR: {describe(profile, exc)}", file=sys.stderr)
        return 4

    try:
        config_path = write_run_config(project_root, profile)
    except FileExistsError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 3

    if bdi:
        try:
            bdi.record(project_root, args.brief_dir)
        except BaseException as exc:  # package changed in between, lock timeout, I/O: never leave a config without its record
            config_path.unlink(missing_ok=True)
            if not isinstance(exc, (bdi.BriefRefused, OSError, RuntimeError)):
                raise
            print(f"ERROR: {exc}", file=sys.stderr)
            return 5

    print(f"Wrote {config_path} with profile={profile}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
