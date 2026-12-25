"""Every production caller of the path resolver answers ``LayoutError`` or is listed here with why not (R1e-2c).

A file that reads a moving Shipwright file through ``shipwright_paths`` either handles ``LayoutError`` itself
(it names the exception) or is listed in ``PROPAGATES`` with the reason a propagating exception is the right answer:
the exception text IS the fix text, and none of these is a hook or an exit-code gate (those are handled by name).
A new caller that is in neither place fails here, so the next module cannot bring back a silent swallow or a
misleading traceback. A listed file that now handles the exception, or no longer calls the resolver, fails too.
Limits: it finds calls through any alias of the module or a direct import of the function; it is per file (one handler
anywhere in a file covers every call in it): it proves someone looked at the call, not that the answer is right (the per-module tests pin that).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.11")

REPO = Path(__file__).resolve().parents[2]
CALL = re.compile(r"(?:_sp|shipwright_paths|\bsp)\.(?:path|json_path_or_none)\s*\(")
FUNCS = ("path", "path_for_write", "json_path_or_none")
SKIP_PARTS = ("/tests/", "/testkit/", "/.worktrees/", "/node_modules/", "/.venv/")

V = "F11 verifier: an unreadable layout is an error and a STOP, with the fix text in the message"
L = "library: the exception reaches a caller that decides (a gate, a hook or a CLI listed elsewhere)"
T = "CLI tool, not a gate or a hook: exits non-zero with the fix text instead of guessing"

PROPAGATES: dict[str, str] = {
    "shared/scripts/tools/verifiers/_iterate_latest.py": V,
    "shared/scripts/tools/verifiers/_iterate_run_id.py": V,
    "shared/scripts/tools/verifiers/_migration_check.py": V,
    "shared/scripts/tools/verifiers/_project_gate_manifest.py": V,
    "shared/scripts/tools/verifiers/_project_gate_wiring.py": V,
    "shared/scripts/tools/verifiers/_test_gate_extras.py": V,
    "shared/scripts/tools/verifiers/_test_gate_fidelity.py": V,
    "shared/scripts/tools/verifiers/adopt_compliance.py": V,
    "shared/scripts/tools/verifiers/agents_md_completion_check.py": V,
    "shared/scripts/tools/verifiers/brief_design_checks.py": V,
    "shared/scripts/tools/verifiers/build_checks.py": V,
    "shared/scripts/tools/verifiers/ci_supplychain_ack_store.py": V,
    "shared/scripts/tools/verifiers/common.py": V,
    "shared/scripts/tools/verifiers/compliance_compliance.py": V,
    "shared/scripts/tools/verifiers/deploy_checks.py": V,
    "shared/scripts/tools/verifiers/deploy_compliance.py": V,
    "shared/scripts/tools/verifiers/design_checks.py": V,
    "shared/scripts/tools/verifiers/iterate_checks.py": V,
    "shared/scripts/tools/verifiers/plan_checks.py": V,
    "shared/scripts/tools/verifiers/project_checks.py": V,
    "shared/scripts/tools/verifiers/quality_checks.py": V,
    "shared/scripts/tools/verifiers/silent_revert_declarations.py": V,
    "plugins/shipwright-adopt/scripts/lib/config_writer.py": L,
    "plugins/shipwright-adopt/scripts/lib/inherited_baseline.py": L,
    "plugins/shipwright-build/scripts/lib/config.py": L,
    "plugins/shipwright-build/scripts/lib/sections.py": L,
    "plugins/shipwright-compliance/scripts/audit/group_b.py": L,
    "plugins/shipwright-compliance/scripts/audit/group_g.py": L,
    "plugins/shipwright-compliance/scripts/lib/audit_disclosure.py": L,
    "plugins/shipwright-compliance/scripts/lib/collectors/_common.py": L,
    "plugins/shipwright-compliance/scripts/lib/collectors/_test_links_io.py": L,
    "plugins/shipwright-compliance/scripts/lib/thresholds.py": L,
    "plugins/shipwright-run/scripts/lib/orchestrator_pkg/config_io.py": L,
    "plugins/shipwright-run/scripts/lib/orchestrator_pkg/gate_run_id.py": L,
    "plugins/shipwright-run/scripts/lib/phase_task_core.py": L,
    "plugins/shipwright-run/scripts/lib/phase_task_planning.py": L,
    "plugins/shipwright-run/scripts/lib/phase_validators_late.py": L,
    "plugins/shipwright-run/scripts/lib/phase_validators_split.py": L,
    "plugins/shipwright-run/scripts/lib/single_session/orchestrator_context.py": L,
    "plugins/shipwright-test/scripts/lib/performance_check.py": L,
    "plugins/shipwright-test/scripts/lib/screenshot_check.py": L,
    "shared/scripts/dev_server/profile_config.py": L,
    "shared/scripts/dev_server/state.py": L,
    "shared/scripts/github_triage/state.py": L,
    "shared/scripts/lib/ac_mode.py": L,
    "shared/scripts/lib/ac_suggest.py": L,
    "shared/scripts/lib/adr_collision_baseline.py": L,
    "shared/scripts/lib/autonomous_rules.py": L,
    "shared/scripts/lib/bloat_baseline.py": L,
    "shared/scripts/lib/ci_groups.py": L,
    "shared/scripts/lib/ci_groups_windows.py": L,
    "shared/scripts/lib/config.py": L,
    "shared/scripts/lib/drift_anchor.py": L,
    "shared/scripts/lib/event_context_query.py": L,
    "shared/scripts/lib/events_fold.py": L,
    "shared/scripts/lib/external_review_config.py": L,
    "shared/scripts/lib/fr_cluster_evidence.py": L,
    "shared/scripts/lib/iterate_entry.py": L,
    "shared/scripts/lib/manifest_sync_paths.py": L,
    "shared/scripts/lib/phase_history.py": L,
    "shared/scripts/lib/phase_quality/_engagement.py": L,
    "shared/scripts/lib/phase_quality/_resolution.py": L,
    "shared/scripts/lib/plan_design_check.py": L,
    "shared/scripts/lib/required_checks_drift.py": L,
    "plugins/shipwright-adopt/scripts/tools/backfill_phase_tasks.py": T,
    "plugins/shipwright-adopt/scripts/tools/generate_adoption_artifacts.py": T,
    "plugins/shipwright-build/scripts/checks/setup_implementation_session.py": T,
    "plugins/shipwright-build/scripts/tools/update_section_state.py": T,
    "plugins/shipwright-compliance/scripts/tools/update_compliance.py": T,
    "plugins/shipwright-deploy/scripts/checks/validate-deploy.py": T,
    "plugins/shipwright-plan/scripts/checks/write-plan-config.py": T,
    "plugins/shipwright-project/scripts/checks/write-project-config.py": T,
    "plugins/shipwright-project/scripts/write_run_config.py": T,
    "plugins/shipwright-security/scripts/tools/generate_security_report.py": T,
    "plugins/shipwright-test/scripts/tools/boundary_coverage_report.py": T,
    "plugins/shipwright-test/scripts/tools/merge_boundary_coverage.py": T,
    "shared/scripts/accepted_risks.py": T,
    "shared/scripts/artifact_sync.py": T,
    "shared/scripts/inline_suppression_baseline.py": T,
    "shared/scripts/playwright_setup.py": T,
    "shared/scripts/profile_consumer.py": T,
    "shared/scripts/tools/append_iterate_entry.py": T,
    "shared/scripts/tools/append_phase_history.py": T,
    "shared/scripts/tools/archive_split.py": T,
    "shared/scripts/tools/grill_trace_entry_channel.py": T,
    "shared/scripts/tools/rebuild_adr_collision_baseline.py": T,
    "shared/scripts/tools/record_autonomous_decision.py": T,
    "shared/scripts/tools/record_coverage_total.py": T,
    "shared/scripts/tools/stamp_test_results.py": T,
    "shared/scripts/tools/suite_resume.py": T,
    "shared/scripts/tools/suite_units.py": T,
    "shared/scripts/validate_env.py": T,
}


def _names_layout_error(node: ast.AST) -> bool:
    return any((isinstance(n, ast.Name) and n.id in ("LayoutError", "_LAYOUT_ERROR")) or (isinstance(n, ast.Attribute) and n.attr == "LayoutError")
               or (isinstance(n, ast.Constant) and n.value == "LayoutError") for n in ast.walk(node))


def _handles(text: str) -> bool:
    """A real ``except ... LayoutError`` handler whose body does something (not only ``pass``/``continue``), or a
    ``layout_fault(...)`` call. A mention in a comment, a docstring or an import does not count.

    This proves someone looked at the call, not that the answer is right; the per-module tests pin the answers.
    """
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return False
    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler) and n.type is not None and _names_layout_error(n.type):
            if not all(isinstance(s, (ast.Pass, ast.Continue)) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and s.value.value is Ellipsis) for s in n.body):
                return True
        if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Name) and n.func.id == "layout_fault")
                                        or (isinstance(n.func, ast.Attribute) and n.func.attr == "layout_fault")):
            return True
    return False


def _dotted(node: ast.AST) -> str:
    """``a.b.c`` for a chain of names and attributes, else ``""``."""
    if isinstance(node, ast.Name):
        return node.id
    return f"{_dotted(node.value)}.{node.attr}" if isinstance(node, ast.Attribute) and _dotted(node.value) else ""


def _calls_resolver(text: str) -> bool:
    """A real call to ``path`` / ``json_path_or_none`` of the resolver: through the usual receivers
    (``_sp``, ``shipwright_paths``, ``sp``), through any alias of the module, or through a direct import of the
    function (``from shipwright_paths import path as resolve``), parenthesised or not. Found in the AST, not by regex."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return bool(CALL.search(text))
    receivers = {"_sp", "shipwright_paths", "sp"}
    direct: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            receivers |= {a.asname or a.name for a in n.names if a.name.split(".")[-1] == "shipwright_paths"}
        elif isinstance(n, ast.ImportFrom):
            for a in n.names:
                if a.name == "shipwright_paths" and a.asname:
                    receivers.add(a.asname)
                elif (n.module or "").split(".")[-1] == "shipwright_paths" and a.name in FUNCS:
                    direct.add(a.asname or a.name)
    return any(isinstance(n, ast.Call) and (
        (isinstance(n.func, ast.Attribute) and n.func.attr in FUNCS and _dotted(n.func.value) in receivers)
        or (isinstance(n.func, ast.Name) and n.func.id in direct)) for n in ast.walk(tree))


