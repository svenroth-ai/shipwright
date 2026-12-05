#!/usr/bin/env python3
"""Which tests are bound to which key scenario (intent-pyramid U8a, first half of the scenario selection).

A test is bound to one product scenario (``SCN-xx`` of ``.shipwright/planning/intent.md``) by the mark
``pytest.mark.scenario("SCN-xx")``: on a function, on a class, or module-wide as ``pytestmark``. The mark
is read from the source (AST), never by importing the test: nothing here collects, runs or imports a test.

The reading is exact, not forgiving. Only the literal form ``pytest.mark.scenario("SCN-nn")`` counts; a
mark whose argument is not a literal ``SCN-nn`` string is reported in ``bad`` instead of being skipped, so a
typo can never silently leave a scenario unbound (``select_scenarios.py --check`` turns it into an error).

Pure and stdlib-only: ``marks_in`` takes text; ``bind`` is the one function that reads files.
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from pathlib import Path

SCENARIO_ID = re.compile(r"^SCN-\d{2,}$")


@dataclass(frozen=True)
class FileMarks:
    """The scenario marks of one test file: module-wide, per class or function, and the malformed ones."""

    module: frozenset[str] = frozenset()
    nodes: dict[str, frozenset[str]] = field(default_factory=dict)  # "Class", "test" or "Class::test"
    bad: tuple[str, ...] = ()

    def all_ids(self) -> frozenset[str]:
        out = set(self.module)
        for ids in self.nodes.values():
            out |= ids
        return frozenset(out)


def _chain(node: ast.expr) -> list[str] | None:
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    return [node.id, *reversed(parts)] if isinstance(node, ast.Name) else None


def _read_mark(expr: ast.expr, bad: list[str]) -> list[str]:
    """The scenario ids one mark expression binds; a malformed scenario mark lands in ``bad``."""
    chain = _chain(expr.func if isinstance(expr, ast.Call) else expr)
    if chain is not None and chain[-2:] == ["mark", "scenario"] and chain[0] != "pytest":
        bad.append(f"line {expr.lineno}: {'.'.join(chain)} is not read; write pytest.mark.scenario(...)")
        return []
    if chain != ["pytest", "mark", "scenario"]:
        return []
    if not isinstance(expr, ast.Call) or expr.keywords or not expr.args:
        bad.append(f"line {expr.lineno}: scenario mark needs literal SCN-nn arguments")
        return []
    ids: list[str] = []
    for arg in expr.args:
        value = arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None
        if value is None or not SCENARIO_ID.match(value):
            bad.append(f"line {expr.lineno}: {ast.unparse(arg)} is not a literal SCN-nn id")
        else:
            ids.append(value)
    return ids


def _scope_marks(body: list[ast.stmt], bad: list[str]) -> set[str]:
    """Scenario ids of every ``pytestmark = ...`` (one mark or a list) directly in a module or class body."""
    out: set[str] = set()
    for stmt in body:
        if isinstance(stmt, ast.Assign):
            targets = stmt.targets
        elif isinstance(stmt, (ast.AnnAssign, ast.AugAssign)):  # `pytestmark: T = ...`, `pytestmark += [...]`
            targets = [stmt.target]
        else:
            continue
        if any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets) and stmt.value is not None:
            value = stmt.value
            for expr in value.elts if isinstance(value, (ast.List, ast.Tuple)) else [value]:
                out.update(_read_mark(expr, bad))
    return out


def marks_in(text: str) -> FileMarks | None:
    """The scenario marks of a test module's source; ``None`` when it does not parse."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    bad: list[str] = []
    nodes: dict[str, frozenset[str]] = {}

    def visit(body: list[ast.stmt], prefix: str) -> None:
        for stmt in body:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                key = prefix + stmt.name
                ids: set[str] = set()
                for dec in stmt.decorator_list:
                    ids.update(_read_mark(dec, bad))
                if isinstance(stmt, ast.ClassDef):
                    ids |= _scope_marks(stmt.body, bad)
                if ids:
                    nodes[key] = frozenset(ids)
                if isinstance(stmt, ast.ClassDef):
                    visit(stmt.body, key + "::")

    visit(tree.body, "")
    return FileMarks(frozenset(_scope_marks(tree.body, bad)), nodes, tuple(bad))


@dataclass(frozen=True)
class Binding:
    """One place a scenario is bound: a whole file (``node`` is None) or one class or test inside it."""

    file: str
    node: str | None = None

    def pytest_arg(self) -> str:
        return self.file if self.node is None else f"{self.file}::{self.node}"


def bind(root: Path, test_files: list[str]) -> tuple[dict[str, list[Binding]], dict[str, tuple[str, ...]]]:
    """``(scenario -> bindings, file -> malformed marks)`` over the repo-relative ``test_files``."""
    bound: dict[str, list[Binding]] = {}
    broken: dict[str, tuple[str, ...]] = {}
    for rel in sorted(test_files):
        try:
            text = (Path(root) / rel).read_text(encoding="utf-8", errors="replace")
        except FileNotFoundError:
            continue
        if "scenario" not in text:  # a file without the word cannot hold a mark: skip the parse
            continue
        marks = marks_in(text)
        if marks is None:
            if "mark.scenario" in text:
                broken[rel] = ("does not parse but names mark.scenario: its binding cannot be read",)
            continue
        if marks.bad:
            broken[rel] = marks.bad
        for scn in sorted(marks.module):
            bound.setdefault(scn, []).append(Binding(rel))
        for node, ids in sorted(marks.nodes.items()):
            for scn in sorted(ids - marks.module):
                bound.setdefault(scn, []).append(Binding(rel, node))
    return bound, broken
