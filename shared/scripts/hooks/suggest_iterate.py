#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""UserPromptSubmit hook: /shipwright-iterate hint for code-change prompts.

Detects a code-change request and hints at /shipwright-iterate. It names no
phase skill: the former keyword routing was removed (harness audit 2026-12-08,
suggestions were practically never the right one).
Registered in plugins/shipwright-iterate/hooks/hooks.json (UserPromptSubmit)
since iterate-20260505-plugin-hook-registration. Fires for every prompt
in any project carrying shipwright_run_config.json when the
shipwright-iterate@shipwright plugin is enabled.

Routing logic:
- Completed pipeline: classify the prompt; hint at /shipwright-iterate for code changes.
- In-progress pipeline: the same, only once the test phase is complete.
"""

import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))
from lib.handoff_phase_status import (  # noqa: E402
    phase_tasks_has_usable_entries as _phase_tasks_has_usable_entries,
    phase_tasks_progress as _phase_tasks_progress,
)
try:
    import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[1] / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)
except ImportError:  # stale shared cache: this hook keeps its own fallback
    _sp = None  # noqa: E402

def handle_in_progress_pipeline(
    prompt: str, project_root: Path, run_config: dict
) -> dict | None:
    """Hint at iterate once the test phase is complete, else stay silent.

    Code-change requests must not get dropped while changelog/deploy/compliance
    remain pending.

    Signal is ``phase_tasks[]`` (v2) first. A ONE-TIME legacy cutover
    (external code review, GLM MEDIUM, sub-iterate s5) reads the retired
    ``completed_steps`` field ONLY when ``phase_tasks[]`` has no usable entry
    at all — nothing left ever seeds ``phase_tasks[]`` for a PRE-s5 standalone
    run with no more phases to run. Mirrors ``state.detect_current_phase``'s
    identical boundary.
    """
    current_step, completed_steps = _phase_tasks_progress(run_config)
    if current_step is None and not _phase_tasks_has_usable_entries(run_config):
        legacy_completed = run_config.get("completed_steps")
        if isinstance(legacy_completed, list):
            completed_steps = {s for s in legacy_completed if isinstance(s, str)}

    if "test" in completed_steps:
        return classify_for_iterate(prompt, project_root)

    return None


def classify_for_iterate(prompt: str, project_root: Path) -> dict | None:
    """Hint at /shipwright-iterate for a confidently classified code change."""
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    sys.path.insert(
        0,
        str(repo_root / "plugins" / "shipwright-iterate" / "scripts" / "lib"),
    )

    try:
        from classify_intent import classify
    except ImportError:
        return None

    try:
        sync_config_path = (project_root / "shipwright_sync_config.json" if _sp is None else _sp.path("sync_config", project_root))
    except getattr(_sp, "LayoutError", ()) as exc:  # two copies: classify without the sync config, said aloud (R1e-2)
        sys.stderr.write(f"[shipwright:suggest-iterate] {exc}\n")
        sync_config_path = None
    result = classify(
        prompt,
        str(sync_config_path) if sync_config_path and sync_config_path.exists() else None,
    )

    if result["type"] == "none" or result["confidence"] < 0.7:
        return None

    intent_type = result["type"].upper()
    frs = ", ".join(result["affected_frs"]) if result["affected_frs"] else "TBD"
    summary = result["summary"]

    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                f"[Shipwright] Detected: {intent_type} — {summary}\n"
                f"Affected FRs: {frs}\n"
                f"Before making code changes, invoke /shipwright-iterate "
                f"--type {result['type']} to keep specs, tests, and ADRs in sync."
            ),
        }
    }


def main():
    # Read hook input from stdin
    try:
        hook_input = json.loads(sys.stdin.read())
    except (json.JSONDecodeError, EOFError):
        sys.exit(0)

    prompt = hook_input.get("prompt", "").strip()
    cwd = hook_input.get("cwd", ".")

    project_root = Path(cwd)

    # Guard 1: Is this a Shipwright project?
    try:
        run_config_path = (project_root / "shipwright_run_config.json" if _sp is None else _sp.path("run_config", project_root))
    except getattr(_sp, "LayoutError", ()) as exc:  # advisory hook: the prompt goes through, the problem is said aloud (R1e-2)
        sys.stderr.write(f"[shipwright:suggest-iterate] {exc}\n")
        sys.exit(0)
    if not run_config_path.exists():
        sys.exit(0)

    # Guard 2: Read config
    # WP8/F24: explicit UTF-8 (utf-8-sig tolerates an optional BOM from a
    # hand-edited config) — a CJK / Cyrillic project description (written
    # ensure_ascii=False) otherwise crashes this hook on the cp1252 Windows
    # dev platform for every prompt. A truly malformed config fails soft
    # (the hook is advisory; sys.exit(0) lets the prompt through).
    try:
        run_config = json.loads(run_config_path.read_text(encoding="utf-8-sig"))
    except (json.JSONDecodeError, FileNotFoundError, UnicodeDecodeError):
        sys.exit(0)

    # Guard 3: Skip slash commands (user already chose a skill)
    if prompt.startswith("/"):
        sys.exit(0)

    # Guard 4: Skip very short messages (greetings, acknowledgments)
    if len(prompt) < 10:
        sys.exit(0)

    status = run_config.get("status")

    # Route based on pipeline status
    if status == "complete":
        output = classify_for_iterate(prompt, project_root)
    elif status == "in_progress":
        output = handle_in_progress_pipeline(prompt, project_root, run_config)
    else:
        sys.exit(0)

    if output:
        print(json.dumps(output))

    sys.exit(0)


if __name__ == "__main__":
    main()
