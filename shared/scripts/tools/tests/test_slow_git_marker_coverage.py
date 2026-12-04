"""The changelog ``slow_git`` entry of ``suite.diff_gated_markers`` stays complete and honest.

Lives in ``shared/scripts/tools/tests`` on purpose: this unit is never gated, so the guard
runs in every F0 and every CI run (FR-01.11/AC57, iterate-2026-11-29-f0-changelog-slow-git).

Both directions (registry rule):
* every changelog test file that builds a real git repository or drives the golden
  end-to-end harness is in ``mark_files``; every ``mark_files``/``trigger_paths`` entry still
  names an existing file (a stale entry silently gates nothing);
* every shared file - and every file of another plugin - the changelog code names as a
  script it runs, a module it loads by file, an import, a data file (json/toml/yaml) it
  reads by name, or any repo file it reads by a repo-root path (``REPO_ROOT / ...`` or a
  full ``shared/...`` string, any extension), is covered by ``trigger_paths``.

What this deliberately does NOT cover: the TRANSITIVE closure - modules the named files
import (490 of 860 shared files when measured) and data files only THOSE read. A change
there skips ``slow_git`` locally; CI runs it on every PR.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import PurePosixPath, Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools.suite_gating import expand, first_match  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC57")

ROOT = Path(__file__).resolve().parents[4]
PLUGIN = ROOT / "plugins" / "shipwright-changelog"
TESTS = PLUGIN / "tests"
SHARED = ROOT / "shared"

#: How a test file reaches real git or the end-to-end release harness.
REAL_GIT_SIGNALS = (
    r"""["']git["']\s*,""",  # an argv that starts with git
    r"""\b[A-Z_]*GIT[A-Z_]*\s*=\s*["']git(\.exe)?["']""",  # GIT = "git", then [GIT, "init"]
    r"""\b_?git\(\s*[\w.]+\s*,\s*["'](init|commit|push|add|tag|checkout|merge|clone)["']""",
    r"\b(git_repo|git_repo_with_tag|make_project|make_scratch|release_scratch|build_scratch)\b",
    r"\b(scenario_core|scenario_support|driver_replay|driver_cli|replay_commands)\b",
)


def _entry() -> dict:
    cfg = json.loads((ROOT / ".shipwright" / "config" / "shipwright_test_config.json").read_text(encoding="utf-8"))
    return cfg["suite"]["diff_gated_markers"]["slow_git"]


def real_git_test_files(tests: Path = TESTS, root: Path = ROOT) -> set[str]:
    """Root-relative test files with a real-git signal, or that import a test module that
    has one (``from .test_release_guard import repo``) - iterated to a fixpoint."""
    files = {f.relative_to(root).as_posix(): f.read_text(encoding="utf-8")
             for f in tests.rglob("test_*.py")}
    hits = {k for k, text in files.items() if any(re.search(p, text) for p in REAL_GIT_SIGNALS)}
    grew = True
    while grew:
        grew = False
        for k, text in files.items():
            if k not in hits and any(
                    str(PurePosixPath(k).parent / f"{m}.py") in hits
                    for m in re.findall(r"from \.(test_\w+) import", text)):
                hits.add(k)
                grew = True
    return hits


def _shared_candidates() -> dict[str, list[Path]]:
    out: dict[str, list[Path]] = {}
    for p in SHARED.rglob("*.py"):
        parts = p.relative_to(SHARED).parts
        if "tests" in parts or "__pycache__" in parts or p.name == "__init__.py":
            continue
        out.setdefault(p.name, []).append(p)
    return out


#: Module constants the changelog code anchors repo reads on, and the repo dir each means.
ANCHORS = {"REPO": "", "REPO_ROOT": "", "SHARED": "shared", "_SHARED_SCRIPTS": "shared/scripts",
           "TOOLS": "shared/scripts/tools"}


def _repo_chain(node: ast.AST) -> str | None:
    """``REPO_ROOT / "a" / "b.md"`` -> ``"a/b.md"`` (``SHARED / "x"`` -> ``"shared/x"``), else
    None. Anchored on those named constants on purpose: the same file names under a scratch
    ``root``/``repo`` local are files of the generated test project, not of this repo."""
    parts: list[str] = []
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        if not (isinstance(node.right, ast.Constant) and isinstance(node.right.value, str)):
            return None
        parts.insert(0, node.right.value)
        node = node.left
    if parts and isinstance(node, ast.Name) and node.id in ANCHORS:
        return "/".join([ANCHORS[node.id], *parts]).lstrip("/")
    return None


