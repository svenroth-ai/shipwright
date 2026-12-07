"""What the source of a candidate test says about removing it (campaign dfp-binding, unit G12; the part of ``conversion_eligibility`` that reads one test file).

Every function here shields on doubt: it can only make a candidate ineligible, never eligible. Nothing is imported or run; the test file is read by AST.

- ``source_doubts``: the test (or a same-file helper it calls) reads a file relative to itself (``__file__``) or names a generic project file
  (``pyproject.toml``, ``README.md`` ...); it globs over source files, or with a pattern it cannot read; an imported decorator sits on an unmarked test
  (it may skip, wrap or parametrise it in a way the scan cannot see).
- ``frozen_files`` / ``locked_tests``: the files the plugin's freeze test names (``REQUIRED``), the files its ``golden.lock.json`` pins and the tests its
  ``promise.lock.json`` locks. A removal of any of them would need a recorded approval, not a panel.
- ``named_by``: the texts (workflows, conftests, scenario indexes) that name the test's file, its module name or its id.
"""

from __future__ import annotations

import ast
import json
import posixpath

from lib.conversion_binding_marks import mark_context

__all__ = ["frozen_files", "locked_tests", "named_by", "naming_texts", "source_doubts"]

_GENERIC = {"pyproject.toml", "README.md", "readme.md", "LICENSE", "requirements.txt", "package.json", ".gitignore", "setup.py", "setup.cfg", "uv.lock",
            "Makefile", "CHANGELOG.md", "CLAUDE.md", "AGENTS.md"}
_FS_READS = {"read_text", "read_bytes", "open", "exists", "is_file", "is_dir", "glob", "rglob", "iterdir", "listdir", "walk", "scandir", "stat", "readlines"}
_GLOBS = {"glob", "rglob", "iglob"}
_FREEZE_TESTS = "test_trace_freeze.py"


def _functions(tree: ast.Module) -> dict[str, tuple[ast.AST, list[ast.expr]]]:
    """``{"Class::name" or "name": (node, decorators of the function and its classes)}`` for every function of the module."""
    out: dict[str, tuple[ast.AST, list[ast.expr]]] = {}

    def walk(body, prefix: str, inherited: list[ast.expr]) -> None:
        for st in body:
            if isinstance(st, ast.ClassDef):
                walk(st.body, f"{prefix}{st.name}::", [*inherited, *st.decorator_list])
            elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out[f"{prefix}{st.name}"] = (st, [*inherited, *st.decorator_list])
    walk(tree.body, "", [])
    return out


def _self_names(tree: ast.Module) -> set[str]:
    """Module-level names bound to an expression that mentions ``__file__`` (``ROOT = Path(__file__).parents[2]``)."""
    names = set()
    for st in tree.body:
        if isinstance(st, (ast.Assign, ast.AnnAssign)) and st.value is not None and any(isinstance(n, ast.Name) and n.id == "__file__" for n in ast.walk(st.value)):
            targets = st.targets if isinstance(st, ast.Assign) else [st.target]
            names |= {t.id for t in targets if isinstance(t, ast.Name)}
    return names


def _facts(node: ast.AST, selfish: set[str]) -> dict:
    """What one function does: touches itself, reads the file system, names a generic file, globs (patterns), calls (names)."""
    touches = fs = generic = False
    globs: list[str | None] = []
    calls: set[str] = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and (n.id == "__file__" or n.id in selfish):
            touches = True
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and posixpath.basename(n.value.replace("\\", "/")) in _GENERIC:
            generic = True
        elif isinstance(n, ast.Call):
            fn = n.func
            name = fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else ""
            if name:
                calls.add(name)
            if name in _FS_READS:
                fs = True
            if name in _GLOBS:
                arg = n.args[0] if n.args else None
                globs.append(arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None)
    return {"touches": touches, "fs": fs, "generic": generic, "globs": globs, "calls": calls}


