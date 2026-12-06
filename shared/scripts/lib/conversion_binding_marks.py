"""Reading the pytest markers of a test (campaign dfp-binding, unit G11): ``covers``, ``scenario``, skips, parametrised cases.

Markers come from a function's decorators, its classes' decorators and ``pytestmark``, the module's ``pytestmark`` and the ``marks=`` of
``pytest.param`` cases; a class inherits the marks of a base defined in the same file. ``covers(...)`` and ``scenario(...)`` bind; ``skip`` and an
always-true ``skipif`` are a static skip; any other ``skipif`` and ``importorskip`` make the unit conditional.

A marker the scan cannot read is doubt, never a guess: a name for ``pytest.mark`` (``m = pytest.mark``), a name bound to a mark
(``skip_me = pytest.mark.skip``), a ``pytestmark`` entry that is no mark expression, a base class defined elsewhere. Such a unit is
``unreadable``: the classifier shields it, and it covers nothing (its unknown mark may be a skip). Pure functions over ``ast``.
"""

from __future__ import annotations

import ast
import sys
from dataclasses import dataclass, field

from lib.conversion_binding_paths import call_name

__all__ = ["Unit", "body_marks", "class_marks", "fold", "mark_context", "marks_of"]

_UNREAD = ("?", [], [])   # a marker expression that may be a mark but cannot be read
_UNITTEST_SKIPS = {"skip": "skip", "skipIf": "skipif", "skipUnless": "skipunless"}
_IMPORTED = ("?i", [], [])   # a decorator imported from another module: only unreadable when the test is marked


@dataclass
class Unit:
    id: str
    file: str
    covers: set[str] = field(default_factory=set)
    dead_covers: set[str] = field(default_factory=set)   # ids carried only by a parameter case that is statically skipped
    marked: bool = False   # any covers/scenario/covers_none mark, whatever its arguments: the test is bound (shielded)
    opaque: bool = False   # parameter cases the scan cannot read: their marks are unknown, so the test is doubt
    unreadable: bool = False   # a marker the scan cannot read (alias, bound name, unknown base class): the test is doubt, and it covers nothing
    imported_deco: bool = False   # a decorator imported from another module: unreadable once the test is marked (the decorator may skip it)
    scenarios: set[str] = field(default_factory=set)
    skip: str | None = None   # "static" | "conditional" | "unreadable" | None
    parametrised: bool = False
    params: set[str] = field(default_factory=set)   # argument names and usefixtures: fixtures to look up
    calls: set[str] = field(default_factory=set)
    dyn: list[dict] = field(default_factory=list)


def _known(expr: ast.AST):
    """``(mark name, args, keywords)`` of an expression written ``pytest.mark.x`` / ``mark.x`` (called or not), else ``None``."""
    call = expr if isinstance(expr, ast.Call) else None
    target = call.func if call else expr
    if isinstance(target, ast.Attribute):
        base = target.value
        if (isinstance(base, ast.Attribute) and base.attr == "mark") or (isinstance(base, ast.Name) and base.id == "mark"):
            return target.attr, (call.args if call else []), (call.keywords if call else [])
    return None


def mark_context(tree: ast.Module) -> dict:
    """What the module binds that a marker expression may go through.

    ``bound``: a module-level ``NAME = <one mark expression>`` that is never assigned again (``COVERS = pytest.mark.covers("...")``): readable, used
    as ``@COVERS``. ``roots``: names for ``pytest.mark``. ``names``: any other name bound to something that mentions a mark (reassigned names, lists,
    computed values): unreadable. ``imported``: names imported from a module that is neither the standard library nor pytest (a decorator from
    there may be a skip). ``classes``: the classes defined here, for inherited marks."""
    roots: set[str] = set()
    names: set[str] = set()
    stores: dict[str, int] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            stores[n.id] = stores.get(n.id, 0) + 1
    bound = {st.targets[0].id: st.value for st in tree.body
             if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) and st.targets[0].id != "pytestmark"
             and _known(st.value) is not None and stores.get(st.targets[0].id) == 1}
    imported: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            top = (n.module or "").split(".")[0]
            if n.level or (top != "pytest" and top not in sys.stdlib_module_names):
                imported |= {a.asname or a.name for a in n.names}
            if n.module == "pytest":
                roots |= {a.asname for a in n.names if a.name == "mark" and a.asname and a.asname != "mark"}
        elif isinstance(n, ast.Import):
            imported |= {(a.asname or a.name).split(".")[0] for a in n.names if a.name.split(".")[0] not in sys.stdlib_module_names and a.name.split(".")[0] != "pytest"}
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            value = n.value
            if len(targets) != 1 or not isinstance(targets[0], ast.Name) or targets[0].id == "pytestmark" or value is None or targets[0].id in bound:
                continue
            target = targets[0].id
            if (isinstance(value, ast.Attribute) and value.attr == "mark") or (isinstance(value, ast.Name) and value.id in roots):
                roots.add(target)   # ``m = pytest.mark``
            elif any(isinstance(s, ast.Attribute) and s.attr == "mark" for s in ast.walk(value)):
                names.add(target)   # ``skip_me = pytest.mark.skip`` assigned twice, ``ALL = [pytest.mark.slow]``
    umods, unames = {"unittest"}, {}   # ``import unittest as ut`` / ``from unittest import skip as s``: the unittest skip decorators are skips as well
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            umods |= {a.asname for a in n.names if a.name == "unittest" and a.asname}
        elif isinstance(n, ast.ImportFrom) and n.module == "unittest" and not n.level:
            unames.update({a.asname or a.name: a.name for a in n.names if a.name in _UNITTEST_SKIPS})
    return {"roots": roots, "names": names, "bound": bound, "imported": imported - set(bound), "unittest_mods": umods, "unittest_names": unames,
            "classes": {c.name: c for c in ast.walk(tree) if isinstance(c, ast.ClassDef)}}


