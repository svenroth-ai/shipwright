"""Declared-class tests in the traceability output: ``classed_tests`` (class -> test ids), never under a requirement.

A test that proves no requirement declares a shipped class (``lib/test_class_marks.py``). Finishing (F11) honours or
refuses each declaration; the traceability output must read the SAME decision, so this module does not parse a marker
or read a catalog: it loads the shared entry point ``tools/verifiers/_tag_binding_class_report.py`` (the F11 gate's own
pass over the whole tree, catalog as of the merge-base) and files what it honours. A test it does NOT honour stays
where it was, among the untagged tests.

The shared verifiers import the shared ``lib``/``tools`` packages, which this plugin also has (its own ``scripts/lib``),
so the import goes through the same save-clear-import-restore dance as ``_lib_loader.load_shared_lib`` and leaves no
lasting ``sys.modules`` change. The honoured set is only computed for the artifact ``generate_file`` writes - the
base/head manifests F11 regenerates are built WITHOUT it, so the gate never reads its own output.

A shipped vocabulary that cannot be read means no test is classed here (a stderr line says so): the report is
informational, and nothing in it may claim a class the gate has not honoured.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

__all__ = ["apply_classed", "classed_tests"]

_SHARED_SCRIPTS = Path(__file__).resolve().parents[5] / "shared" / "scripts"
_ENTRY = "tools.verifiers._tag_binding_class_report"
_CACHE: dict[str, object] = {}


def _load():
    cached = _CACHE.get(_ENTRY)
    if cached is not None:
        return cached
    roots = ("lib", "tools")
    saved = {k: v for k, v in sys.modules.items() if k in roots or k.startswith(("lib.", "tools."))}
    for key in saved:
        sys.modules.pop(key, None)
    saved_path = list(sys.path)
    sys.path.insert(0, str(_SHARED_SCRIPTS))
    try:
        # _ENTRY is a module-level literal of this file: no argument, config or env var steers this import.
        # nosemgrep: python.lang.security.audit.non-literal-import.non-literal-import
        module = importlib.import_module(_ENTRY)
        _CACHE[_ENTRY] = module
        return module
    finally:
        sys.path[:] = saved_path
        for key in [k for k in sys.modules if k in roots or k.startswith(("lib.", "tools."))]:
            sys.modules.pop(key, None)
        sys.modules.update(saved)


def classed_tests(project_root, manifest: dict) -> dict[str, str]:
    """Test id -> class for every test finishing honours as a declared class; ``{}`` when none, or when the
    answer cannot be computed (reported on stderr, never raised: the traceability regen must not stop for it)."""
    try:
        result = _load().tree_class_report(project_root, manifest)
    except Exception as exc:  # noqa: BLE001 - informational output: a missing vocabulary or git must not stop a regen
        sys.stderr.write(f"[test_links] declared classes not reported ({type(exc).__name__}: {exc})\n")
        return {}
    for line in result.warnings:
        sys.stderr.write(f"[test_links] {line}\n")
    return dict(result.classed)


def apply_classed(manifest: dict, classed: dict[str, str]) -> dict:
    """File ``classed`` (test id -> class) into ``manifest``: ``classed_tests`` {class: [ids]} appears, the ids
    leave ``untagged_tests``. Nothing is added for an empty ``classed`` (a repo without classes is byte-identical)."""
    linked = {link["id"] for node in (manifest.get("requirements") or {}).values()
              for links in (node.get("tests") or {}).values() for link in links}
    for test in sorted(linked & set(classed)):  # fail closed: a test under a requirement is never ALSO reported as classed
        sys.stderr.write(f"[test_links] {test} is linked to a requirement, so it is not reported as classed\n")
    classed = {t: c for t, c in classed.items() if t not in linked}
    if not classed:
        return manifest
    grouped: dict[str, list[str]] = {}
    for test, label in sorted(classed.items()):
        grouped.setdefault(label, []).append(test)
    manifest["classed_tests"] = dict(sorted(grouped.items()))
    manifest["untagged_tests"] = [t for t in manifest.get("untagged_tests") or [] if t not in classed]
    return manifest