def source_doubts(text: str | None, test_id: str, marked: bool) -> list[str]:
    """Reasons from the test's own file that make it ineligible (empty: the source says nothing against removal)."""
    if text is None:
        return ["the test file cannot be read"]
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return ["the test file does not parse"]
    funcs = _functions(tree)
    key = test_id.split("::", 1)[1] if "::" in test_id else test_id
    if key not in funcs:
        return ["the test is not found in its file"]
    selfish = _self_names(tree)
    facts = {k: _facts(node, selfish) for k, (node, _d) in funcs.items()}
    by_name = {k.rsplit("::", 1)[-1]: k for k in funcs}
    seen: set[str] = set()
    todo = [key]
    agg = {"touches": False, "fs": False, "generic": False, "globs": []}
    while todo:   # the test and the same-file helpers it calls, transitively
        cur = todo.pop()
        if cur in seen:
            continue
        seen.add(cur)
        f = facts[cur]
        agg = {"touches": agg["touches"] or f["touches"], "fs": agg["fs"] or f["fs"], "generic": agg["generic"] or f["generic"], "globs": [*agg["globs"], *f["globs"]]}
        todo += [by_name[c] for c in f["calls"] if c in by_name]
    reasons = []
    if agg["generic"] and (agg["touches"] or agg["fs"]):
        reasons.append("reads a generic project file (pyproject.toml, README.md ...) of the plugin or the repository")
    elif agg["touches"] and agg["fs"]:
        reasons.append("reads files relative to its own location (__file__)")
    if any(g is None or "*" in g or "?" in g or "[" in g for g in agg["globs"]) and (agg["touches"] or agg["fs"]):
        if any(g is None or g.endswith((".py", "*", "**")) or "*.py" in g for g in agg["globs"]):
            reasons.append("globs over source files (a source read)")
    ctx = mark_context(tree)
    decos = funcs[key][1]
    for d in decos:
        root = d.func if isinstance(d, ast.Call) else d
        while isinstance(root, ast.Attribute):
            root = root.value
        if isinstance(root, ast.Name) and root.id in ctx["imported"] and not marked:
            reasons.append(f"decorated by the imported decorator {root.id!r} (it may skip, wrap or parametrise the test)")
    return reasons


def _read_json(view, path: str):
    try:
        return json.loads(view.read(path) or "")
    except (ValueError, TypeError):
        return None


def _freeze_required(text: str) -> set[str]:
    """The string items of the module's ``REQUIRED`` tuple, with module-level string constants (``HARNESS``) resolved."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    consts = {t.id: st.value.value for st in tree.body if isinstance(st, ast.Assign) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str)
              for t in st.targets if isinstance(t, ast.Name)}
    out: set[str] = set()
    for st in tree.body:
        if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "REQUIRED" for t in st.targets) and isinstance(st.value, (ast.Tuple, ast.List)):
            for e in st.value.elts:
                if isinstance(e, ast.Constant) and isinstance(e.value, str):
                    out.add(e.value)
                elif isinstance(e, ast.Name) and e.id in consts:
                    out.add(consts[e.id])
    return out


def frozen_files(view, files) -> set[str]:
    """Every file a freeze test names or a ``golden.lock.json`` pins, plus the freeze tests and the locks themselves (read, never written)."""
    out: set[str] = set()
    for f in files:
        base = posixpath.basename(f)
        if base == _FREEZE_TESTS:
            out |= {f, *_freeze_required(view.read(f) or "")}
        elif base in ("golden.lock.json", "approved_deltas.json"):
            data = _read_json(view, f)
            out |= {f, *(data.get("files", {}) if isinstance(data, dict) and isinstance(data.get("files"), dict) else {})}
        elif base == "promise.lock.json":
            out.add(f)
    return out


def locked_tests(view, files) -> set[str]:
    """The ids (``path::test``) a ``promise.lock.json`` locks; absent until the promise unit exists."""
    out: set[str] = set()
    for f in files:
        if posixpath.basename(f) == "promise.lock.json":
            data = _read_json(view, f)
            tests = data.get("promises", data.get("tests", data)) if isinstance(data, dict) else {}   # ``golden_lock`` writes ``{"version", "promises": {"path::test": ...}}``
            out |= {k for k in tests if isinstance(k, str) and "::" in k} if isinstance(tests, dict) else set()
    return out


def naming_texts(view, files) -> dict[str, str]:
    """``{file: text}`` of the workflows, conftests and scenario indexes (read once; ``named_by`` searches them for each candidate)."""
    out = {}
    for f in files:
        base = posixpath.basename(f)
        is_flow = f.startswith(".github/workflows/") and f.endswith((".yml", ".yaml"))
        if is_flow or base == "conftest.py" or ("scenario" in base.lower() and base.endswith((".json", ".py", ".md", ".yml", ".yaml"))):
            out[f] = view.read(f) or ""
    return out


def named_by(texts: dict[str, str], test_id: str) -> list[str]:
    """The files of ``naming_texts`` whose text names the test's file, its module or its id."""
    path = test_id.split("::", 1)[0]
    needles = {test_id, path, posixpath.basename(path), posixpath.basename(path).removesuffix(".py")}
    return sorted(f for f, body in texts.items() if f != path and any(n and n in body for n in needles))