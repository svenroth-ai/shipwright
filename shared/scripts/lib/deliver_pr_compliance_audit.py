"""Merge-authority compliance audit spawned by `deliver_pr.py` on DELIVERED
(P2.59, branch-feedback authority). Best-effort — never raises."""

from __future__ import annotations

import sys
from pathlib import Path

from lib.compliance_audit_spawn import lifecycle_argv, spawn_compliance_audit


def run_merge_compliance_audit(scripts_root: Path, project_root: Path, run_id: str,
                               pr: str, repo: str) -> dict:
    lifecycle = scripts_root / "tools" / "audit_compliance_lifecycle.py"
    result = spawn_compliance_audit(
        [*lifecycle_argv(lifecycle), "--scope", "merge",
         "--project-root", str(project_root), "--run-id", run_id, "--pr", pr, "--repo", repo],
    )
    if not result["ran"]:
        sys.stderr.write(f"[compliance] merge audit did not complete: {result['detail']}\n")
    return result
