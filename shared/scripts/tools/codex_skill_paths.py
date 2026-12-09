"""Skill-prose path rewrite and project-file shipping for build_codex_plugin.py.

A bundled skill is flattened to ``skills/<name>/`` while its plugin's scripts
move to ``origin/<plugin>/scripts/`` and ``shared/`` to the bundle root, so the
paths a skill's own command lines carry (``${CLAUDE_PLUGIN_ROOT}/scripts/...``,
``${CLAUDE_PLUGIN_ROOT}/../../shared/...``, ``--project "${CLAUDE_PLUGIN_ROOT}"``)
point at nothing inside the bundle. The hook commands already get the same
rewrite (``codex_hook_merge._rewrite_command``); this module applies that one
rule to the markdown a skill carries (``SKILL.md`` and its ``references/``), and
ships the two files ``uv run --project`` needs next to the plugin's scripts.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from codex_hook_merge import _PLACEHOLDER, _rewrite_command

PROSE_SUFFIXES = {".md"}
# What ``uv run --project "${CLAUDE_PLUGIN_ROOT}/origin/<plugin>"`` reads there.
PROJECT_FILES = ("pyproject.toml", "uv.lock")
# Skills are flattened to ``<bundle>/skills/<name>/``, the same shape as in a plugin
# (``<plugin>/skills/<name>/``), so a path into the skill tree is already right in the bundle.
_SKILLS_PREFIX = f"{_PLACEHOLDER}/skills/"
_SKILLS_SENTINEL = "\x00SHIPWRIGHT_SKILLS_ROOT\x00"


def rewrite_skill_prose(skill_dir: Path, origin_plugin: str) -> None:
    """Rewrite ``${CLAUDE_PLUGIN_ROOT}`` paths in every markdown file under the
    bundled *skill_dir* to the bundle's layout. Bytes in, bytes out, so line
    endings are kept."""
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file() or path.suffix not in PROSE_SUFFIXES:
            continue
        text = path.read_bytes().decode("utf-8")
        rewritten = _rewrite_command(text.replace(_SKILLS_PREFIX, _SKILLS_SENTINEL), origin_plugin)
        rewritten = rewritten.replace(_SKILLS_SENTINEL, _SKILLS_PREFIX)
        if rewritten != text:
            path.write_bytes(rewritten.encode("utf-8"))


def ship_project_files(plugin_dir: Path, origin_dir: Path) -> None:
    """Copy the plugin's ``pyproject.toml`` and ``uv.lock`` (when present) to
    ``origin/<plugin>/`` so ``--project`` there has a project to resolve."""
    for name in PROJECT_FILES:
        src = plugin_dir / name
        if src.is_file():
            origin_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, origin_dir / name)
