"""Skill text is runtime code: check every ``uv run`` command line against the script it names.

A session that follows a skill copies its command lines. When the line names a script at the
wrong place, omits a flag the script requires, or uses a sub-command the script does not have,
the session learns it from an error and guesses the correction. This module reads the lines out
of markdown (code blocks and inline code alike), resolves the script path, and reads the
argparse declarations of that script **statically** (``ast``, nothing is imported or run), so a
test can hold the text and the tool together.

    problems = check_files(markdown_paths, roots)       # list[Problem], empty when the text holds

Checked per command: the script exists under a known root; the sub-command token (exact match,
``mark`` never matches ``mark-merged``) is one the script declares; every ``required=True``
option of the root parser and of the chosen sub-command appears. Not checked: positional
arguments, option values, mutually exclusive groups (static reading cannot see them). A script that builds several root parsers (modes picked by hand, e.g. ``ac_decision.py``) passes
a line that satisfies at least one of them.
A command that contains a bare ``...`` is an abbreviation and is skipped. A mention in running text that names no
``--flag`` at all is a name, not a command line: script and sub-command are checked, flags are not.
"""

from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

_UV_OPTS_WITH_VALUE = {"--project", "--with", "--python", "--extra", "--directory", "--script"}
_STOP_TOKENS = {"||", "&&", ";", "|", ")", "))"}


@dataclass(frozen=True)
class Problem:
    file: str
    line: int
    kind: str  # script-missing | root-unknown | subcommand-unknown | flag-missing
    detail: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.kind}: {self.detail}"


@dataclass(frozen=True)
class Command:
    file: str
    line: int
    script: str  # raw path token as written, quotes removed
    args: tuple[str, ...]
    fenced: bool = True  # in a code fence; running-text mentions without any flag are checked for script and sub-command only


def _tokens(text: str) -> list[str]:
    """Split a shell fragment into tokens; quotes keep a token whole, ``$(...)`` is one token."""
    out: list[str] = []
    cur, quote, depth = "", "", 0
    for ch in text:
        if quote:
            cur += ch
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote, cur = ch, cur + ch
        elif ch == "(" and cur.endswith("$"):
            depth, cur = depth + 1, cur + ch
        elif ch == ")" and depth:
            depth, cur = depth - 1, cur + ch
        elif ch.isspace() and not depth:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def _clean(tok: str) -> str:
    return tok.strip().strip("`").replace('"', "").replace("'", "")


def extract_commands(path: Path, rel: str) -> list[Command]:
    lines = path.read_text(encoding="utf-8").splitlines()
    found: list[Command] = []
    fence = False
    for i, line in enumerate(lines):
        if re.match(r"^[\s>]*```", line):
            fence = not fence
            continue
        for m in re.finditer(r"\buv run\b", line):
            frag = line[m.end():]
            tick = line.count("`", 0, m.start()) % 2 == 1  # inside inline code: ends at the next backtick
            j = i
            while tick and "`" not in frag and j + 1 < len(lines) and j - i < 3:  # inline code wrapped over lines
                j += 1
                frag += " " + re.sub(r"^[\s>]+", "", lines[j])
            if tick and "`" in frag:
                frag = frag.split("`", 1)[0]
            while frag.rstrip().endswith("\\") and j + 1 < len(lines):
                frag = frag.rstrip()[:-1] + " " + re.sub(r"^[\s>]+", "", lines[j + 1])
                j += 1
            raw = _tokens(frag)
            toks: list[str] = []
            for t in raw:
                if t in _STOP_TOKENS or t.startswith("#") or t.startswith("2>") or t.startswith(">"):
                    break
                toks.append(t)
            cmd = _parse(toks, rel, i + 1, fence)
            if cmd:
                found.append(cmd)
    return found


def _parse(toks: list[str], rel: str, line: int, fenced: bool) -> Command | None:
    k = 0
    while k < len(toks) and toks[k].startswith("-"):
        k += 2 if toks[k] in _UV_OPTS_WITH_VALUE else 1
    if k >= len(toks):
        return None
    script = _clean(toks[k])
    if not script.endswith(".py"):
        return None  # `uv run pytest`, `uv run ...`: not a Shipwright script line
    rest = tuple(_clean(t) for t in toks[k + 1:])
    if any(t in ("...", "…") for t in rest):
        return None  # an abbreviation, not a runnable line
    return Command(rel, line, script, rest, fenced)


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


@lru_cache(maxsize=None)
def read_parser(script: Path) -> ParserInfo:
    """Static read per scope (module and each function): root parsers, sub-commands (also aliases), required options."""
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
    for c in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
        if isinstance(c.func, ast.Attribute) and c.func.attr == "add_argument":
            act = next((_literal(k.value) for k in c.keywords if k.arg == "action"), None)
            if act in ("store_true", "store_false", "count", "help", "version", "store_const", "append_const"):
                info.valueless.update(n for n in (_literal(a) for a in c.args) if isinstance(n, str) and n.startswith("-"))
    scopes = [tree] + [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    for scope in scopes:
        names: dict[str, list[str | None]] = {}  # variable -> sub-commands it holds (None = root parser)
        root: set[str] | None = None
        nodes = [n for n in ast.walk(scope)]
        for n in (n for n in nodes if isinstance(n, ast.Assign)):
            subs = _sub_names(n.value, loops)
            is_root = isinstance(n.value, ast.Call) and getattr(n.value.func, "attr", getattr(n.value.func, "id", "")) == "ArgumentParser"
            if is_root:
                root = set() if root is None else root
            for tgt in n.targets:
                if isinstance(tgt, ast.Name) and (subs or is_root):
                    names[tgt.id] = subs or [None]
        if root is None:
            continue

        def targets(arg: ast.AST) -> list[str | None]:
            return list(names.get(arg.id, [])) if isinstance(arg, ast.Name) else list(_sub_names(arg, loops))

        def add(flags: set[str], owners: list[str | None]) -> None:
            for o in owners:
                (root if o is None else info.subs.setdefault(o, set())).update(flags)

        for c in sorted((n for n in nodes if isinstance(n, ast.Call)), key=lambda n: (n.lineno, n.col_offset)):
            if isinstance(c.func, ast.Attribute) and c.func.attr == "add_argument":
                flag, required = _flag_of(c)
                if flag and required:
                    add({flag}, targets(c.func.value))
            elif isinstance(c.func, ast.Name) and c.func.id in helpers and c.args:
                add(helpers[c.func.id], targets(c.args[0]))
        info.roots.append(root)
    return info


def _first_bare(args: list[str], valueless: set[str]) -> str | None:
    """First argument that is neither a flag nor the value of one (``--x v`` skips ``v`` unless ``--x`` takes none)."""
    skip = False
    for a in args:
        if skip:
            skip = False
        elif a.startswith("-"):
            skip = "=" not in a and a not in valueless
        else:
            return a
    return None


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
        first = _first_bare(args, info.valueless)
        known = first if first in info.subs else None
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
