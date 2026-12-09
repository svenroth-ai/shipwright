"""reuse_bridge — import the compliance + shared helpers G2 reuses (ADR-045).

The security/dependency signals reuse battle-tested code rather than re-deriving
severity buckets or license classification:

- ``collectors.collect_dependencies`` + ``sbom_render`` (license classification)
  and ``ci_security`` (severity summary + the *never-a-false-CRITICAL* grade
  guard) live in **shipwright-compliance** and import via absolute
  ``scripts.lib.*`` — so the compliance plugin root goes on ``sys.path`` and they
  import normally (mirrors :mod:`engine_bridge`).
- ``security_findings._findings_from_sarif`` (suppression-aware SARIF parse)
  lives in **shared/scripts** as a bare top-level module.

Every loader is **lazy + cached**: a run that never grades deps/security never
pays the import, and no eager ``scripts.lib`` binding shadows a sibling plugin's
own namespace in a combined pytest run (the ADR-045 collision the engine bridge
already documents). Bare grader modules are never imported as ``scripts.lib.*``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Callable

from engine_bridge import compliance_plugin_root

_ENV_SHARED_ROOT = "SHIPWRIGHT_GRADE_SHARED_ROOT"

_CACHE: dict[str, Any] = {}


class ReuseUnavailableError(RuntimeError):
    """A reused compliance or shared helper could not be located/imported."""


def _shared_scripts_root() -> Path | None:
    """Locate ``shared/scripts`` (monorepo layout or env override)."""
    override = os.environ.get(_ENV_SHARED_ROOT)
    if override:
        cand = Path(override)
        return cand if (cand / "security_findings.py").is_file() else None
    # plugins/shipwright-grade/scripts/lib/reuse_bridge.py -> repo root.
    repo_root = Path(__file__).resolve().parents[4]
    cand = repo_root / "shared" / "scripts"
    return cand if (cand / "security_findings.py").is_file() else None


def _ensure_compliance_on_path() -> None:
    root = compliance_plugin_root()
    if root is None:
        raise ReuseUnavailableError(
            "could not locate shipwright-compliance (set "
            "SHIPWRIGHT_GRADE_COMPLIANCE_ROOT to its plugin root)")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


def _cached(key: str, factory: Callable[[], Any]) -> Any:
    if key not in _CACHE:
        _CACHE[key] = factory()
    return _CACHE[key]


def load_collect_dependencies() -> Callable[[Path], list]:
    """``collectors.collect_dependencies`` — lockfile/manifest → deps + licenses."""
    def _factory():
        _ensure_compliance_on_path()
        from scripts.lib.collectors import collect_dependencies  # type: ignore
        return collect_dependencies
    return _cached("collect_dependencies", _factory)


def load_license_classifier() -> tuple[Callable, Callable]:
    """``sbom_render`` ``(_classify, is_copyleft)`` — the SBOM license partition."""
    def _factory():
        _ensure_compliance_on_path()
        from scripts.lib.sbom_render import _classify, is_copyleft  # type: ignore
        return (_classify, is_copyleft)
    return _cached("license_classifier", _factory)


def load_installed_overlay() -> Callable[[Path, Path, list[Any]], list[Any]]:
    """``(committed, installed, rows) -> rows``: fill what the commit leaves open.

    Only installed packages are read from ``installed``, never its manifests or
    lockfiles, with the SBOM collectors' own readers and merge. A row names no
    manifest: where two npm folders install one package differently, the first counts.
    """
    def _factory():
        _ensure_compliance_on_path()
        from scripts.lib.collectors._dep_merge import merge_dependencies  # type: ignore
        from scripts.lib.collectors._license_const import NOT_INSTALLED, UNKNOWN_LICENSE  # type: ignore
        from scripts.lib.collectors._npm_license import _installed_package_json  # type: ignore
        from scripts.lib.collectors._venv_scan import (  # type: ignore
            detect_python_license_across,
            iter_all_site_packages,
        )
        from scripts.lib.collectors.sbom import _find_manifests  # type: ignore

        def npm_package(folders: list[Path], name: str) -> dict | None:
            for folder in folders:
                path = _installed_package_json(folder, name)
                if path is not None and path.is_file():
                    try:
                        data = json.loads(path.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        data = None
                    return data if isinstance(data, dict) else {}
            return None

        def overlay(committed: Path, installed: Path, rows: list[Any]) -> list[Any]:
            site_packages = iter_all_site_packages(installed)
            folders = [installed / p.parent.relative_to(committed)
                       for p in _find_manifests(committed)["npm"]]
            for dep in rows:
                if dep.ecosystem != "npm":
                    if dep.license == NOT_INSTALLED:
                        dep.license = detect_python_license_across(dep.name, site_packages)
                    continue
                package = npm_package(folders, dep.name)
                if package is None:
                    continue
                version = package.get("version")
                if dep.declared and isinstance(version, str) and version.strip():
                    dep.version, dep.declared = version, False
                if dep.license == NOT_INSTALLED:
                    found = package.get("license")
                    found = found.get("type") if isinstance(found, dict) else found
                    ok = isinstance(found, str) and found.strip()
                    dep.license = found if ok else UNKNOWN_LICENSE
            return merge_dependencies(rows)[0]
        return overlay
    return _cached("installed_overlay", _factory)


def load_security_grade() -> tuple[Callable, Callable]:
    """``ci_security`` ``(summarize_ci_security, grade_security_signal)``."""
    def _factory():
        _ensure_compliance_on_path()
        from scripts.lib.ci_security import (  # type: ignore
            grade_security_signal,
            summarize_ci_security,
        )
        return (summarize_ci_security, grade_security_signal)
    return _cached("security_grade", _factory)


def load_compliance_ingest() -> tuple[Callable, Callable]:
    """``(collect_all, build_grade_inputs)`` — the authoritative-read adapter.

    G4 authoritative path: a target with a healthy ``.shipwright/`` event log +
    RTM is graded from its OWN records (not a heuristic projection). ``collect_all``
    (the compliance data collector, repo-agnostic) walks the target's event log,
    requirements, deps + config; ``build_grade_inputs`` maps that ``ComplianceData``
    onto the same ``GradeInputs`` the dashboard uses — so an authoritative
    grader-grade equals the dashboard grade by construction (one adapter, one
    engine). Both import via absolute ``scripts.lib.*`` (compliance root on path).
    """
    def _factory():
        _ensure_compliance_on_path()
        from scripts.lib._control_block import build_grade_inputs  # type: ignore
        from scripts.lib.data_collector import collect_all  # type: ignore
        return (collect_all, build_grade_inputs)
    return _cached("compliance_ingest", _factory)


def load_findings_from_sarif() -> Callable[[Path], list | None]:
    """``security_findings._findings_from_sarif`` — suppression-aware SARIF parse."""
    def _factory():
        root = _shared_scripts_root()
        if root is None:
            raise ReuseUnavailableError(
                "could not locate shared/scripts/security_findings.py (set "
                "SHIPWRIGHT_GRADE_SHARED_ROOT)")
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from security_findings import _findings_from_sarif  # type: ignore
        return _findings_from_sarif
    return _cached("findings_from_sarif", _factory)
