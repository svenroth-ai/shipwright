"""Static scan of one Python test file: its test functions, markers, imports and dynamic calls (campaign dfp-binding, unit G11).

Reads the source with ``ast`` and nothing else: no import, no pytest collection (brief, section 0). A *unit* is one test function
(a ``test_*`` function at module level or in a ``Test*`` class, nested classes included); a parametrised function is ONE unit whose
cases are folded in. Markers come from the function's decorators, its classes' decorators and ``pytestmark``, the module's
``pytestmark`` and the ``marks=`` of ``pytest.param`` cases. ``covers(...)`` and ``scenario(...)`` bind; ``skip`` and an always-true
``skipif`` are a static skip; any other ``skipif`` and ``importorskip`` make the unit conditional.

Dynamic calls (``runpy``, ``importlib`` loading, ``subprocess`` and friends) are recorded as plain data (``dyn``) for the classifier,
which knows the plugin root. Pure: the caller reads the text.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field

from lib.conversion_binding_paths import call_name, eval_path, literal, sys_path_inserts

__all__ = ["FileScan", "Unit", "scan_file"]

_SUBPROCESS = {"subprocess.run", "subprocess.Popen", "subprocess.call", "subprocess.check_call", "subprocess.check_output", "os.system", "os.popen",
               "asyncio.create_subprocess_exec", "asyncio.create_subprocess_shell"}


@dataclass
class Unit:
    id: str
    file: str
    covers: set[str] = field(default_factory=set)
    dead_covers: set[str] = field(default_factory=set)   # ids carried only by a parameter case that is statically skipped
    marked: bool = False   # any covers/scenario/covers_none mark, whatever its arguments: the test is bound (shielded)
    opaque: bool = False   # parameter cases the scan cannot read: their marks are unknown, so the test is doubt
    scenarios: set[str] = field(default_factory=set)
    skip: str | None = None   # "static" | "conditional" | None
    parametrised: bool = False
    params: set[str] = field(default_factory=set)   # argument names and usefixtures: fixtures to look up
    calls: set[str] = field(default_factory=set)
    dyn: list[dict] = field(default_factory=list)


@dataclass
class FileScan:
    path: str
    ok: bool = True
    units: list[Unit] = field(default_factory=list)
    imports: list[tuple[str, int, tuple[str, ...], bool]] = field(default_factory=list)   # (module, relative level, imported names, at module level)
    inserts: list[str] = field(default_factory=list)
    path_unresolved: bool = False
    has_covers: bool = False
    has_scenario: bool = False
    strings: set[str] = field(default_factory=set)
    funcs: dict[str, dict] = field(default_factory=dict)   # every function: {"dyn": [...], "calls": set, "autouse": bool}
    module_dyn: list[dict] = field(default_factory=list)
    module_calls: set[str] = field(default_factory=set)
    module_conditional: bool = False
    module_static: bool = False   # an unconditional module-level pytest.skip(...)


def _mark_of(expr: ast.AST):
    call = expr if isinstance(expr, ast.Call) else None
    target = call.func if call else expr
    if isinstance(target, ast.Attribute):
        base = target.value
        if (isinstance(base, ast.Attribute) and base.attr == "mark") or (isinstance(base, ast.Name) and base.id == "mark"):
            return target.attr, (call.args if call else []), (call.keywords if call else [])
    return None


def _marks(expr: ast.AST) -> list:
    items = expr.elts if isinstance(expr, (ast.List, ast.Tuple)) else [expr]
    return [m for m in (_mark_of(e) for e in items) if m]


def _strs(args) -> set[str]:
    return {a.value for a in args if isinstance(a, ast.Constant) and isinstance(a.value, str)}


def _skip_state(mark) -> str | None:
    name, args, kws = mark
    if name == "skip":
        return "static"
    if name == "skipif":
        cond = args[0] if args else next((k.value for k in kws if k.arg == "condition"), None)
        if cond is None or (isinstance(cond, ast.Constant) and isinstance(cond.value, str)):
            return "conditional"   # a string condition is evaluated by pytest at run time
        known, value = _truth(cond)
        return ("static" if value else None) if known else "conditional"
    return None


def _truth(node: ast.AST) -> tuple[bool, object]:
    """``(known, value)`` of a condition made only of constants (``True``, ``1 == 1``, ``not False``, ``and``/``or``); anything else is unknown."""
    if isinstance(node, ast.Constant):
        return True, node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        known, val = _truth(node.operand)
        return known, (not val) if known else None
    if isinstance(node, ast.BoolOp):
        parts = [_truth(v) for v in node.values]
        if all(k for k, _ in parts):
            vals = [v for _, v in parts]
            return True, all(vals) if isinstance(node.op, ast.And) else any(vals)
        return False, None
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.left, ast.Constant) and isinstance(node.comparators[0], ast.Constant):
        a, b, op = node.left.value, node.comparators[0].value, node.ops[0]
        table = {ast.Eq: lambda: a == b, ast.NotEq: lambda: a != b, ast.Lt: lambda: a < b, ast.Gt: lambda: a > b, ast.LtE: lambda: a <= b, ast.GtE: lambda: a >= b}
        try:
            return (True, table[type(op)]()) if type(op) in table else (False, None)
        except TypeError:
            return False, None
    return False, None


def _fold(unit: Unit, marks: list, states: list[str | None]) -> None:
    for mark in marks:
        name, args, kws = mark
        if name in ("covers", "scenario", "covers_none"):
            unit.marked = True
        if name == "covers":
            unit.covers |= _strs(args)
        elif name == "scenario":
            unit.scenarios |= _strs(args)
        elif name == "usefixtures":
            unit.params |= _strs(args)
        elif name == "parametrize":
            unit.parametrised = True
            vals = args[1] if len(args) > 1 else next((k.value for k in kws if k.arg == "argvalues"), None)
            cases = vals.elts if isinstance(vals, (ast.List, ast.Tuple)) else None
            unit.opaque = unit.opaque or (cases is None and vals is not None)
            per_case: list[str | None] = []
            for case in cases or []:
                cm = []
                if isinstance(case, ast.Call) and call_name(case.func).endswith("param"):
                    cm = [m for k in case.keywords if k.arg == "marks" for m in _marks(k.value)]
                tmp = Unit(id="", file="")
                _fold(tmp, cm, [])
                dead = any(_skip_state(m) == "static" for m in cm)
                (unit.dead_covers if dead else unit.covers).update(tmp.covers)
                unit.scenarios |= tmp.scenarios
                unit.marked = unit.marked or tmp.marked
                per_case.append("static" if dead else ("conditional" if any(_skip_state(m) for m in cm) else None))
            if per_case and all(s == "static" for s in per_case):
                states.append("static")
            elif any(per_case):
                states.append("conditional")
        else:
            states.append(_skip_state(mark))


def _dyn(node: ast.AST, env: dict, file_rel: str) -> list[dict]:
    out = []
    for c in ast.walk(node):
        if not isinstance(c, ast.Call):
            continue
        name = call_name(c.func)
        alias = env.get("\0alias", {})
        head, _, tail = name.partition(".")
        name = alias.get(name) or (f"{alias[head]}.{tail}" if tail and head in alias else name)
        if name.startswith("runpy.") or name == "__import__":
            val = eval_path(c.args[0], env, file_rel) if c.args else None
            out.append({"kind": "runpy", "path": val[1] if val and val[0] == "p" else None})
        elif name.startswith("importlib.") or (isinstance(c.func, ast.Attribute) and c.func.attr == "exec_module"):
            lit = c.args[0].value if c.args and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str) else None
            val = eval_path(c.args[1], env, file_rel) if len(c.args) > 1 else None
            out.append({"kind": "importlib", "fn": name.rsplit(".", 1)[-1], "literal": lit, "path": val[1] if val and val[0] == "p" else None})
        elif name in _SUBPROCESS:
            arg = c.args[0] if c.args else None
            val = literal(arg, env) if arg is not None else None
            if isinstance(arg, (ast.List, ast.Tuple)):
                val = [("<python>" if call_name(e) == "sys.executable" else v) for e, v in zip(arg.elts, val or [])]
            out.append({"kind": "subprocess", "argv": val})
    return out


def _calls(node: ast.AST) -> set[str]:
    return {c.func.id if isinstance(c.func, ast.Name) else c.func.attr for c in ast.walk(node)
            if isinstance(c, ast.Call) and isinstance(c.func, (ast.Name, ast.Attribute))}


def _is_fixture(fn) -> tuple[bool, bool]:
    for d in fn.decorator_list:
        target = d.func if isinstance(d, ast.Call) else d
        if call_name(target).endswith("fixture"):
            auto = isinstance(d, ast.Call) and any(k.arg == "autouse" and isinstance(k.value, ast.Constant) and k.value.value is True for k in d.keywords)
            return True, auto
    return False, False


def _body_marks(body: list[ast.stmt]) -> list:
    out: list = []
    for st in body:
        if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in st.targets):
            out += _marks(st.value)
        elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.target.id == "pytestmark" and st.value is not None:
            out += _marks(st.value)
    return out


def _is_skip_call(st: ast.stmt) -> bool:
    return isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and call_name(st.value.func) == "pytest.skip"


def _units(body, scan: FileScan, env: dict, inherited: list, prefix: str) -> None:
    for st in body:
        if isinstance(st, ast.ClassDef):
            if st.name.startswith("Test"):
                marks = inherited + [m for d in st.decorator_list for m in _marks(d)] + _body_marks(st.body)
                _units(st.body, scan, env, marks, f"{prefix}{st.name}::")
            else:   # helper classes: their methods are called by tests, so their dynamic reach counts
                own = scan.funcs.setdefault(st.name, {"dyn": [], "calls": set(), "autouse": False})   # ``Helper()`` runs its methods: the class name carries them
                for fn in (n for n in ast.walk(st) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
                    info = scan.funcs.setdefault(fn.name, {"dyn": [], "calls": set(), "autouse": False})
                    info["dyn"] += _dyn(fn, env, scan.path)
                    info["calls"] |= _calls(fn)
                    own["calls"] |= {fn.name} | _calls(fn)
        elif isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fixture, auto = _is_fixture(st)
            scan.funcs.setdefault(st.name, {"dyn": [], "calls": set(), "autouse": False})
            scan.funcs[st.name]["dyn"] += _dyn(st, env, scan.path)
            scan.funcs[st.name]["calls"] |= _calls(st)
            scan.funcs[st.name]["autouse"] |= auto
            if fixture or not st.name.startswith("test_"):
                continue
            unit = Unit(id=f"{scan.path}::{prefix}{st.name}", file=scan.path)
            states: list[str | None] = []
            _fold(unit, inherited + [m for d in st.decorator_list for m in _marks(d)], states)
            unit.params |= {a.arg for a in st.args.args + st.args.kwonlyargs} - {"self", "cls"}
            unit.calls, unit.dyn = _calls(st), _dyn(st, env, scan.path)
            if any(isinstance(c, ast.Call) and call_name(c.func) == "pytest.importorskip" for c in ast.walk(st)):
                states.append("conditional")
            if scan.module_static or any(_is_skip_call(s) for s in st.body):   # an unconditional pytest.skip(...) statement at the top of the module or the test
                states.append("static")
            unit.skip = "static" if "static" in states else ("conditional" if any(states) or scan.module_conditional else None)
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


def _scan_tree(scan: FileScan, tree: ast.Module, rel: str) -> FileScan:
    scan.inserts, scan.path_unresolved, env = sys_path_inserts(tree, rel)
    env["\0alias"] = {a.asname or a.name: f"{n.module}.{a.name}" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module in ("subprocess", "os", "runpy", "importlib")
                      for a in n.names}   # ``from subprocess import run`` makes a bare ``run(...)`` the same dynamic call
    env["\0alias"].update({a.asname: a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.asname})   # ``import subprocess as sp``
    top = [st for st in tree.body if not isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    scan.module_dyn = [d for st in top for d in _dyn(st, env, rel)]
    scan.module_calls = {c for st in top for c in _calls(st)}
    scan.module_conditional = any(isinstance(c, ast.Call) and call_name(c.func) in ("pytest.importorskip", "pytest.skip") for st in top for c in ast.walk(st))
    scan.module_static = any(_is_skip_call(st) for st in tree.body)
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
    _units(tree.body, scan, env, _body_marks(tree.body), "")
    scan.has_covers = any(u.covers or u.dead_covers for u in scan.units)
    scan.has_scenario = any(u.scenarios for u in scan.units)
    return scan
