"""F11 verifier check: repo-agnostic agent-doc canonical SHAPE.

Companion to ``agent_doc_budget_check`` (length). Reuses the shared SSoT
(``lib.agent_doc_shape``) + the forward-only git-base diff in
``tools.check_agent_doc_shape``, so the note shape and the closed dated lists are
enforced at finalize in EVERY repo (adopted repos via the plugin cache).
Origin: iterate-2026-07-17-arch-doc-refresh-harden.
"""

from __future__ import annotations

from pathlib import Path

from .common import CheckResult, Severity


def check_agent_doc_shape(
    project_root: Path, run_id: str = "", commit_hash: str = "",
) -> CheckResult:
    """A NEW architecture / convention note in the doc inbox must read
    ``- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — <sentence>. → <pointer>``,
    and no new dated bullet may appear in the closed lists of a doc file
    (agent-docs B1). What those lists already hold is not judged. Fail-soft
    SKIP when no git base is resolvable (clone without a remote, detached state).
    """
    name = "agent-doc entry shape (canonical anchors)"
    try:
        from tools.check_agent_doc_shape import find_violations
    except Exception as exc:  # noqa: BLE001 — never crash finalize on an import slip
        return CheckResult(
            name, True, f"skipped (import error: {exc})", severity=Severity.SKIPPED.value,
        )

    violations, base = find_violations(project_root)
    if base is None:
        return CheckResult(
            name, True, "skipped (no git base resolvable)", severity=Severity.SKIPPED.value,
        )
    if not violations:
        return CheckResult(name, True, "new notes canonical, no new line in a closed list")

    shown = "; ".join(f"{f} '{h}': {m}" for f, h, m in violations[:5])
    more = "" if len(violations) <= 5 else f" (+{len(violations) - 5} more)"
    plural = "y" if len(violations) == 1 else "ies"
    return CheckResult(
        name, False,
        f"{len(violations)} refused agent-doc entr{plural} — a note goes to the doc inbox "
        f"(write_doc_bullet.py, never into the doc), in the form '- **<run_id|ADR-NNN>** (date): "
        f"<Impact> — <sentence>. → <pointer>' (references/F2.md): {shown}{more}",
    )
