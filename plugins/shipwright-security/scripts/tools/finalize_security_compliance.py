#!/usr/bin/env python3
"""Post-scan compliance snapshot for ``/shipwright-security`` Step 7.5.

After Step 7 persists ``shipwright_security_config.json``, this helper:

  1. Runs the compliance regen (``update_compliance.py --phase security``)
     so the MDs reflect the post-scan state.
  2. If anything actually changed under ``.shipwright/compliance/``,
     stages + creates a snapshot-qualifying commit
     ``chore(compliance): refresh after security scan`` with the body
     trailer ``Run-ID: security-<scan_id>``. The audit's
     ``find_snapshot_commit`` picks it up the same way it picks up
     iterate F6 / adopt Step H commits.
  3. Otherwise: no-op (the regen produced no diff).

**Pipeline mode only.** When ``shipwright_project_config.json`` is absent
the project is standalone — Step 8 already hands off to
``/shipwright-iterate`` for the actual fix commits, so we don't double-
commit here.

**CI / non-interactive skip.** ``CI`` or ``SHIPWRIGHT_NON_INTERACTIVE``
env vars → no-op (CI scan workflows don't drive interactive commits and
shouldn't race the pipeline).

Returns structured JSON on stdout for the SKILL.md consumer:

    {"committed": bool, "reason": "...", "commit_sha": "..."}

Idempotent — a second invocation with a clean tree finds no diff and
exits without committing.

Usage:
    uv run finalize_security_compliance.py --project-root <path> \
        --scan-id <id>
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[4] / "shared" / "scripts" / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402


# Compliance dir lives at this path inside the project. Kept as a
# module-level constant so tests can override via monkeypatching if
# layout changes downstream.
COMPLIANCE_DIR = ".shipwright/compliance"

# Files that signal "this project went through the orchestrator pipeline".
# Their presence is what distinguishes pipeline-mode security from
# standalone-mode security.
PIPELINE_MARKER = _sp.name("project_config")


def _is_pipeline_mode(project_root: Path) -> bool:
    try:
        return (_sp.path("project_config", project_root)).exists()
    except _sp.LayoutError:  # two copies or an unfinished move: a project config is there (R1e-2)
        return True


def _is_ci_or_noninteractive() -> bool:
    if os.environ.get("CI", "").strip():
        return True
    if os.environ.get("SHIPWRIGHT_NON_INTERACTIVE", "").strip():
        return True
    return False


def _generator_error_detail(proc: subprocess.CompletedProcess) -> str:
    """Best diagnostic for a non-zero ``update_compliance.py`` exit.

    On a generator-error exit it writes ``{"success": false, "generator_errors":
    [...]}`` to STDOUT and leaves stderr EMPTY (the failure is a caught exception
    turned into structured JSON, never a traceback) — the reverse of where a
    caller looks by default. Prefer that structured detail; fall back to stderr
    for any other failure (missing script, uv/venv error, timeout).
    """
    try:
        payload = json.loads(proc.stdout)
    except (json.JSONDecodeError, TypeError):
        payload = None
    errors = payload.get("generator_errors") if isinstance(payload, dict) else None
    valid = [e for e in errors if isinstance(e, dict)] if isinstance(errors, list) else []
    if valid:
        return "; ".join(
            f"{e.get('report')}: {e.get('error')}: {e.get('detail')}" for e in valid
        )
    return (proc.stderr or "")[:300]


def _find_compliance_plugin(anchor: Path) -> Path:
    """Root of the compliance plugin, for the repo AND the installed plugin cache.

    Repo: ``plugins/shipwright-compliance``. Cache: the newest
    ``<cache>/shipwright/shipwright-compliance/<version>``. The shared resolver
    is loaded by path (ADR-045: no ``lib`` import from a plugin script; the same
    loader block lives in ``shipwright-run`` ``orchestrator_pkg/constants.py`` and
    ``shipwright-grade`` ``sibling_bridge.py`` — keep the three in step); if it
    cannot be loaded the repo-layout guess is returned, so the caller's
    ``missing: <path>`` error still names a concrete place.
    """
    plugin = anchor.resolve().parents[2]  # plugins/shipwright-security | <cache>/…/<version>
    resolver = plugin.parent.parent / "shared" / "scripts" / "lib" / "sibling_plugin.py"
    try:
        spec = importlib.util.spec_from_file_location("_shipwright_sibling_plugin", resolver)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        found = module.find_sibling_plugin(
            anchor, "shipwright-compliance", require="scripts/tools/update_compliance.py",
        )
    except Exception:  # noqa: BLE001 - a path probe must degrade to the repo guess, never raise
        sys.modules.pop("_shipwright_sibling_plugin", None)
        found = None
    return found or plugin.parent / "shipwright-compliance"


def _run_update_compliance(project_root: Path) -> dict:
    """Invoke ``update_compliance.py --phase security`` and return its JSON.

    Test seam — monkeypatched in unit tests to simulate no-diff /
    diff-producing runs without depending on the real renderer.
    """
    compliance_plugin = _find_compliance_plugin(Path(__file__))
    script = compliance_plugin / "scripts" / "tools" / "update_compliance.py"
    if not script.exists():
        return {"updated_reports": [], "error": f"missing: {script}"}

    # `uv run --project`, not `sys.executable`: `update_compliance.py` needs
    # jsonschema/pyyaml, declared only in the compliance plugin's own
    # pyproject.toml. `sys.executable` is this (security) plugin's own venv,
    # which carries neither — cross-plugin ModuleNotFoundError otherwise
    # (same class of bug as finalize_iterate.py._update_compliance). Unlike
    # the old `sys.executable` call, `uv` is an external binary that can be
    # absent or need a slow first-time sync — caught below, where the old
    # call never needed a try/except at all.
    try:
        proc = subprocess.run(
            ["uv", "run", "--project", str(compliance_plugin), "python", str(script),
             "--project-root", str(project_root),
             "--phase", "security"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=60, cwd=str(project_root),
        )
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {"updated_reports": [], "error": f"{type(exc).__name__}: {exc}"}
    if proc.returncode != 0 or not proc.stdout.strip():
        return {
            "updated_reports": [],
            "error": f"non-zero exit {proc.returncode}: {_generator_error_detail(proc)}",
        }
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"updated_reports": [], "error": f"invalid JSON: {exc}"}


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True, text=True, encoding="utf-8", timeout=15,
        check=False,
    )


def _compliance_dirty(project_root: Path) -> bool:
    """Return True iff any file under ``.shipwright/compliance/`` is dirty.

    Uses ``git status --porcelain -- <dir>`` so the check is git-aware
    (untracked + modified + deleted all surface as dirty).
    """
    proc = _git(["status", "--porcelain", "--", COMPLIANCE_DIR], cwd=project_root)
    if proc.returncode != 0:
        return False
    return bool(proc.stdout.strip())


def finalize(project_root: Path, *, scan_id: str) -> dict:
    """Orchestrate the Step 7.5 finalize. Returns structured result dict.

    See module docstring for skip semantics and the commit message shape.
    """
    project_root = Path(project_root).resolve()

    if not _is_pipeline_mode(project_root):
        return {
            "committed": False,
            "reason": "standalone mode (no shipwright_project_config.json) — pipeline-only step",
        }

    if _is_ci_or_noninteractive():
        return {
            "committed": False,
            "reason": "CI / non-interactive env detected — step skipped",
        }

    regen = _run_update_compliance(project_root)
    if "error" in regen:
        return {
            "committed": False,
            "reason": f"update_compliance failed: {regen['error']}",
        }

    if not _compliance_dirty(project_root):
        return {
            "committed": False,
            "reason": "compliance unchanged after security scan — no diff to commit",
        }

    # Stage + commit.
    add = _git(["add", COMPLIANCE_DIR], cwd=project_root)
    if add.returncode != 0:
        return {
            "committed": False,
            "reason": f"git add failed: {(add.stderr or '').strip()[:200]}",
        }

    message = (
        "chore(compliance): refresh after security scan\n"
        "\n"
        "Updated dashboard/test-evidence/change-history/sbom to reflect "
        "post-scan state.\n"
        "No FR coverage change (RTM unaffected).\n"
        "\n"
        f"Run-ID: security-{scan_id}\n"
        "Co-Authored-By: Claude <noreply@anthropic.com>"
    )
    commit = _git(["commit", "-m", message], cwd=project_root)
    if commit.returncode != 0:
        return {
            "committed": False,
            "reason": f"git commit failed: {(commit.stderr or '').strip()[:200]}",
        }

    sha_proc = _git(["rev-parse", "HEAD"], cwd=project_root)
    return {
        "committed": True,
        "reason": "compliance refreshed and committed",
        "commit_sha": sha_proc.stdout.strip(),
        "regenerated": regen.get("updated_reports", []),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Step 7.5 security compliance finalize")
    parser.add_argument("--project-root", required=True)
    parser.add_argument(
        "--scan-id", required=True,
        help="Identifier for the security scan run; appears in the "
             "commit's `Run-ID: security-<scan_id>` trailer.",
    )
    args = parser.parse_args(argv)

    result = finalize(Path(args.project_root), scan_id=args.scan_id)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("committed") or "skipped" in result.get("reason", "") or "standalone" in result.get("reason", "") or "unchanged" in result.get("reason", "") else 1


if __name__ == "__main__":
    sys.exit(main())
