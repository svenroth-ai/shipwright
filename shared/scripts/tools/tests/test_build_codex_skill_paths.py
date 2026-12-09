"""A bundled skill's own command line must point at the command in the bundle.

dfp-grade F-18: ``skills/grade/SKILL.md`` calls
``uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py"``
while the bundle holds the command at ``origin/shipwright-grade/scripts/tools/grade.py``.
The builder rewrites those paths in skill markdown and ships the plugin's
``pyproject.toml`` + ``uv.lock`` for ``--project``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # shared/scripts/tools

from build_codex_plugin import build_bundle  # noqa: E402

from _bundle_fixtures import write_plugin, write_shared  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[4]
_VAR = "${CLAUDE_PLUGIN_ROOT}"
# A quoted or bare path that starts at the variable (prose placeholders such as "/.../x.py" are not paths).
_PATH_RE = re.compile(r'\$\{CLAUDE_PLUGIN_ROOT\}(/[^\s"\'`)<>]*)?')


def _resolve(bundle: Path, token_tail: str | None) -> Path:
    return bundle / (token_tail or "").lstrip("/")


@pytest.fixture(scope="module")
def real_bundle(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("real") / "codex-plugin"
    build_bundle(project_root=REPO_ROOT, out_dir=out)
    return out


@pytest.mark.covers("FR-01.21/AC07")
def test_fixture_skill_command_points_at_the_bundled_command(tmp_path):
    write_shared(tmp_path)
    write_plugin(tmp_path, "shipwright-alpha", own_script="x.py")
    plugin = tmp_path / "plugins" / "shipwright-alpha"
    (plugin / "scripts" / "tools").mkdir(parents=True)
    (plugin / "scripts" / "tools" / "tool.py").write_text("print(1)\n", encoding="utf-8")
    (plugin / "pyproject.toml").write_text('[project]\nname = "a"\nversion = "0"\n', encoding="utf-8")
    (plugin / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    skill = plugin / "skills" / "alpha"
    (skill / "references").mkdir()
    line = (
        f'uv run --project "{_VAR}" "{_VAR}/scripts/tools/tool.py" . '
        f'&& uv run "{_VAR}/../../shared/scripts/hooks/shared_hook.py" "{_VAR}/skills/alpha/SKILL.md"\r\n'
    )
    (skill / "SKILL.md").write_bytes(("# alpha\r\n" + line).encode())
    (skill / "references" / "r.md").write_text(line, encoding="utf-8")

    out = tmp_path / "dist"
    build_bundle(project_root=tmp_path, out_dir=out)

    for md in (out / "skills" / "alpha" / "SKILL.md", out / "skills" / "alpha" / "references" / "r.md"):
        text = md.read_bytes().decode()
        assert f'--project "{_VAR}/origin/shipwright-alpha"' in text
        assert f'"{_VAR}/origin/shipwright-alpha/scripts/tools/tool.py"' in text
        assert f'"{_VAR}/shared/scripts/hooks/shared_hook.py"' in text
        assert f'"{_VAR}/skills/alpha/SKILL.md"' in text  # a path into the skill tree is already right
        for m in _PATH_RE.finditer(text):
            assert _resolve(out, m.group(1)).exists(), m.group(0)
    assert b"\r\n" in (out / "skills" / "alpha" / "SKILL.md").read_bytes()  # line endings kept
    assert (out / "origin" / "shipwright-alpha" / "pyproject.toml").is_file()
    assert (out / "origin" / "shipwright-alpha" / "uv.lock").is_file()
    # the source skill is untouched
    assert f'"{_VAR}/scripts/tools/tool.py"' in (skill / "SKILL.md").read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.21/AC07")
def test_every_skill_command_path_in_the_real_bundle_exists(real_bundle):
    checked = 0
    for md in sorted((real_bundle / "skills").rglob("*.md")):
        text = md.read_text(encoding="utf-8")
        for m in _PATH_RE.finditer(text):
            tail = m.group(1)
            if tail is None or "/..." in tail:
                continue  # a bare variable in running text, or the "/.../x.py" placeholder
            if "{" in tail or "<" in tail or "*" in tail:
                continue  # a template, not a concrete path
            assert not tail.startswith("/scripts") and not tail.startswith("/../"), (
                f"{md.relative_to(real_bundle)}: {m.group(0)} still uses the source layout"
            )
            assert _resolve(real_bundle, tail).exists(), f"{md.relative_to(real_bundle)}: {m.group(0)}"
            checked += 1
    assert checked > 0


@pytest.mark.covers("FR-01.21/AC07")
def test_every_project_flag_in_the_real_bundle_names_a_project(real_bundle):
    pat = re.compile(r'--project "\$\{CLAUDE_PLUGIN_ROOT\}(/[^"]*)?"')
    seen = 0
    for md in sorted((real_bundle / "skills").rglob("*.md")):
        for m in pat.finditer(md.read_text(encoding="utf-8")):
            project = _resolve(real_bundle, m.group(1))
            assert (project / "pyproject.toml").is_file(), f"{md.relative_to(real_bundle)}: {m.group(0)}"
            assert (project / "uv.lock").is_file()
            seen += 1
    assert seen > 0


@pytest.mark.covers("FR-01.21/AC07")
@pytest.mark.skipif(shutil.which("uv") is None, reason="uv not installed")
@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not installed")
def test_grade_skill_line_runs_from_the_bundle(real_bundle, tmp_path):
    """The grade skill's own line, as written in the bundle (its quoting and variable kept),
    run by a shell with the plugin root variable set to the bundle, starts and grades a tiny repo."""
    skill = (real_bundle / "skills" / "grade" / "SKILL.md").read_text(encoding="utf-8")
    line = next(ln for ln in skill.splitlines() if ln.startswith("uv run --project"))
    # Only the documented placeholders are filled in: the target and the output format.
    command = line.split(" <path-or-url>")[0] + " . --format json --no-clone"

    repo = tmp_path / "tiny"
    repo.mkdir()
    git = ["git", "-c", "user.email=t@example.com", "-c", "user.name=t"]
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    (repo / "a.txt").write_text("hi\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "init"], cwd=repo, check=True)

    # The bundle is run in a copy so its tree stays as built (uv adds a .venv there).
    bundle = tmp_path / "bundle"
    shutil.copytree(real_bundle, bundle)
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": bundle.as_posix()}
    proc = subprocess.run(
        ["bash", "-c", command], cwd=repo, env=env, capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-800:]
    assert json.loads(proc.stdout)["mode"] == "heuristic"