def repo_path_literals(text: str) -> set[str]:
    """Repo files a source reads by path, any extension: a REPO-anchored ``/`` chain, or a
    full ``shared/...`` string (e.g. the frozen-file list of test_trace_freeze)."""
    out: set[str] = set()
    for node in ast.walk(ast.parse(text)):
        chain = _repo_chain(node)
        if chain:
            out.add(chain)
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and re.fullmatch(r"shared/[\w./-]+\.\w+", node.value)):
            out.add(node.value)
    return {p for p in out if (ROOT / p).is_file()}


def _data_driven_reads() -> set[Path]:
    """Repo files the golden tests read from their OWN data: every file golden.lock.json
    freezes and every promise source in promise_list.json."""
    golden = TESTS / "golden"
    lock = json.loads((golden / "golden.lock.json").read_text(encoding="utf-8"))
    promises = json.loads((golden / "promise_list.json").read_text(encoding="utf-8"))
    entries = promises if isinstance(promises, list) else promises.get("promises", [])
    paths = [*lock.get("files", {}), *(e["source"]["file"] for e in entries)]
    return {ROOT / p for p in paths if (ROOT / p).is_file() and PLUGIN not in (ROOT / p).parents}


def named_dependencies() -> set[str]:
    """Shared files (and other plugins' files) the changelog code names directly."""
    by_name = _shared_candidates()
    own = {p.stem for p in PLUGIN.rglob("*.py")}
    found: set[Path] = set()
    for src in PLUGIN.rglob("*.py"):
        if "__pycache__" in src.parts or ".venv" in src.parts:  # a local uv venv in the plugin dir is not changelog code
            continue
        text = src.read_text(encoding="utf-8")
        for name in re.findall(r"[\"'/]([A-Za-z_0-9]+\.py)\b", text):
            if name != "__init__.py" and name[:-3] not in own:
                found.update(by_name.get(name, []))
        for folder, stem in re.findall(
                r"shared_module\([^,]+,\s*[\"']([a-z_]*)[\"']\s*,\s*[\"']([a-z_0-9]+)[\"']", text):
            found.add(SHARED / "scripts" / folder / f"{stem}.py")
        for node in ast.walk(ast.parse(text)):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import) else
                     [node.module, *(f"{node.module}.{a.name}" for a in node.names)]
                     if isinstance(node, ast.ImportFrom) and node.module and not node.level
                     else [])  # `from tools.verifiers import changelog_checks` names a file too
            for name in names:
                stem = name.split(".")[-1]
                if stem not in own:
                    found.update(by_name.get(f"{stem}.py", []))
        found.update(ROOT / p for p in repo_path_literals(text))
        for data in re.findall(r"[\"'/]([\w.-]+\.(?:json|toml|ya?ml))\b", text):
            found.update(p for p in SHARED.rglob(data)  # a data file it reads by name
                         if "tests" not in p.relative_to(SHARED).parts)
        found.update(_data_driven_reads())
        for other in re.findall(r"plugins/(shipwright-[a-z-]+/[\w/.-]+\.py)", text):
            if not other.startswith("shipwright-changelog/"):
                found.add(ROOT / "plugins" / other)
    return {p.relative_to(ROOT).as_posix() for p in found if p.is_file()}


def test_every_real_git_test_file_is_marked():
    marked = {f for g in _entry()["mark_files"] for f in expand(ROOT, g)}
    missing = sorted(real_git_test_files() - marked)
    assert not missing, (
        f"{missing} build a real git repo or drive the golden harness but are not in "
        f"suite.diff_gated_markers.slow_git.mark_files of shipwright_test_config.json - add "
        f"them, or local F0 will run them on every unrelated change again.")


def test_the_detector_sees_the_known_slow_files_and_not_the_pure_ones():
    hits = real_git_test_files()
    rel = "plugins/shipwright-changelog/tests/"
    for slow in ("test_release_stop3_commit.py", "test_release_publish.py",
                 "test_release_guard_stop3.py", "golden/test_scenarios_release.py"):
        assert rel + slow in hits
    for pure in ("test_changelog.py", "test_release_guard_commands.py"):
        assert rel + pure not in hits


