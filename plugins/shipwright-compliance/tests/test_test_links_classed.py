"""``generate_file`` files declared-class tests as ``classed_tests`` (S1c), through the shared F11 decision.

The compliance session binds its OWN ``lib``/``scripts`` packages, the F11 pass lives in the shared ``tools``/``lib``:
this is the product path of the loader that swaps them for the import, so it must hold here and not only in a shared
session. Run against a real git repository, because the catalog is read at the merge-base.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

_HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE.parent))

from scripts.lib.collectors._classed_report import apply_classed  # noqa: E402
from scripts.lib.collectors.test_links import generate_file  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC156")

_SPEC = (
    "# Spec\n\n## Functional Requirements\n\n"
    "| FR | Description | Priority | Layers |\n|----|----|----|----|\n"
    "| FR-02.01 | Log in | Must | unit |\n\n### FR-02.01 — Log in\n\n"
    "- (E) [AC01] Given a user, when they log in, then they see the dashboard.\n"
)
_CATALOG = {"version": 1, "files": {"tests/test_a.py": ["infra"]}}
_OLD = "def test_old():\n    assert 1 + 1 == 2\n"
_MARKED = '\n\nimport pytest\n\n\n@pytest.mark.covers_none("infra")\ndef test_probe():\n    assert True\n'


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True)


def _commit(root: Path, files: dict[str, str]) -> None:
    for rel, body in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "c")


def _repo(tmp_path: Path, *commits: dict[str, str]) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    for key, value in (("user.email", "t@t.dev"), ("user.name", "t"), ("commit.gpgsign", "false")):
        _git(root, "config", key, value)
    _git(root, "symbolic-ref", "HEAD", "refs/heads/main")
    _commit(root, commits[0])
    if len(commits) > 1:
        _git(root, "checkout", "-q", "-b", "feature")
        for files in commits[1:]:
            _commit(root, files)
    return root


def _manifest(root: Path) -> dict:
    out = generate_file(root)
    return json.loads(out.read_text(encoding="utf-8"))


def _base() -> dict[str, str]:
    return {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": _OLD,
            ".shipwright/config/shipwright_test_classes.json": json.dumps(_CATALOG)}


def test_a_branch_adding_a_declared_test_lists_it_under_its_class_only(tmp_path):
    root = _repo(tmp_path, _base(), {"tests/test_a.py": _OLD + _MARKED})
    manifest = _manifest(root)
    assert manifest["classed_tests"] == {"infra": ["tests/test_a.py::test_probe"]}
    assert "tests/test_a.py::test_probe" not in manifest["untagged_tests"]
    assert not [t for n in manifest["requirements"].values() for ls in n["tests"].values() for t in ls]


def test_a_tree_at_rest_reads_its_own_committed_catalog(tmp_path):
    root = _repo(tmp_path, {**_base(), "tests/test_a.py": _OLD + _MARKED})
    assert _manifest(root)["classed_tests"] == {"infra": ["tests/test_a.py::test_probe"]}


def test_a_catalog_entry_added_with_the_test_grants_nothing(tmp_path):
    base = {k: v for k, v in _base().items() if "test_classes" not in k}
    root = _repo(tmp_path, base, {"tests/test_a.py": _OLD + _MARKED,
                                  ".shipwright/config/shipwright_test_classes.json": json.dumps(_CATALOG)})
    manifest = _manifest(root)
    assert "classed_tests" not in manifest and "tests/test_a.py::test_probe" in manifest["untagged_tests"]


def test_the_written_manifest_still_validates_against_the_schema(tmp_path):
    root = _repo(tmp_path, {**_base(), "tests/test_a.py": _OLD + _MARKED})
    schema = json.loads((_HERE.parent / "scripts" / "lib" / "traceability_schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(_manifest(root))


def test_apply_classed_leaves_a_manifest_without_classes_untouched():
    manifest = {"untagged_tests": ["a::t"]}
    assert apply_classed(manifest, {}) == {"untagged_tests": ["a::t"]}
    assert apply_classed(manifest, {"a::t": "infra"}) == {"untagged_tests": [], "classed_tests": {"infra": ["a::t"]}}


def test_a_test_linked_to_a_requirement_is_never_filed_as_classed(capsys):
    manifest = {"untagged_tests": [], "requirements": {"01::FR-02.01": {"tests": {"unit": [{"id": "a::t"}]}}}}
    assert apply_classed(manifest, {"a::t": "infra"}) == {"untagged_tests": [], "requirements": manifest["requirements"]}
    assert "linked to a requirement" in capsys.readouterr().err
