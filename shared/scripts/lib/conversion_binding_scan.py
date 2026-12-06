"""Static scan of one Python test file: its test functions, markers, imports and dynamic calls (campaign dfp-binding, unit G11).

Reads the source with ``ast`` and nothing else: no import, no pytest collection (brief, section 0). A *unit* is one test function
(a ``test_*`` function at module level or in a ``Test*`` class, nested classes included); a parametrised function is ONE unit whose
cases are folded in. How markers are read: ``conversion_binding_marks``.

Dynamic calls (``runpy``, ``importlib`` loading, ``subprocess`` and friends, ``os.exec*`` / ``os.spawn*``; names followed through
``import x as y``, ``from x import y`` and ``y = x.z``) are recorded as plain data (``dyn``) for the classifier, which knows the plugin
root. Fixtures are registered under the function name and under ``name=``. Pure: the caller reads the text.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from lib.conversion_binding_marks import Unit, body_marks, class_marks, fold, mark_context, marks_of
from lib.conversion_binding_paths import call_name, eval_path, literal, sys_path_inserts

__all__ = ["FileScan", "Unit", "scan_file"]

_SUBPROCESS = {"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_call", "subprocess.check_output", "os.system", "os.popen",
               "subprocess.getoutput", "subprocess.getstatusoutput", "pty.spawn", "asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell"}
_EXEC = {f"os.{n}" for n in ("execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
                             "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe", "posix_spawn", "posix_spawnp")}
_EXEC_ENV = {"execle", "execlpe", "execve", "execvpe", "spawnle", "spawnlpe", "spawnve", "spawnvpe", "posix_spawn", "posix_spawnp"}   # the last argument is the environment
_TRACKED = {"subprocess", "os", "runpy", "importlib", "pytest", "pty", "asyncio", "functools"}   # modules whose names are followed through ``from X import y`` and ``y = X.z``


@dataclass
class FileScan:
    path: str
    ok: bool = True
    units: list[Unit] = field(default_factory=list)
    imports: list[tuple[str, int, tuple[str, ...], bool]] = field(default_factory=list)   # (module, relative level, imported names, at module level)
    inserts: list[str] = field(default_factory=list)   # sys.path.insert(...): the last inserted first (it wins)
    appends: list[str] = field(default_factory=list)   # sys.path.append/extend: last in priority
    path_unresolved: bool = False
    has_covers: bool = False
    has_scenario: bool = False
    strings: set[str] = field(default_factory=set)
    funcs: dict[str, dict] = field(default_factory=dict)   # every function: {"dyn": [...], "calls": set, "autouse": bool}
    module_dyn: list[dict] = field(default_factory=list)
    module_calls: set[str] = field(default_factory=set)
    module_conditional: bool = False
    module_static: bool = False   # an unconditional module-level pytest.skip(...)


def _resolve(name: str, alias: dict) -> str:
    """``name`` with its first part replaced through the import aliases (``sp.run`` -> ``subprocess.run``)."""
    head, _, tail = name.partition(".")
    return alias.get(name) or (f"{alias[head]}.{tail}" if tail and head in alias else name)


def _argv(args, env: dict) -> list:
    """The literal tokens of call arguments: a list or tuple is flattened, ``sys.executable`` is ``<python>``, anything else is ``None``."""
    out: list = []
    for a in args:
        items = a.elts if isinstance(a, (ast.List, ast.Tuple)) else [a]
        for e in items:
            if call_name(e) == "sys.executable":
                out.append("<python>")
            else:
                v = literal(e, env)
                out.append(v if isinstance(v, str) else None)
    return out


def _door(name: str, c: ast.Call, args: list, env: dict, file_rel: str) -> dict | None:
    """The dynamic-reach record of a call to ``name`` with the positional ``args`` (``c`` is the call, or the ``functools.partial`` that holds them)."""
    if name.startswith("runpy.") or name == "__import__":
        val = eval_path(args[0], env, file_rel) if args else None
        return {"kind": "runpy", "path": val[1] if val and val[0] == "p" else None}
    if name.startswith("importlib.") or (isinstance(c.func, ast.Attribute) and c.func.attr == "exec_module"):
        lit = args[0].value if args and isinstance(args[0], ast.Constant) and isinstance(args[0].value, str) else None
        val = eval_path(args[1], env, file_rel) if len(args) > 1 else None
        return {"kind": "importlib", "fn": name.rsplit(".", 1)[-1], "literal": lit, "path": val[1] if val and val[0] == "p" else None}
    if name in _SUBPROCESS:
        arg = args[0] if args else None
        val = literal(arg, env) if arg is not None else None
        if isinstance(arg, (ast.List, ast.Tuple)):
            val = [("<python>" if call_name(e) == "sys.executable" else v) for e, v in zip(arg.elts, val or [])]
        return {"kind": "subprocess", "argv": val}
    if name in _EXEC:   # ``os.execv(path, [argv0, ...])``, ``os.spawnl(mode, path, argv0, ...)``: the program, then its arguments without argv0 (and the environment)
        fn = name.rsplit(".", 1)[-1]
        rest = args[1:] if fn.startswith("spawn") else list(args)
        if fn in _EXEC_ENV and rest:
            rest = rest[:-1]
        toks = _argv(rest, env)
        return {"kind": "subprocess", "argv": toks[:1] + toks[2:] if len(toks) > 1 else toks}
    if name in ("exec", "eval", "compile") and not (args and isinstance(args[0], ast.Constant) and isinstance(args[0].value, str)):
        return {"kind": "exec"}   # source that is not a literal may be the plugin's own (``exec(compile(path.read_text(), ...))``)
    return None


def _dyn(node: ast.AST, env: dict, file_rel: str) -> list[dict]:
    out = []
    alias = env.get("\0alias", {})
    for c in ast.walk(node):
        if not isinstance(c, ast.Call):
            continue
        name = _resolve(call_name(c.func), alias)
        args = list(c.args)
        if name == "functools.partial" and args:   # ``partial(subprocess.run, [...])`` is the same door, called later
            name, args = _resolve(call_name(args[0]), alias), args[1:]
        door = _door(name, c, args, env, file_rel)
        if door:
            out.append(door)
    return out


def _calls(node: ast.AST) -> set[str]:
    return {c.func.id if isinstance(c.func, ast.Name) else c.func.attr for c in ast.walk(node)
            if isinstance(c, ast.Call) and isinstance(c.func, (ast.Name, ast.Attribute))}


def _is_fixture(fn) -> tuple[bool, bool, str | None]:
    """``(is a fixture, autouse, its name= if it has one)``."""
    for d in fn.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        if call_name(target).endswith("fixture"):
            kws = d.keywords if isinstance(d, ast.Call) else []
            auto = any(k.arg == "autouse" and isinstance(k.value, ast.Constant) and k.value.value is True for k in kws)
            name = next((k.value.value for k in kws if k.arg == "name" and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str)), None)
            return True, auto, name
    return False, False, None


def _is_skip_call(st: ast.stmt, alias: dict) -> bool:
    return isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and _resolve(call_name(st.value.func), alias) == "pytest.skip"


def _fixture_names(scan: FileScan, fn, info: dict, alias_name: str | None) -> None:
    """A fixture with ``name="env"`` is looked up as ``env``: its dynamic reach is registered under that name too."""
    if alias_name and alias_name != fn.name:
        other = scan.funcs.setdefault(alias_name, {"dyn": [], "calls": set(), "autouse": False})
        other["dyn"] += info["dyn"]
        other["calls"] |= info["calls"]
        other["autouse"] = other["autouse"] or info["autouse"]


def _units(body, scan: FileScan, env: dict, ctx: dict, inherited: list, prefix: str) -> None:
    alias = env.get("\0alias", {})
    for st in body:
        if isinstance(st, ast.ClassDef):
            if st.name.startswith("Test"):
                marks = inherited + class_marks(st, ctx) + [m for d in st.decorator_list for m in marks_of(d, ctx)] + body_marks(st.body, ctx)
                _units(st.body, scan, env, ctx, marks, f"{prefix}{st.name}::")
            else:   # helper classes: their methods are called by tests, so their dynamic reach counts
                own = scan.funcs.setdefault(st.name, {"dyn": [], "calls": set(), "autouse": False})   # ``Helper()`` runs its methods: the class name carries them
                for fn in (n for n in ast.walk(st) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
                    info = scan.funcs.setdefault(fn.name, {"dyn": [], "calls": set(), "autouse": False})
                    info["dyn"] += _dyn(fn, env, scan.path)
                    info["calls"] |= _calls(fn)
                    own["calls"] |= {fn.name} | _calls(fn)
        elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fixture, auto, fname = _is_fixture(st)
            info = scan.funcs.setdefault(st.name, {"dyn": [], "calls": set(), "autouse": False})
            info["dyn"] += _dyn(st, env, scan.path)
            info["calls"] |= _calls(st)
            info["autouse"] |= auto
            if fixture:
                _fixture_names(scan, st, info, fname)
            if fixture or not st.name.startswith("test_"):
                continue
            unit = Unit(id=f"{scan.path}::{prefix}{st.name}", file=scan.path)
            states: list[str | None] = []
            fold(unit, inherited + [m for d in st.decorator_list for m in marks_of(d, ctx)], states, ctx)
            if unit.imported_deco and (unit.marked or unit.covers or unit.scenarios):
                unit.unreadable = True   # an imported decorator on a marked test may be a skip
            unit.params |= {a.arg for a in st.args.args + st.args.kwonlyargs} - {"self", "cls"}
            unit.calls, unit.dyn = _calls(st), _dyn(st, env, scan.path)
            if any(isinstance(c, ast.Call) and _resolve(call_name(c.func), alias) == "pytest.importorskip" for c in ast.walk(st)):
                states.append("conditional")
            if scan.module_static or any(_is_skip_call(s, alias) for s in st.body):   # an unconditional pytest.skip(...) statement at the top of the module or the test
                states.append("static")
            unit.skip = "static" if "static" in states else ("conditional" if any(states) or scan.module_conditional else None)
            if unit.unreadable and unit.skip != "static":
                unit.skip = "unreadable"   # an unknown marker may be a skip: this test does not count as covering
            scan.units.append(unit)


def scan_file(rel: str, text: str) -> FileScan:
    """The scan of ``text`` (the content of repo path ``rel``). A file that does not parse is ``ok=False`` and holds no units."""
    scan = FileScan(path=rel)
    try:
        tree = ast.parse(text.lstrip("﻿"))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        scan.ok = False
        return scan
    try:
        return _scan_tree(scan, tree, rel)
    except RecursionError:   # an expression nested deeper than the helpers follow: this one file is doubt, the run goes on
        return FileScan(path=rel, ok=False)


def _aliases(tree: ast.Module) -> dict:
    alias = {a.asname or a.name: f"{n.module}.{a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module in _TRACKED for a in n.names}   # ``from subprocess import run``
    alias.update({a.asname: a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.asname})   # ``import subprocess as sp``
    for _ in range(2):   # ``run = subprocess.run`` (and ``go = run``): a bare ``go(...)`` is the same dynamic call
        for n in ast.walk(tree):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and isinstance(n.value, (ast.Name, ast.Attribute)):
                full = _resolve(call_name(n.value), alias)
                if full.split(".")[0] in _TRACKED and "." in full:
                    alias[n.targets[0].id] = full
    return alias


def _scan_tree(scan: FileScan, tree: ast.Module, rel: str) -> FileScan:
    scan.inserts, scan.appends, scan.path_unresolved, env = sys_path_inserts(tree, rel)
    env["\0alias"] = alias = _aliases(tree)
    ctx = mark_context(tree)
    top = [st for st in tree.body if not isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    scan.module_dyn = [d for st in top for d in _dyn(st, env, rel)]
    scan.module_calls = {c for st in top for c in _calls(st)}
    scan.module_conditional = any(isinstance(c, ast.Call) and _resolve(call_name(c.func), alias) in ("pytest.importorskip", "pytest.skip") for st in top for c in ast.walk(st))
    scan.module_static = any(_is_skip_call(st, alias) for st in tree.body)
    toplevel = {id(n) for n in tree.body}   # only these fail collection when the module is gone; an import inside a function or try is optional
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            scan.imports += [(a.name, 0, (), id(n) in toplevel) for a in n.names]
        elif isinstance(n, ast.ImportFrom):
            scan.imports.append((n.module or "", n.level, tuple(a.name for a in n.names), id(n) in toplevel))
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 300:
            scan.strings.add(n.value)
        elif isinstance(n, ast.Call) and call_name(n.func).endswith("import_module") and n.args and isinstance(n.args[0], ast.Constant) \
                and isinstance(n.args[0].value, str):
            scan.imports.append((n.args[0].value, 0, (), False))   # a literal module name is as static as an import statement
    _units(tree.body, scan, env, ctx, body_marks(tree.body, ctx), "")
    scan.has_covers = any(u.covers or u.dead_covers for u in scan.units)
    scan.has_scenario = any(u.scenarios for u in scan.units)
    return scan