@pytest.mark.parametrize("source, flagged", [
    ('import subprocess\nGIT = "git"\n\ndef test_x(tmp_path):\n'
     '    subprocess.run([GIT, "init"], cwd=tmp_path)\n', True),
    ('import subprocess\n\ndef test_x(tmp_path):\n'
     '    subprocess.run(["git", "init"], cwd=tmp_path)\n', True),
    ("from .test_seed import helper\n\ndef test_y():\n    helper()\n", True),
    ("def test_pure():\n    assert 1 + 1 == 2\n", False),
])
def test_the_detector_flags_a_new_unmarked_real_git_file(tmp_path, source, flagged):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_seed.py").write_text('def helper():\n    git(r, "init")\n', encoding="utf-8")
    (tests / "test_new.py").write_text(source, encoding="utf-8")
    assert ("tests/test_new.py" in real_git_test_files(tests, tmp_path)) is flagged


@pytest.mark.parametrize("key", ["mark_files", "trigger_paths"])
def test_every_entry_still_names_a_file(key):
    stale = [g for g in _entry()[key] if not expand(ROOT, g)]
    assert not stale, f"slow_git.{key} entries that match no file (rename?): {stale}"


def test_every_dependency_the_changelog_code_names_is_a_trigger():
    triggers = _entry()["trigger_paths"]
    uncovered = sorted(d for d in named_dependencies() if not first_match([d], triggers))
    assert not uncovered, (
        f"the changelog plugin names {uncovered} but slow_git.trigger_paths does not cover "
        f"them, so a change there would skip its real-git tests in local F0.")


def test_the_scan_finds_the_release_building_blocks():
    deps = named_dependencies()
    for known in ("shared/scripts/release_seams.py", "shared/testkit/release_scratch.py",
                  "shared/scripts/tools/get_phase_context.py",
                  "shared/scripts/tools/verifiers/changelog_checks.py",
                  "plugins/shipwright-run/scripts/lib/orchestrator.py",
                  "shared/config/gate_catalog.json",
                  ".shipwright/planning/01-adopted/spec.md",
                  "shared/templates/shipwright-gitignore.template"):
        assert known in deps


def test_the_entry_carries_its_measured_numbers():
    """The docs point at this comment for the measured saving; it must hold numbers."""
    comment = _entry().get("_comment", "")
    assert "PLACEHOLDER" not in comment and re.search(r"\d+(\.\d+)? ?min", comment), comment


def test_repo_path_literals_are_anchored_on_the_repo_root():
    src = ('SPEC = REPO_ROOT / ".shipwright/planning/01-adopted/spec.md"\n'
           'T = REPO / "shared" / "templates" / "shipwright-gitignore.template"\n'
           'N = root / ".shipwright/agent_docs/decision_log.md"\n'  # a scratch-repo file
           'R = repo / "CHANGELOG.md"\n'  # a scratch repo in a local, not this repo
           'D = REPORT_DIR / "CHANGELOG.md"\n'  # REPO as a substring is no anchor
           'S = SHARED / "templates" / "shipwright-gitignore.template"\n'
           'F = ("shared/testkit/golden_lock.py", "CHANGELOG.md")\n')
    assert repo_path_literals(src) == {".shipwright/planning/01-adopted/spec.md",
                                       "shared/templates/shipwright-gitignore.template",
                                       "shared/testkit/golden_lock.py"}


def test_the_gate_itself_is_a_trigger():
    triggers = _entry()["trigger_paths"]
    for path in ("shared/scripts/pytest_plugins/x.py",
                 "plugins/shipwright-changelog/pyproject.toml", "conftest.py"):
        assert first_match([path], triggers), path


def test_the_gate_config_is_an_implicit_trigger_in_both_places():
    """The config is resolved, never spelled in the JSON carrier (R1d may move it)."""
    from scripts.tools.suite_gating import _config_triggers, _sp, parse_gates
    gate, = parse_gates({"slow_git": _entry()}, ["shipwright-changelog"])
    assert _sp.legacy_rel("test_config") in _config_triggers()
    for path in _config_triggers():
        assert first_match([path], gate.trigger_paths), path
