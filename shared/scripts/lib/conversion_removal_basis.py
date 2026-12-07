"""What one test rests on, read by AST (campaign dfp-binding, unit G13). Nothing is imported or run.

* ``fingerprint``: the test with everything it can see: its file reduced to what concerns it (other tests and unused helpers and imports left out, so a
  sibling's removal does not change it), the ``conftest.py`` chain reduced the same way (autouse fixtures, hooks, the fixtures it asks for and module-level
  code) and every test-root helper module it imports, whole. Compared between the tree the panel saw and the tree the removal lands on.
* ``collection_doubts``: reasons removing the one function would not remove exactly one collected test: an alias or call of its name, a method of a class
  that has a base or is referenced (subclassed, aliased), a name defined twice, a test file another test file imports.
* ``edit_problems``: the head file must be the base file minus the test (and minus imports only the test used).
* ``deletion_problems``: a whole file goes only when nothing but imports and docstrings would be left in it.
"""

from __future__ import annotations

import ast
import hashlib
import posixpath
import sys
from collections import Counter

__all__ = ["collection_doubts", "deletion_problems", "edit_problems", "fingerprint"]

_FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)


def _parse(text: str) -> ast.Module:
    return ast.parse(text.lstrip("﻿"))


def _names(node: ast.AST) -> set[str]:
    """Every name a piece of code may refer to: names, parameter names (fixtures) and identifier-like strings (``usefixtures("x")``)."""
    out: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.add(n.id)
        elif isinstance(n, ast.arg):
            out.add(n.arg)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            out.add(n.value)
    return out


def _always(fn) -> bool:
    """A hook, or a fixture that is autouse or renamed: it runs, or is found, whether the test names the function or not."""
    if fn.name.startswith("pytest_"):
        return True
    return any(isinstance(d, ast.Call) and any(k.arg in ("autouse", "name") for k in d.keywords) for d in fn.decorator_list)


def _prune_imports(body: list, keep) -> list:
    out = []
    for st in body:
        if isinstance(st, (ast.Import, ast.ImportFrom)) and not (isinstance(st, ast.ImportFrom) and st.module == "__future__"):
            names = [a for a in st.names if a.name == "*" or keep((a.asname or a.name).split(".")[0])]
            if not names:
                continue
            st = ast.Import(names=names) if isinstance(st, ast.Import) else ast.ImportFrom(module=st.module, names=names, level=st.level)
        out.append(st)
    return out


def _reduced(tree: ast.Module, path: list[str], asked: set[str]) -> str:
    """The dump of ``tree`` reduced to what concerns the test at ``path`` (``["Class", "name"]``; ``[]`` for a conftest, with the names it ``asked`` for)."""
    defs = [st for st in tree.body if isinstance(st, (*_FUNCS, ast.ClassDef))]
    plain = [st for st in tree.body if st not in defs and not isinstance(st, (ast.Import, ast.ImportFrom))]
    used = set(asked)
    for st in plain:
        used |= _names(st)
    kept: dict[int, ast.stmt] = {}
    changed = True
    while changed:
        changed = False
        for st in defs:
            if id(st) in kept:
                continue
            target = bool(path) and st.name == path[0]
            wanted = target or st.name in used or (isinstance(st, _FUNCS) and _always(st))
            if not wanted:
                continue
            node: ast.stmt = st
            if target and isinstance(st, ast.ClassDef) and len(path) > 1:
                node = ast.ClassDef(name=st.name, bases=st.bases, keywords=st.keywords, decorator_list=st.decorator_list,
                                    body=[b for b in st.body if not (isinstance(b, _FUNCS) and b.name.startswith("test") and b.name != path[-1])] or [ast.Pass()])
            kept[id(st)] = node
            used |= _names(node)
            changed = True
    body = _prune_imports([kept.get(id(st), st) for st in tree.body if id(st) in kept or st not in defs], lambda n: n in used)
    return ast.dump(ast.Module(body=body, type_ignores=[]))