def _callers() -> dict[str, str]:
    found: dict[str, str] = {}
    for top in (REPO / "shared", REPO / "plugins"):
        for p in top.rglob("*.py"):
            rel = "/" + p.relative_to(REPO).as_posix()
            if any(s in rel for s in SKIP_PARTS) or p.name.startswith("test_"):
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            if _calls_resolver(text):
                found[rel.lstrip("/")] = text
    return found


def test_every_resolver_caller_handles_layout_error_or_is_listed_with_a_reason():
    callers = _callers()
    unlisted = sorted(f for f, t in callers.items() if not _handles(t) and f not in PROPAGATES)
    assert not unlisted, (
        "These files read a moving Shipwright file but neither handle LayoutError nor appear in PROPAGATES. "
        "Answer it by the module's role (gate: fail closed with the fix text; hook: take the default and say why; "
        "probe over a foreign root: count it as a project), or list it with the reason: " + ", ".join(unlisted))


def test_the_propagates_list_stays_true():
    callers = _callers()
    stale = sorted(f for f in PROPAGATES if f not in callers)
    handled = sorted(f for f in PROPAGATES if f in callers and _handles(callers[f]))
    assert not stale, "listed but no longer a resolver caller (remove): " + ", ".join(stale)
    assert not handled, "listed but now handles LayoutError itself (remove): " + ", ".join(handled)


