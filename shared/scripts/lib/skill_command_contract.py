"""Skill text is runtime code: check every ``uv run`` command line against the script it names.

A session that follows a skill copies its command lines. When the line names a script at the
wrong place, omits a flag the script requires, or uses a sub-command the script does not have,
the session learns it from an error and guesses the correction. This module reads the lines out
of markdown (code blocks and inline code alike), resolves the script path, and reads the
argparse declarations of that script **statically** (``ast``, nothing is imported or run), so a
test can hold the text and the tool together.

    problems = check_files(markdown_paths, roots, repo)  # list[Problem], empty when the text holds

The markdown side (fences, inline code, continuations) is ``lib.skill_command_extract``.

Checked per command: the script exists under a known root; the sub-command token (exact match,
``mark`` never matches ``mark-merged``) is one the script declares; every ``required=True``
option of the root parser and of the chosen sub-command appears. Not checked: positional
arguments, option values, mutually exclusive groups (static reading cannot see them).
A script that builds several root parsers (modes picked by hand, e.g. ``ac_decision.py``) passes a line that satisfies at least one of them.
Two roots that declare the same sub-command name share one required-flag set (merged).
A command that contains a bare ``...`` is an abbreviation and is skipped. A mention in running text that names no
``--flag`` at all is a name, not a command line: script and sub-command are checked, flags are not.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from lib.skill_command_extract import Command, extract_commands


@dataclass(frozen=True)
class Problem:
    file: str
    line: int
    kind: str  # script-missing | root-unknown | subcommand-unknown | flag-missing
    detail: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.kind}: {self.detail}"


@dataclass
class ParserInfo:
    roots: list[set[str]]  # one required-flag set per root parser (a script may build several: modes)
    subs: dict[str, set[str]]  # sub-command -> required flags
    valueless: set[str] = field(default_factory=set)  # flags that take no value (store_true, count, ...)


def _literal(node: ast.AST):
    return node.value if isinstance(node, ast.Constant) else None


def _flag_of(call: ast.Call) -> tuple[str | None, bool]:
    names = [_literal(a) for a in call.args if isinstance(_literal(a), str)]
    longs = [n for n in names if n.startswith("--")]
    flag = longs[0] if longs else (names[0] if names and names[0].startswith("-") else None)
    required = any(kw.arg == "required" and _literal(kw.value) is True for kw in call.keywords)
    return flag, required


def _sub_names(node: ast.AST, loops: dict[str, list[str]]) -> list[str]:
    """Names given to ``add_parser`` in this call: a literal, or the literals of a ``for name in (...)`` loop."""
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_parser" and node.args:
        arg = node.args[0]
        if isinstance(_literal(arg), str):
            return [_literal(arg)]
        if isinstance(arg, ast.Name):
            return list(loops.get(arg.id, []))
    return []


def _scope_nodes(scope: ast.AST) -> list[ast.AST]:
    """Nodes of one scope in source order; the bodies of nested functions are their own scopes."""
    out: list[ast.AST] = []
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        out.append(n)
        stack.extend(ast.iter_child_nodes(n))
    return sorted((n for n in out if hasattr(n, "lineno")), key=lambda n: (n.lineno, n.col_offset))


@lru_cache(maxsize=None)
def read_parser(script: Path) -> ParserInfo:
    """Static read, scope by scope and in source order (a variable may be reassigned): root parsers, sub-commands
    (also aliases), required options. ``add_help=False`` parsers are fragments (``parents=``) folded into their users."""
    tree = ast.parse(script.read_text(encoding="utf-8"))
    info = ParserInfo([], {})
    loops: dict[str, list[str]] = {}
    for f in (n for n in ast.walk(tree) if isinstance(n, ast.For)):
        if isinstance(f.target, ast.Name) and isinstance(f.iter, (ast.Tuple, ast.List)):
            vals = [_literal(e) for e in f.iter.elts]
            if all(isinstance(v, str) for v in vals):
                loops[f.target.id] = vals
    helpers: dict[str, set[str]] = {}  # local function -> required flags it adds to its first parameter
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.args.args]:
        param = fn.args.args[0].arg
        for c in ast.walk(fn):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "add_argument":
                if isinstance(c.func.value, ast.Name) and c.func.value.id == param:
                    flag, required = _flag_of(c)
                    if flag and required:
                        helpers.setdefault(fn.name, set()).add(flag)
    for c in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        for sub in _sub_names(c, loops):
            info.subs.setdefault(sub, set())
            for kw in c.keywords:
                if kw.arg == "aliases" and isinstance(kw.value, (ast.List, ast.Tuple)):
                    for al in kw.value.elts:
                        if isinstance(_literal(al), str):
                            info.subs[_literal(al)] = info.subs[sub]
        if isinstance(c.func, ast.Attribute) and c.func.attr == "add_argument":
            act = next((_literal(k.value) for k in c.keywords if k.arg == "action"), None)
            if act in ("store_true", "store_false", "count", "help", "version", "store_const", "append_const"):
                info.valueless.update(n for n in (_literal(a) for a in c.args) if isinstance(n, str) and n.startswith("-"))
    for scope in [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        names: dict[str, list[set[str]]] = {}  # variable -> the required-flag sets of the parser(s) it holds now

        def holders(arg: ast.AST) -> list[set[str]]:
            if isinstance(arg, ast.Name):
                return names.get(arg.id, [])
            return [info.subs[x] for x in _sub_names(arg, loops)]

        def parents_of(call: ast.Call) -> set[str]:
            out: set[str] = set()
            for kw in call.keywords:
                if kw.arg == "parents" and isinstance(kw.value, (ast.List, ast.Tuple)):
                    for e in kw.value.elts:
                        for h in holders(e):
                            out |= h
            return out

        for n in _scope_nodes(scope):
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                v = n.value
                targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                if v is None:
                    continue
                subs = _sub_names(v, loops)
                is_root = isinstance(v, ast.Call) and getattr(v.func, "attr", getattr(v.func, "id", "")) == "ArgumentParser"
                if subs:
                    held = [info.subs[x] for x in subs]
                    for h in held:
                        h |= parents_of(v)
                elif is_root:
                    root = parents_of(v)
                    if not any(k.arg == "add_help" and _literal(k.value) is False for k in v.keywords):
                        info.roots.append(root)
                    held = [root]
                elif isinstance(v, ast.Call) and isinstance(v.func, ast.Attribute) and v.func.attr == "add_argument_group":
                    held = holders(v.func.value)  # a group's arguments belong to its parser
                else:
                    held = []
                for tgt in targets:
                    if isinstance(tgt, ast.Name):
                        if held:
                            names[tgt.id] = held
                        else:
                            names.pop(tgt.id, None)
            elif isinstance(n, ast.Call):
                if isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument":
                    flag, required = _flag_of(n)
                    if flag and required:
                        for h in holders(n.func.value):
                            h.add(flag)
                elif isinstance(n.func, ast.Name) and n.func.id in helpers and n.args:
                    for h in holders(n.args[0]):
                        h |= helpers[n.func.id]
    return info


def _bare_tokens(args: list[str], valueless: set[str]) -> list[str]:
    """Arguments that are neither a flag nor the value of one (``--x v`` skips ``v`` unless ``--x`` takes none)."""
    out: list[str] = []
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a.startswith("-"):
            skip = "=" not in a and a not in valueless
        else:
            out.append(a)
    return out


def check_command(cmd: Command, roots: dict[str, Path], repo: Path) -> list[Problem]:
    m = re.match(r"^(\{[a-z_]+\}|\$\{[A-Z_]+\})/(.+)$", cmd.script)
    if not m:
        rel = cmd.script
        script = repo / rel
    elif m.group(1) not in roots:
        return [Problem(cmd.file, cmd.line, "root-unknown", f"{m.group(1)} is not a known root ({', '.join(sorted(roots))})")]
    else:
        script = roots[m.group(1)] / m.group(2)
    if not script.is_file():
        return [Problem(cmd.file, cmd.line, "script-missing", f"{cmd.script} -> {script.relative_to(repo) if script.is_relative_to(repo) else script}")]
    info = read_parser(script)
    args = list(cmd.args)
    flags = {a.split("=", 1)[0] for a in args if a.startswith("--")}
    problems: list[Problem] = []
    # a script may build several root parsers (modes chosen by hand): the line must satisfy at least one
    alt = min(info.roots, key=lambda r: len(r - flags), default=set())
    need = set(alt)
    known = None
    if info.subs:
        bare = _bare_tokens(args, info.valueless)
        first = bare[0] if bare else None
        # the sub-command is bare[0], or bare[1] when bare[0] is a placeholder or path, not a sub-command name
        known = first if first in info.subs else None
        if known is None and len(bare) > 1 and bare[1] in info.subs and not re.fullmatch(r"[a-z][a-z0-9-]*", first or ""):
            known = bare[1]
        if known is None and first is not None and re.fullmatch(r"[a-z][a-z0-9-]*", first):
            problems.append(Problem(cmd.file, cmd.line, "subcommand-unknown", f"{script.name}: '{first}' is not one of {sorted(info.subs)}"))
        if known is not None:
            need |= info.subs[known]
    # a prose mention that names no flag at all ("... record" as a prefix) is a name, not a command line
    if cmd.fenced or any(a.startswith("--") for a in args):
        for flag in sorted(need - flags):
            problems.append(Problem(cmd.file, cmd.line, "flag-missing", f"{script.name}{' ' + known if known else ''} requires {flag}"))
    return problems


def check_files(files: list[Path], roots: dict[str, Path], repo: Path) -> list[Problem]:
    problems: list[Problem] = []
    for f in files:
        rel = f.relative_to(repo).as_posix()
        for cmd in extract_commands(f, rel):
            problems.extend(check_command(cmd, roots, repo))
    return problems
