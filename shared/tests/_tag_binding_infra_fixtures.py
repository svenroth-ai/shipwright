"""Shared fixtures for the test-tag gate's infrastructure-class tests (split for bloat hygiene).

Hand-built manifests and a runner over :func:`evaluate` with the catalog passed in as
the set the gate read at the merge-base. Used by ``test_tag_binding_infra_class.py``
and ``test_tag_binding_infra_corrections.py``.
"""

from __future__ import annotations

from tools.verifiers._tag_binding_core import evaluate

F = "shared/tests/test_harness.py"
TID = f"{F}::test_probe"
OLD = "def test_old():\n    assert 1 + 1 == 2\n"
MARK = '@pytest.mark.covers_none("tooling")\n'
PROBE = "def test_probe():\n    assert True\n"


def _manifest(untagged=(), links=(), acs=None):
    tests = {"unit": [{"id": t, "path": t} for t in links]}
    ac_nodes = {ac: {"tests": {"unit": [{"id": t, "path": t} for t in ts]}} for ac, ts in (acs or {}).items()}
    return {"requirements": {"01::FR-01.11": {"tests": tests, "acs": ac_nodes}},
            "untagged_tests": sorted(untagged), "orphans": [], "invalid_tags": [],
            "bare_fr_bindings": [(t, "FR-01.11") for t in links]}


def _run(base_m, head_m, base_files, head_files, catalog=frozenset({F}), exemptions=()):
    changed = set(base_files) | set(head_files)

    def read(path, side):
        return (base_files if side == "base" else head_files).get(path, "")

    return evaluate(base_m, head_m, changed, read, list(exemptions), set(), catalog)


def _added(src: str, catalog=frozenset({F})):
    return _run(_manifest([f"{F}::test_old"]), _manifest([f"{F}::test_old", TID]),
                {F: OLD}, {F: OLD + "\n\n" + src}, catalog)


def _kinds(v):
    return [(k, t) for k, t, _w in v.findings]