def test_the_handler_check_rejects_a_mention_and_a_swallow():
    assert not _handles("# LayoutError is handled elsewhere\nx = 1\n")
    assert not _handles("try:\n    f()\nexcept LayoutError:\n    pass\n")
    assert _handles("try:\n    f()\nexcept LayoutError as exc:\n    print(exc)\n")
    assert _handles("try:\n    f()\nexcept (OSError, _sp.LayoutError):\n    return 1\n")
    assert _handles("fault = layout_fault(root)\n")


def test_the_inventory_sees_a_call_with_a_space_before_the_bracket_and_a_swallow_by_ellipsis():
    assert _calls_resolver("_sp.path (\"x\", root)\n")
    assert not _handles("try:\n    f()\nexcept LayoutError:\n    ...\n")


def test_the_inventory_finds_aliased_and_directly_imported_resolver_calls():
    assert _calls_resolver("import shipwright_paths as paths\npaths.path('k', r)\n")
    assert _calls_resolver("from shipwright_paths import path as resolve\nresolve('k', r)\n")
    assert _calls_resolver("(_sp.path)('k', r)\n")
    assert not _calls_resolver("import os\nos.path.join('a', 'b')\n")


def test_the_inventory_finds_an_unaliased_qualified_import():
    assert _calls_resolver("import lib.shipwright_paths\nlib.shipwright_paths.path('k', r)\n")