def _unittest_skip(target: ast.AST, call, ctx: dict):
    """``unittest.skip`` / ``skipIf`` / ``skipUnless`` (module or imported name), read like the pytest skip marks of the same meaning."""
    name = None
    if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name) and target.value.id in ctx.get("unittest_mods", ()):
        name = target.attr
    elif isinstance(target, ast.Name):
        name = ctx.get("unittest_names", {}).get(target.id)
    if name not in _UNITTEST_SKIPS:
        return None
    return _UNITTEST_SKIPS[name], (call.args if call else []), (call.keywords if call else [])


def _mark_of(expr: ast.AST, ctx: dict):
    known = _known(expr)
    if known:
        return known
    call = expr if isinstance(expr, ast.Call) else None
    target = call.func if call else expr
    if (ut := _unittest_skip(target, call, ctx)) is not None:
        return ut
    root = target
    while isinstance(root, ast.Attribute):
        root = root.value
    if isinstance(target, ast.Name) and target.id in ctx["bound"]:
        value = ctx["bound"][target.id]
        if isinstance(value, ast.Call):   # ``COVERS = pytest.mark.covers("x")``: ``@COVERS`` is the mark, ``@COVERS(...)`` is not a mark
            return None if call else _known(value)
        name = _known(value)[0]   # ``covers = pytest.mark.covers``: ``@covers("x")`` is the mark
        return name, (call.args if call else []), (call.keywords if call else [])
    if isinstance(root, ast.Name) and (root.id in ctx["roots"] or (isinstance(target, ast.Name) and root.id in ctx["names"])):
        return _UNREAD   # ``m.skip`` with ``m = pytest.mark``; ``@skip_me`` with ``skip_me`` bound to something unreadable
    if isinstance(root, ast.Name) and root.id in ctx["imported"]:
        return _IMPORTED   # a decorator from another module: unreadable on a marked test (it may be a skip)
    return None


def marks_of(expr: ast.AST, ctx: dict, strict: bool = False) -> list:
    """The marks in ``expr`` (one expression or a list). ``strict`` (``pytestmark`` and ``marks=``): every item must be a readable mark."""
    items = expr.elts if isinstance(expr, (ast.List, ast.Tuple)) else [expr]
    out = []
    for e in items:
        m = _mark_of(e, ctx)
        if m:
            out.append(_UNREAD if strict and m is _IMPORTED else m)
        elif strict:
            out.append(_UNREAD)
    return out


def body_marks(body: list[ast.stmt], ctx: dict) -> list:
    out: list = []
    for st in body:
        if isinstance(st, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in st.targets):
            out += marks_of(st.value, ctx, strict=True)
        elif isinstance(st, ast.AnnAssign) and isinstance(st.target, ast.Name) and st.target.id == "pytestmark" and st.value is not None:
            out += marks_of(st.value, ctx, strict=True)
    return out


def class_marks(cls: ast.ClassDef, ctx: dict, seen: frozenset = frozenset()) -> list:
    """Marks a test class inherits from its bases: a base defined in this file is followed, any other base (``object`` aside) is unreadable."""
    out: list = []
    for b in cls.bases:
        if isinstance(b, ast.Name) and b.id == "object":
            continue
        base = ctx["classes"].get(b.id) if isinstance(b, ast.Name) else None
        if base is None or base.name in seen:
            out.append(_UNREAD)
        else:
            out += class_marks(base, ctx, seen | {base.name}) + [m for d in base.decorator_list for m in marks_of(d, ctx)] + body_marks(base.body, ctx)
    return out


def _strs(args) -> set[str]:
    return {a.value for a in args if isinstance(a, ast.Constant) and isinstance(a.value, str)}


def skip_state(mark) -> str | None:
    name, args, kws = mark
    if name == "skip":
        return "static"
    if name == "skipunless":   # skipped unless the condition holds: a constant false condition is a static skip
        cond = args[0] if args else None
        known, value = _truth(cond) if cond is not None else (False, None)
        return ("static" if not value else None) if known else "conditional"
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


def fold(unit: Unit, marks: list, states: list[str | None], ctx: dict) -> None:
    """Fold ``marks`` into ``unit`` and append each mark's skip state to ``states``."""
    for mark in marks:
        name, args, kws = mark
        if name == "?":
            unit.unreadable = True
        if name == "?i":
            unit.imported_deco = True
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
                    cm = [m for k in case.keywords if k.arg == "marks" for m in marks_of(k.value, ctx, strict=True)]
                tmp = Unit(id="", file="")
                fold(tmp, cm, [], ctx)
                dead = any(skip_state(m) == "static" for m in cm)
                (unit.dead_covers if dead else unit.covers).update(tmp.covers)
                unit.scenarios |= tmp.scenarios
                unit.marked = unit.marked or tmp.marked
                unit.unreadable = unit.unreadable or tmp.unreadable
                per_case.append("static" if dead else ("conditional" if any(skip_state(m) for m in cm) else None))
            if per_case and all(s == "static" for s in per_case):
                states.append("static")
            elif any(per_case):
                states.append("conditional")
        else:
            states.append(skip_state(mark))
