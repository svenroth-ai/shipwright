"""Does a test read the plugin's own data, prose or source text? (campaign dfp-binding, unit G11)

A test that opens ``hooks.json``, ``SKILL.md``, an agent file or a schema, or pins the text of a plugin script, checks the plugin without importing the
code that a bound test would reach: no import edge says what it guards. The classifier shields such a test ("reads plugin data"). Only literal strings
are read (no whitespace in them: prose is not a path), over the test file and every helper it reaches: conftests, test-root helpers and the helper
modules outside the test roots.

Three signs: a literal whose last part names a non-Python file under the plugin root (or a glob that matches one), a literal that names a data
directory (``skills``, ``hooks``, ``agents``: a direct child of the plugin root, alone or in a path; any deeper data directory such as
``references`` only inside a path), and a literal that names a plugin ``.py`` file the test does not import (a source-text pin). Pure.
"""

from __future__ import annotations

import fnmatch
import posixpath

__all__ = ["data_hit", "plugin_data", "source_names"]

# File names every project has (a test fixture writes them into a scratch repository): alone they do not point at the plugin's own file, so they
# count only with a directory in front (``plugins/x/pyproject.toml``).
_GENERIC = {"pyproject.toml", "README.md", "readme.md", "LICENSE", "requirements.txt", "package.json", ".gitignore", "setup.py", "setup.cfg", "uv.lock", "Makefile", "CHANGELOG.md"}


def plugin_data(idx) -> dict:
    """``{"files": basenames of non-Python plugin files, "top": data directories directly under the plugin root, "dirs": every data directory,
    "py": basenames of the plugin's Python files}``. A data directory holds a non-Python file somewhere below it and no Python file directly."""
    files: set[str] = set()
    py: set[str] = set()
    code_dirs: set[str] = set()
    data_dirs: set[str] = set()
    for f in idx.files:
        if not idx.under(f, idx.plugin_root) or idx.in_tests(f):
            continue
        name, d = posixpath.basename(f), posixpath.dirname(f)
        if f.endswith(".py"):
            code_dirs.add(d)
            if name != "__init__.py":
                py.add(name)
            continue
        files.add(name)
        while d and d != idx.plugin_root and idx.under(d, idx.plugin_root):
            data_dirs.add(d)
            d = posixpath.dirname(d)
    data_dirs -= code_dirs
    return {"files": files, "py": py, "dirs": {posixpath.basename(d) for d in data_dirs},
            "top": {posixpath.basename(d) for d in data_dirs if posixpath.dirname(d) == idx.plugin_root}}


def _parts(text: str) -> list[str]:
    path = text.replace("\\", "/")
    return [] if not path or any(ch.isspace() for ch in path) else [p for p in path.split("/") if p]


def data_hit(strings, data: dict) -> bool:
    """True when a literal names a plugin data file, a glob that matches one, or a plugin data directory."""
    for text in strings:
        parts = _parts(text)
        if not parts:
            continue
        last = parts[-1]
        if (last in data["files"] and (len(parts) > 1 or last not in _GENERIC)) or (any(c in last for c in "*?[") and any(fnmatch.fnmatchcase(n, last) for n in data["files"])):
            return True
        if last.endswith(".py"):
            continue   # a path to a Python file is a source name (``source_names``), whatever folders it passes through
        if any(p in data["top"] for p in parts) or (len(parts) > 1 and any(p in data["dirs"] for p in parts)):
            return True
    return False


def source_names(strings, data: dict) -> set[str]:
    """The plugin ``.py`` basenames that literals name (``core.py``, ``plugins/x/scripts/core.py``)."""
    return {parts[-1] for parts in map(_parts, strings) if parts and parts[-1] in data["py"]}
