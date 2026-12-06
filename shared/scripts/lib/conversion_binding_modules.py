"""Which plugin modules a test file reaches by import (campaign dfp-binding, unit G11).

Built once per analysed tree and reused (brief, section 0). Imports are resolved by name against the ``sys.path`` the test would run
with, read statically: the directory of the test file and of every ``conftest.py`` above it (pytest's own insertion), the paths those
files insert themselves (``conversion_binding_paths``) and the ``pythonpath`` of the nearest ``pyproject.toml``. Nothing is imported.

``reach`` follows imports transitively through the plugin's modules and through the test roots' helper modules, and returns the plugin
modules it touched. A module name that starts in the plugin's own tree but does not exist any more is ``missing`` (the test's module is
gone: an orphan). A name that resolves nowhere is external (stdlib or installed) unless the test's scope inserts a path this analysis
could not place: then it is ``unresolved`` and the caller shields the test.
"""

from __future__ import annotations

import posixpath
import sys
import tomllib

from lib.conversion_binding_scan import FileScan, scan_file

__all__ = ["Index"]


def _as_list(value) -> list:
    """pytest accepts ``pythonpath`` as one string or a list of strings."""
    return [value] if isinstance(value, str) else (list(value) if isinstance(value, list) else [])


class Index:
    def __init__(self, view, plugin_root: str, test_roots: list[str]):
        self.view, self.plugin_root, self.test_roots = view, plugin_root.strip("/"), [r.strip("/") for r in test_roots]
        self.files = set(view.files())
        self.dirs = {""}
        for f in self.files:
            d = posixpath.dirname(f)
            while d and d not in self.dirs:
                self.dirs.add(d)
                d = posixpath.dirname(d)
        self.local_names: set[str] = set()   # module, package and directory names of the plugin's own tree (tests included)
        for f in self.files:
            if self.under(f, self.plugin_root):
                segs = f[len(self.plugin_root):].strip("/").split("/")
                self.local_names |= {s[:-3] if s.endswith(".py") else s for s in segs} - {"__init__", "conftest", ""}
        self._scans: dict[str, FileScan | None] = {}
        self._reach: dict[str, dict] = {}
        self._edges: dict[tuple, tuple] = {}

    # --- classification of paths
    def under(self, rel: str, root: str) -> bool:
        return rel == root or rel.startswith(root + "/")

    def in_tests(self, rel: str) -> bool:
        return any(self.under(rel, r) for r in self.test_roots)

    def is_plugin(self, rel: str) -> bool:
        return rel.endswith(".py") and self.under(rel, self.plugin_root) and not self.in_tests(rel)

    def scan(self, rel: str) -> FileScan | None:
        if rel not in self._scans:
            text = self.view.read(rel) if rel.endswith(".py") and rel in self.files else None
            self._scans[rel] = scan_file(rel, text) if text is not None else None
        return self._scans[rel]

    # --- sys.path of a test file
    def _basedir(self, rel: str) -> str:
        d = posixpath.dirname(rel)
        while d and f"{d}/__init__.py" in self.files:
            d = posixpath.dirname(d)
        return d

    def conftests(self, rel: str) -> list[str]:
        chain, d = [], posixpath.dirname(rel)
        while True:
            c = f"{d}/conftest.py" if d else "conftest.py"
            if c in self.files and c != rel:
                chain.append(c)
            if not d:
                return chain[::-1]
            d = posixpath.dirname(d)

    def _pythonpath(self, rel: str) -> list[str]:
        d = posixpath.dirname(rel)
        while True:
            cfg = f"{d}/pyproject.toml" if d else "pyproject.toml"
            if cfg in self.files:
                try:
                    opts = tomllib.loads(self.view.read(cfg) or "").get("tool", {}).get("pytest", {}).get("ini_options")
                except (tomllib.TOMLDecodeError, ValueError):
                    opts = None
                if isinstance(opts, dict):
                    joined = [posixpath.normpath(posixpath.join(d, p)) for p in _as_list(opts.get("pythonpath", [])) if isinstance(p, str)]
                    return ["" if j == "." else j for j in joined]
            if not d:
                return []
            d = posixpath.dirname(d)

    def roots_for(self, rel: str) -> tuple[list[str], bool]:
        """``(directories on sys.path for this test file, first has priority; True if a path insertion in its scope could not be placed)``.

        pytest (prepend mode) puts each conftest's directory and then the test file's directory at the front of ``sys.path``, outermost first, and each
        file's own ``sys.path.insert(0, ...)`` runs after its directory went in: so the last inserted wins, the test file's folder and nearer conftests
        before outer ones, then the ``pythonpath`` option, then whatever was appended."""
        front: list[str] = []
        tail: list[str] = []
        unresolved = False
        for f in reversed([*self.conftests(rel), rel]):
            sc = self.scan(f)
            if sc is not None:
                front += sc.inserts
                tail += sc.appends
                unresolved = unresolved or sc.path_unresolved
            front.append(self._basedir(f))
        return list(dict.fromkeys([*front, *self._pythonpath(rel), *tail])), unresolved

    # --- resolution
    def _module_file(self, root: str, parts: list[str]) -> str | None:
        base = posixpath.join(root, *parts) if root else posixpath.join(*parts)
        for cand in (f"{base}.py", f"{base}/__init__.py"):
            if cand in self.files:
                return cand
        return None

    def _regular(self, directory: str) -> bool:
        return (f"{directory}/__init__.py" if directory else "__init__.py") in self.files

    def _certain_miss(self, root: str, parts: list[str]) -> bool:
        """True when every directory that exists on the way to ``parts`` is a regular package (has ``__init__.py``): a namespace directory may be completed elsewhere."""
        d = root
        for p in parts:
            d = posixpath.join(d, p) if d else p
            if d in self.dirs and not self._regular(d):
                return False
        return True

    def resolve(self, module: str, level: int, importer: str, roots: list[str]) -> tuple[list[str], bool, bool, bool]:
        """``(files the import executes, missing, external, doubt)`` for one module name; ``missing`` only when the module is certainly gone."""
        parts = [p for p in module.split(".") if p]
        if level:
            base = posixpath.dirname(importer)
            for _ in range(level - 1):
                base = posixpath.dirname(base)
            roots = [base]
        if not parts:   # ``from . import x``: the package itself
            init = f"{roots[0]}/__init__.py" if roots[0] else "__init__.py"
            return ([init] if init in self.files else []), False, False, False
        for root in roots:
            target = self._module_file(root, parts)
            if target:
                pkgs = [self._module_file(root, parts[:i]) for i in range(1, len(parts))]
                return [f for f in [*pkgs, target] if f], False, False, False
        if level:   # a relative import of a module that is not there: certain only inside a regular package
            regular = self._regular(roots[0])
            return [], regular, False, not regular
        for root in roots:
            head = posixpath.join(root, parts[0]) if root else parts[0]
            if len(parts) > 1 and head in self.dirs and (self.under(head, self.plugin_root) or self.in_tests(head)):
                certain = self._certain_miss(root, parts[:-1])   # the name starts in the plugin's own tree and ends nowhere
                return [], certain, False, not certain
        return [], False, True, False

    def edges(self, rel: str, roots: list[str]) -> tuple[set[str], bool, bool, bool]:
        """``(files this file imports, missing plugin module, unresolved name, doubt)``.

        ``unresolved``: a non-stdlib name found nowhere. ``doubt``: such a name is also a module or package name of the plugin's own tree (it is not
        read as an outside library), or the import ends in a namespace directory."""
        key = (rel, tuple(roots))
        if key not in self._edges:   # tests of one folder share their roots: the imports of a helper are resolved once per root list
            self._edges[key] = self._edges_of(rel, roots)
        found, missing, unresolved, doubt = self._edges[key]
        return set(found), missing, unresolved, doubt

    def _edges_of(self, rel: str, roots: list[str]) -> tuple[set[str], bool, bool, bool]:
        sc = self.scan(rel)
        found: set[str] = set()
        missing = unresolved = doubt = False
        if sc is None:
            return found, missing, unresolved, doubt
        for module, level, names, top in sc.imports:
            files, miss, external, unsure = self.resolve(module, level, rel, roots)
            found |= set(files)
            missing = missing or (miss and top)
            doubt = doubt or unsure
            first = module.split(".")[0]
            if external and not level and first not in sys.stdlib_module_names:
                unresolved = True
                doubt = doubt or first in self.local_names
            for n in names:   # ``from pkg import name``: the name may itself be a module
                sub, _m, _e, _d = self.resolve(f"{module}.{n}" if module else n, level, rel, roots)
                found |= set(sub)
        return found, missing, unresolved, doubt

    def reach(self, test_rel: str) -> dict:
        """``{"plugin": plugin files, "missing": bool, "unresolved": bool, "doubt": bool, "scope_unresolved": bool, "helper_path": bool,
        "helpers": test-root helper files, "outside": python files outside the plugin and the test roots that tests import}``.

        ``helper_path``: a module the test reaches (not a conftest or the test) changes ``sys.path`` itself: the roots are not known."""
        if test_rel in self._reach:
            return self._reach[test_rel]
        roots, scope_unresolved = self.roots_for(test_rel)
        scoped = {*self.conftests(test_rel), test_rel}
        seen: set[str] = set()
        todo = [*scoped]
        missing = unresolved = doubt = helper_path = False
        out_plugin: set[str] = set()
        outside: set[str] = set()
        while todo:
            cur = todo.pop()
            if cur in seen:
                continue
            seen.add(cur)
            own = [*roots, posixpath.dirname(cur)] if self.is_plugin(cur) or cur in outside else roots
            files, miss, unres, unsure = self.edges(cur, own)
            if self.in_tests(cur):
                missing, unresolved, doubt = missing or miss, unresolved or unres, doubt or unsure
            sc = self.scan(cur)
            if cur not in scoped and sc is not None and (sc.inserts or sc.appends or sc.path_unresolved):
                helper_path = True
            for f in files:
                is_out = f.endswith(".py") and not self.is_plugin(f) and not self.in_tests(f) and not self.is_plugin(cur)   # plugin code does not drag the repo in
                if self.is_plugin(f):
                    out_plugin.add(f)
                if is_out:
                    outside.add(f)
                if (self.is_plugin(f) or self.in_tests(f) or is_out) and f not in seen:
                    todo.append(f)
        result = {"plugin": out_plugin, "missing": missing, "unresolved": unresolved, "doubt": doubt, "scope_unresolved": scope_unresolved,
                  "helper_path": helper_path, "helpers": {f for f in seen if self.in_tests(f) and f != test_rel}, "outside": outside}
        self._reach[test_rel] = result
        return result

