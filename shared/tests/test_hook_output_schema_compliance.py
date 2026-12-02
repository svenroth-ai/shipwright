"""Hook-output schema compliance regression test.

Walks every ``plugins/*/hooks/hooks.json`` and asserts that the stdout
produced by each registered hook command conforms to the per-event JSON
shape documented at https://code.claude.com/docs/en/hooks.

Drift-protection for the Stop / SubagentStop schema fix landed
2026-05-10. Adding a new hook script with an invalid ``hookSpecificOutput``
shape will fail this test before reaching production.

Per-event allowed shapes (source: official docs, refreshed 2026-05-25):

| Event             | hookSpecificOutput permitted? | Allowed fields inside                                          |
|-------------------|-------------------------------|----------------------------------------------------------------|
| Stop              | NO                            | (top-level decision/reason only; harness rejects the wrapper)  |
| SubagentStop      | NO                            | (top-level decision/reason only; harness rejects the wrapper)  |
| PreToolUse        | yes                           | hookEventName, permissionDecision, permissionDecisionReason,   |
|                   |                               | updatedInput, additionalContext                                |
| PostToolUse       | yes                           | hookEventName, additionalContext                               |
| UserPromptSubmit  | yes                           | hookEventName, additionalContext, sessionTitle                 |
| SessionStart      | yes                           | hookEventName, additionalContext                               |
| SessionEnd        | NO                            | (no decision control at all)                                   |

Top-level ``decision``/``reason`` is permitted for events that support
decision control (Stop, SubagentStop, PreToolUse, PostToolUse,
UserPromptSubmit) but NOT for SessionEnd.

Test strategy:

1. Enumerate every command hook and keep one case per distinct command
   (``lib/hook_matrix.py``, shared with the migrated-layout matrix).
2. Substitute ``${CLAUDE_PLUGIN_ROOT}`` into the representative plugin's path.
3. Run the command with event-shaped stdin (the matcher's first tool) in a
   committed Shipwright project, GitHub logged out. Exit code is NOT
   asserted — scripts may legitimately bail out; we only care that
   whatever they DO emit on stdout is schema-compliant.
4. Capture stdout, allow whitespace-only output as a pass. For each
   JSON line on stdout, validate against the per-event schema.

Tolerated: non-JSON whitespace, scripts that exit non-zero, scripts
that print to stderr. Rejected: any JSON on stdout that fails the
per-event schema.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from lib import hook_matrix as hm
from lib import hook_matrix_fixture as fx
from test_hygiene import is_ci


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

# Fields allowed inside hookSpecificOutput, per event.
# None  -> hookSpecificOutput is not permitted at all (SessionEnd).
HOOK_SPECIFIC_OUTPUT_FIELDS: dict[str, set[str] | None] = {
    "Stop": None,
    "SubagentStop": None,
    "PreToolUse": {
        "hookEventName",
        "permissionDecision",
        "permissionDecisionReason",
        "updatedInput",
        "additionalContext",
    },
    "PostToolUse": {"hookEventName", "additionalContext"},
    "UserPromptSubmit": {
        "hookEventName",
        "additionalContext",
        "sessionTitle",
    },
    "SessionStart": {"hookEventName", "additionalContext"},
    "SessionEnd": None,
}

# Events that support top-level decision control (`decision` / `reason`).
DECISION_CONTROL_EVENTS = frozenset({
    "Stop",
    "SubagentStop",
    "PreToolUse",
    "PostToolUse",
    "UserPromptSubmit",
})

# Top-level fields the harness accepts for any event with decision control.
# `suppressOutput`, `continue`, `stopReason`, `systemMessage` are documented
# behaviour controls; we admit them but don't otherwise care.
ALLOWED_TOP_LEVEL = frozenset({
    "hookSpecificOutput",
    "decision",
    "reason",
    "suppressOutput",
    "continue",
    "stopReason",
    "systemMessage",
})


# ---------------------------------------------------------------------------
# Hook discovery and execution: shared with the migrated-layout matrix
# (lib/hook_matrix.py, R1e-1). One case per distinct command: the plugins register
# the same shared scripts, so ~110 entries collapse to ~35 runs. Codex-only hooks
# and events without a schema row are filtered here, after discovery.
# ---------------------------------------------------------------------------

_REPO_ROOT = Path(__file__).resolve().parents[2]
_PLUGINS_ROOT = _REPO_ROOT / "plugins"


def _enumerate_hook_commands() -> list[hm.HookCase]:
    cases = hm.distinct(hm.enumerate_hooks(_PLUGINS_ROOT), _PLUGINS_ROOT)
    return [c for c in cases if c.runtime == "claude" and c.event in HOOK_SPECIFIC_OUTPUT_FIELDS]


_HOOK_COMMANDS = _enumerate_hook_commands()


@pytest.fixture(scope="module")
def project_template(tmp_path_factory) -> Path:
    """A committed Shipwright project in today's layout (every config at its root name), copied per
    case so the hooks take their production paths instead of the "not a project" bail-outs."""
    return fx.build_templates(tmp_path_factory.mktemp("schema-project"))[fx.LEGACY][0]


# ---------------------------------------------------------------------------
# Schema validators
# ---------------------------------------------------------------------------

def _validate_payload(event_name: str, payload: dict[str, Any]) -> list[str]:
    """Return a list of human-readable violations (empty list = compliant)."""
    violations: list[str] = []

    # 1. Top-level keys
    extras = set(payload) - ALLOWED_TOP_LEVEL
    if extras:
        violations.append(
            f"unrecognised top-level key(s) for {event_name}: {sorted(extras)}"
        )

    # 2. decision/reason are only allowed for decision-control events
    if "decision" in payload and event_name not in DECISION_CONTROL_EVENTS:
        violations.append(
            f"top-level 'decision' not permitted for {event_name} "
            f"(event lacks decision control)"
        )

    # 3. hookSpecificOutput
    if "hookSpecificOutput" in payload:
        allowed = HOOK_SPECIFIC_OUTPUT_FIELDS.get(event_name)
        if allowed is None:
            violations.append(
                f"hookSpecificOutput not permitted for {event_name}"
            )
        else:
            hso = payload["hookSpecificOutput"]
            if not isinstance(hso, dict):
                violations.append(
                    f"hookSpecificOutput must be an object for {event_name}, "
                    f"got {type(hso).__name__}"
                )
            else:
                bad = set(hso) - allowed
                if bad:
                    violations.append(
                        f"hookSpecificOutput contains field(s) not permitted "
                        f"for {event_name}: {sorted(bad)} "
                        f"(allowed: {sorted(allowed)})"
                    )
                hen = hso.get("hookEventName")
                if hen is not None and hen != event_name:
                    violations.append(
                        f"hookSpecificOutput.hookEventName={hen!r} but event "
                        f"is {event_name!r}"
                    )

    return violations


def _validate_stdout(event_name: str, stdout: str) -> list[str]:
    """Stdout may be empty or contain JSON line(s).

    The Claude Code harness actually silently ignores non-JSON stdout
    rather than rejecting it — but for Shipwright hook scripts we choose
    a stricter contract: stdout is either empty or schema-valid JSON,
    never raw text. Plain-text on stdout indicates a hook that should
    have routed its diagnostic to stderr (the Stop/SubagentStop schema
    contract). Catching it here at the regression-test layer prevents
    drift back to the bad pattern this iterate fixed.
    """
    if not stdout or not stdout.strip():
        return []

    violations: list[str] = []
    # Each line that looks like JSON is validated independently. Non-JSON
    # text on stdout is itself a violation — the harness expects JSON.
    for line in stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not (stripped.startswith("{") and stripped.endswith("}")):
            violations.append(
                f"non-JSON text on stdout: {stripped[:120]!r} "
                f"(harness expects JSON or empty stdout)"
            )
            continue
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            violations.append(
                f"stdout line is not valid JSON: {exc} ({stripped[:120]!r})"
            )
            continue
        if not isinstance(payload, dict):
            violations.append(
                f"stdout JSON must be an object, got {type(payload).__name__}"
            )
            continue
        violations.extend(_validate_payload(event_name, payload))
    return violations


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

# Rationale: gates the entire parametrized run when the discovery pass at
# module load found zero hook commands in plugins/*/hooks.json. That's a
# startup-condition gate, not a CI-vs-local-binary issue; converting to a
# body-level CI guard would require restructuring the parametrize itself.
# test-hygiene: allow-silent-skip — see rationale above.
@pytest.mark.covers("FR-01.11")
@pytest.mark.skipif(
    not _HOOK_COMMANDS,
    reason="no hook commands discovered — check plugins/*/hooks/hooks.json",
)
@pytest.mark.parametrize("case", _HOOK_COMMANDS, ids=[c.case_id() for c in _HOOK_COMMANDS])
def test_hook_stdout_matches_event_schema(case: hm.HookCase, project_template: Path, tmp_path: Path) -> None:
    cmd_argv = hm.argv_for(case, _PLUGINS_ROOT)
    if cmd_argv and cmd_argv[0] == "uv":
        # 'uv' must be on PATH (AC-3: local-skip / CI-fail per the convention).
        import shutil as _shutil
        if _shutil.which("uv") is None:
            _msg = ("uv not on PATH; cannot exercise hook commands. Install via "
                    "astral-sh/setup-uv@v3 in CI; locally see https://docs.astral.sh/uv/getting-started/installation/.")
            if is_ci():
                pytest.fail(_msg, pytrace=False)
            pytest.skip(_msg)

    root = fx.copy_fixture(project_template, tmp_path / "project")
    result = hm.run_hook(case, _PLUGINS_ROOT, root)
    if result.launch_error:
        # F41 / ADR-044: a silently-absent gate must fail CI, skip only locally.
        _msg = f"command not executable: {result.launch_error}"
        if is_ci():
            pytest.fail(_msg, pytrace=False)
        pytest.skip(_msg)
    if result.returncode is None:
        pytest.fail(f"{case.case_id()} timed out after {hm.TIMEOUT_SECONDS}s (process tree killed)")

    violations = _validate_stdout(case.event, result.stdout)
    if violations:
        msg = (
            f"\n[SCHEMA VIOLATION] {case.plugin} :: {case.event}\n"
            f"command: {' '.join(cmd_argv)}\n"
            f"stdout:\n{result.stdout}\n"
            f"stderr:\n{result.stderr[:500]}\n"
            "violations:\n  - " + "\n  - ".join(violations)
        )
        pytest.fail(msg)


@pytest.mark.covers("FR-01.11")
def test_at_least_one_hook_discovered() -> None:
    """Guardrail: if discovery silently breaks (rename, glob, schema change),
    the parametrized test would collect zero cases and falsely report green.
    """
    assert _HOOK_COMMANDS, (
        "discovered zero hooks — plugins/*/hooks/hooks.json layout may have "
        "changed; update _enumerate_hook_commands()"
    )
    # Belt + suspenders: every schema-mapped event that plugins register is exercised.
    assert {c.event for c in _HOOK_COMMANDS} >= {"Stop", "SubagentStop", "PreToolUse", "PostToolUse",
                                                  "UserPromptSubmit", "SessionStart"}
