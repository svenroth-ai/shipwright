#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Failure-path safety net for the Step 6b/6c review-scratch diff file.

Fires on SubagentStop for shipwright-build:code-reviewer, alongside
write-review-payload-on-stop.py. `code-review-protocol.md` Step 6b writes
the diff via `review_scratch.py resolve` and deliberately does NOT clean it
up itself — 6c (the optional external cascade) reuses the exact same file
and is the sole cleanup owner on a NORMAL completion. But if the
code-reviewer subagent crashes or returns no parseable review, 6c is never
reached the way the protocol expects, and the diff (which can contain
source code) would otherwise linger in the private scratch root with no
call site left to remove it (PR #676 external-review finding).

This hook only acts on that FAILURE path: it inspects the subagent's own
transcript exactly like the salvage hook does, and calls `cleanup()` only
when the last reply is NOT a parseable review payload. A successful
completion is a no-op here, since 6c still needs the file. `cleanup()` is
itself a no-op if 6c already removed it, so this is safe to run either way
the race lands.

Deliberately self-contained (no shared import — see
write-review-payload-on-stop.py's docstring for why: ADR-044 lib collision
risk across this plugin's own pytest process). Never blocks: any failure to
resolve a session id or run the cleanup CLI is logged to stderr, exit 0.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_transcript import last_assistant_reply, read_transcript_with_retry, transcript_path  # noqa: E402

_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def _diag(message: str, **detail: Any) -> None:
    sys.stderr.write(f"[shipwright:review-scratch-cleanup] {message}\n")
    if detail:
        sys.stderr.write(
            f"[shipwright:review-scratch-cleanup] detail={json.dumps(detail, ensure_ascii=False)}\n"
        )


def _is_review_shaped(value: Any) -> bool:
    """Matches `code-review-protocol.md`'s documented reply shape
    (`{"section": ..., "review": [...]}`) — deliberately stricter than the
    salvage hook's `looks_like_review_payload`, which only needs "plausible
    enough to write to a file for a human to re-parse later". Here a false
    "this looks like a review" means cleanup is wrongly skipped, so `null`,
    a bare string, `{}`, `{"review": []}` missing its `section`, or an
    unrelated object must all read as failure (PR #676 round-10 finding —
    round-3's version required `review` alone, letting a degenerate
    `{"review": []}` reply pass)."""
    return (
        isinstance(value, dict)
        and isinstance(value.get("section"), str)
        and value["section"].strip() != ""
        and isinstance(value.get("review"), list)
    )


def looks_like_review_payload(text: str) -> bool:
    for match in _FENCE_RE.finditer(text):
        try:
            if _is_review_shaped(json.loads(match.group(1))):
                return True
        except json.JSONDecodeError:
            continue
    try:
        return _is_review_shaped(json.loads(text))
    except json.JSONDecodeError:
        return False


def resolve_project_root() -> Path:
    env = os.environ.get("SHIPWRIGHT_PROJECT_ROOT", "").strip()
    return Path(env) if env else Path.cwd()


def resolve_shared_root() -> Optional[Path]:
    """Inlines the same SHIPWRIGHT_PLUGIN_ROOT > CLAUDE_PLUGIN_ROOT >
    PLUGIN_ROOT precedence as shared/scripts/lib/plugin_root.py, without
    importing it (deliberately self-contained — see this module's own
    docstring, ADR-044). SHIPWRIGHT_PLUGIN_ROOT alone is not enough: nothing
    exports it into a hook subprocess's OS environment today (a
    SessionStart hook's `additionalContext` is model-visible text, not an
    env export), so relying on it exclusively left this hook permanently
    dark in production; CLAUDE_PLUGIN_ROOT is what Claude actually sets for
    every hook invocation (doubt-review, 2026-09-20). Two directory shapes
    are tried per resolved root, bundle-shape FIRST: the Claude plugin cache
    puts a plugin's root two levels under a shared sibling
    (``<plugin>/../../shared``), while the Codex umbrella bundle
    (`build_codex_plugin.py`) puts every plugin's scripts and `shared/` as
    direct siblings under ONE bundle root (`<bundle_root>/shared`) — trying
    only the cache shape silently no-ops this hook forever under a live
    Codex bundle install, since `<bundle_root>/../../shared` points outside
    the bundle entirely (external code review, 2026-09-20).

    The FIRST non-empty variable wins outright, matching
    ``shared/scripts/lib/plugin_root.py``'s value-level contract: if that
    root has neither directory shape, this returns ``None`` rather than
    falling through to a lower-priority variable — an operator who set
    ``SHIPWRIGHT_PLUGIN_ROOT`` to override the root gets a loud no-op, not a
    silent switch to a different root they did not choose (local PR-review
    preflight, 2026-09-21)."""
    plugin_root = ""
    for var in ("SHIPWRIGHT_PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOT", "PLUGIN_ROOT"):
        plugin_root = os.environ.get(var, "").strip()
        if plugin_root:
            break
    if not plugin_root:
        return None
    for candidate in (Path(plugin_root) / "shared", Path(plugin_root) / ".." / ".." / "shared"):
        if candidate.exists():
            return candidate
    return None


def main(argv: Optional[list[str]] = None) -> int:  # noqa: ARG001 — no CLI args needed
    session_id = (os.environ.get("SHIPWRIGHT_SESSION_ID") or "").strip()
    if not session_id:
        _diag("no SHIPWRIGHT_SESSION_ID in hook environment — nothing to clean up")
        return 0

    try:
        payload = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001 — a bad payload must not block
        _diag("could not parse SubagentStop stdin payload", exception=str(exc))
        return 0

    path = transcript_path(payload)
    if not path:
        _diag("no transcript_path for reviewer in payload")
        return 0

    entries = read_transcript_with_retry(path, looks_like_review_payload)
    if last_assistant_reply(entries, looks_like_review_payload):
        _diag("code-reviewer returned a parseable review — 6c still owns cleanup, no-op")
        return 0

    shared_root = resolve_shared_root()
    if shared_root is None:
        _diag("could not resolve shared_root from SHIPWRIGHT_PLUGIN_ROOT/CLAUDE_PLUGIN_ROOT/"
              "PLUGIN_ROOT — cannot clean up")
        return 0

    script = shared_root / "scripts" / "tools" / "review_scratch.py"
    try:
        # encoding="utf-8", errors="replace": `text=True` alone decodes with
        # the process locale (cp1252 on many Windows hosts), which can raise
        # UnicodeDecodeError on non-ASCII `uv`/cleanup output and crash this
        # hook before it ever reports the outcome — the exact never-block
        # guarantee this hook exists to uphold (PR #676 round-7 finding).
        result = subprocess.run(
            ["uv", "run", "--no-project", str(script), "cleanup", "--run-id", session_id],
            cwd=str(resolve_project_root()),
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired, UnicodeError) as exc:
        _diag("cleanup subprocess could not be started — hook must not block on it, "
              "but the scratch diff was NOT confirmed removed",
              run_id=session_id, exception=str(exc))
        return 0
    if result.returncode != 0:
        _diag("cleanup command FAILED — the scratch diff was NOT confirmed removed",
              run_id=session_id, returncode=result.returncode,
              stderr=(result.stderr or "").strip()[-2000:])
        return 0
    _diag("code-reviewer failed to return a parseable review — cleaned up scratch diff",
          run_id=session_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