def _asked(tree: ast.Module, path: list[str]) -> set[str]:
    node: ast.AST = tree
    out: set[str] = set()
    for part in path:
        node = next((n for n in getattr(node, "body", []) if isinstance(n, (*_FUNCS, ast.ClassDef)) and n.name == part), None)
        if node is None:
            return out
        for d in node.decorator_list:
            out |= _names(d)
    return out | _names(node)


def fingerprint(idx, view, test_id: str) -> str | None:
    """sha256 over the test and what it can see in ``view`` (``idx``: the ``conversion_binding_modules.Index`` of that view); ``None`` when unreadable."""
    rel, name = test_id.split("::", 1)
    path = name.split("::")
    try:
        tree = _parse(view.read(rel) or "")
        asked = _asked(tree, path)
        parts = [rel, _reduced(tree, path, asked)]
        reached = idx.reach(rel)
        for helper in sorted({*reached["helpers"], *reached["outside"], *idx.conftests(rel)} - {rel}):
            text = view.read(helper)
            if text is None:
                return None
            sub = _parse(text)
            parts += [helper, _reduced(sub, [], asked) if posixpath.basename(helper) == "conftest.py" else ast.dump(sub)]
    except (SyntaxError, ValueError, RecursionError):
        return None
    return hashlib.sha256("\0".join(parts).encode("utf-8")).hexdigest()


def collection_doubts(idx, view, test_id: str) -> list[str]:
    """Why removing the function might not remove exactly the one collected test (empty: nothing found)."""
    rel, name = test_id.split("::", 1)
    path = name.split("::")
    try:
        tree = _parse(view.read(rel) or "")
    except (SyntaxError, ValueError, RecursionError):
        return ["the test file does not parse"]
    out: list[str] = []
    scope: list = tree.body
    for depth, part in enumerate(path):
        same = [n for n in scope if isinstance(n, (*_FUNCS, ast.ClassDef)) and n.name == part]
        if len(same) != 1:
            return [f"{part} is not defined exactly once in its scope"]
        node = same[0]
        if depth < len(path) - 1 and any(not (isinstance(b, ast.Name) and b.id == "object") for b in node.bases):
            out.append(f"the class {part} has a base class: an inherited test could take its place")
        inside = {id(x) for x in ast.walk(node)}
        for n in ast.walk(tree):
            used = (isinstance(n, ast.Name) and n.id == part) or (isinstance(n, ast.Attribute) and n.attr == part)
            if used and id(n) not in inside:
                out.append(f"{part} is referred to elsewhere in its file (an alias, a subclass or a call)")
                break
        scope = node.body
    for other in sorted(idx.files):
        if other != rel and other.endswith(".py") and idx.in_tests(other) and idx.scan(other) is not None:
            if rel in idx.edges(other, idx.roots_for(other)[0])[0]:
                out.append(f"{other} imports the test's file")
    return out


def _without(tree: ast.Module, path: list[str]) -> ast.Module:
    def cut(body: list, rest: list[str]) -> list:
        out = []
        for st in body:
            if rest and isinstance(st, (*_FUNCS, ast.ClassDef)) and st.name == rest[0]:
                if len(rest) == 1:
                    continue
                st.body = cut(st.body, rest[1:])
            out.append(st)
        return out
    tree.body = cut(tree.body, path)
    return tree


def _prune_path(body: list, classes: list[str]) -> list:
    """``body`` without the target's own classes once nothing is left in them. Only classes on the removed test's path, and never one with a base
    (an "empty" subclass still collects what it inherits)."""
    out = []
    for st in body:
        if classes and isinstance(st, ast.ClassDef) and st.name == classes[0]:
            st.body = _prune_path(st.body, classes[1:])
            plain = not st.keywords and all(isinstance(b, ast.Name) and b.id == "object" for b in st.bases)
            if plain and all(isinstance(b, ast.Pass) or (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant)) for b in st.body):
                continue
        out.append(st)
    return out


def _doubled(body: list, prefix: str = "") -> set[str]:
    """The names defined more than once in one scope: the later definition replaces the earlier one, tests and all."""
    seen: set[str] = set()
    out: set[str] = set()
    for st in body:
        if isinstance(st, (*_FUNCS, ast.ClassDef)):
            if st.name in seen:
                out.add(prefix + st.name)
            seen.add(st.name)
            if isinstance(st, ast.ClassDef):
                out |= _doubled(st.body, f"{prefix}{st.name}::")
    return out


def _collects(st: ast.stmt, alias: ast.alias) -> bool:
    """True when this import can itself put tests into the module (``from shared import test_x``, ``TestSuite``, ``*``)."""
    return isinstance(st, ast.ImportFrom) and (alias.name == "*" or (alias.asname or alias.name).startswith(("test", "Test")))


def _atom(st: ast.stmt, alias: ast.alias) -> tuple:
    return (type(st).__name__, getattr(st, "module", None), getattr(st, "level", 0), alias.name, alias.asname)


def _drop_imports(base: list, head: list, droppable) -> list:
    """``base`` without the imports ``head`` no longer has, as far as each may be dropped. Nothing is ever added: an import new at HEAD stays a difference."""
    left = Counter(_atom(st, a) for st in head if isinstance(st, (ast.Import, ast.ImportFrom)) for a in st.names)
    out = []
    for st in base:
        if isinstance(st, (ast.Import, ast.ImportFrom)):
            names = []
            for a in st.names:
                atom = _atom(st, a)
                if left[atom] > 0:
                    left[atom] -= 1
                    names.append(a)
                elif not droppable(st, a):
                    names.append(a)
            if not names:
                continue
            st.names = names
        out.append(st)
    return out


def edit_problems(base_text: str, head_text: str, test_id: str) -> list[str]:
    """Problems when the head file is not the base file minus the test (and minus imports that only the test used)."""
    path = test_id.split("::", 1)[1].split("::")
    try:
        base, head = _parse(base_text), _parse(head_text)
    except (SyntaxError, ValueError, RecursionError):
        return ["the test file does not parse at the base or at HEAD"]
    scope: list = base.body
    for part in path:
        node = next((n for n in scope if isinstance(n, (*_FUNCS, ast.ClassDef)) and n.name == part), None)
        if node is None:
            return [f"{test_id} is not in the base file"]
        scope = node.body
    if (twice := _doubled(head.body) - _doubled(base.body)):
        return [f"the change defines {sorted(twice)[0]} a second time: the later definition would hide the tests of the first"]
    # only what the test reads as a plain name: a parameter or a string can name a fixture that other tests get through autouse
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} - {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}
    still: set[str] = set()
    for st in head.body:
        if not isinstance(st, (ast.Import, ast.ImportFrom)):
            still |= _names(st)

    def droppable(st: ast.stmt, alias: ast.alias) -> bool:
        bound = (alias.asname or alias.name).split(".")[0]
        if isinstance(st, ast.Import) and alias.name.split(".")[0] not in sys.stdlib_module_names:
            return False   # importing a project module can change what the remaining tests see
        return bound in used and bound not in still and not bound.startswith("pytest_") and not _collects(st, alias) and getattr(st, "module", None) != "__future__"

    head.body = _prune_path(head.body, path[:-1])
    base.body = _drop_imports(_prune_path(_without(base, path).body, path[:-1]), head.body, droppable)
    if ast.dump(base) != ast.dump(head):
        return ["the test file changed beyond the removal of this test (and of imports only it used)"]
    return []


def deletion_problems(base_text: str, test_id: str) -> list[str]:
    """Problems when the whole file is deleted: without the test (and its own emptied class) only docstrings and imports that collect no test may be left."""
    path = test_id.split("::", 1)[1].split("::")
    try:
        left = _prune_path(_without(_parse(base_text), path).body, path[:-1])
    except (SyntaxError, ValueError, RecursionError):
        return ["the test file does not parse at the base"]
    for st in left:
        docstring = isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str)
        plain_import = isinstance(st, (ast.Import, ast.ImportFrom)) and not any(_collects(st, a) for a in st.names)
        if not (docstring or plain_import):
            return [f"the file is deleted although it holds more than this test (line {st.lineno}: a class, helper, fixture, setting or an import that brings tests)"]
    return []
