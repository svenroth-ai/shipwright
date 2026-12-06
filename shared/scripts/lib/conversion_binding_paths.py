"""Static evaluation of the path expressions a test file uses to build ``sys.path`` (campaign dfp-binding, unit G11).

Analysis never runs repository code (brief, section 0): a ``conftest.py`` that does
``sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))`` is *read*, and the expression is evaluated here over
a small closed vocabulary (``Path``, ``__file__``, ``.parent``, ``.parents[n]``, ``/``, ``os.path.join|dirname|abspath``, names bound
earlier in the module, and a ``for`` loop over a literal tuple). Anything else is ``None`` (unresolved), never a guess: the caller
treats an unresolved insertion as doubt and shields the tests of that scope (``uncertain``).

A value is ``("p", repo-relative posix path)`` (``""`` is the repository root) or ``("s", text)`` (a bare relative piece, which only
becomes a path when joined to one). Pure functions.
"""

from __future__ import annotations

import ast
import posixpath

__all__ = ["call_name", "eval_path", "literal", "sys_path_inserts", "walk_env"]

_SAME = {"Path", "pathlib.Path", "PurePath", "pathlib.PurePath", "os.path.abspath", "os.path.realpath", "os.path.normpath", "str", "os.fspath"}
_MAX_LOOP = 12


def call_name(node: ast.AST) -> str:
    """The dotted name of a call target (``os.path.join``), or ``""`` when it is not a plain dotted name."""
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        return ".".join([node.id, *reversed(parts)])
    return ""


def _norm(rel: str) -> str | None:
    out: list[str] = []
    for seg in rel.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not out:
                return None
            out.pop()
        else:
            out.append(seg)
    return "/".join(out)


def _join(base, *rest):
    if base is None or any(r is None for r in rest):
        return None
    text = base[1]
    for r in rest:
        if r[1].startswith("/") or (len(r[1]) > 1 and r[1][1] == ":"):
            return None   # an absolute piece names a place this analysis cannot place in the repository
        text = f"{text}/{r[1]}" if base[0] == "p" or text else r[1]
    joined = _norm(text) if base[0] == "p" else text
    return None if joined is None else (base[0], joined)


def _parent(value, up: int = 1):
    if value is None or value[0] != "p":
        return None
    rel = value[1]
    for _ in range(up):
        if rel == "":
            return None
        rel = posixpath.dirname(rel)
    return ("p", rel)


def eval_path(node: ast.AST, env: dict, file_rel: str):
    """The value of ``node`` as ``("p", rel)`` / ``("s", text)``, or ``None`` when it cannot be placed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return ("s", node.value)
    if isinstance(node, ast.Name):
        return ("p", file_rel) if node.id == "__file__" else env.get(node.id)
    if isinstance(node, ast.Attribute) and node.attr == "parent":
        return _parent(eval_path(node.value, env, file_rel))
    if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "parents":
        idx = node.slice
        if isinstance(idx, ast.Constant) and isinstance(idx.value, int) and idx.value >= 0:
            return _parent(eval_path(node.value.value, env, file_rel), idx.value + 1)
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _join(eval_path(node.left, env, file_rel), eval_path(node.right, env, file_rel))
    if isinstance(node, ast.Call):
        name, args = call_name(node.func), [eval_path(a, env, file_rel) for a in node.args]
        if name in _SAME and args:
            return _join(args[0], *args[1:]) if len(args) > 1 else args[0]
        if name == "os.path.dirname" and args:
            return _parent(args[0])
        if name == "os.path.join" and args:
            return _join(args[0], *args[1:])
        if isinstance(node.func, ast.Attribute) and node.func.attr in ("resolve", "absolute"):
            return eval_path(node.func.value, env, file_rel)
        if isinstance(node.func, ast.Attribute) and node.func.attr == "joinpath":
            return _join(eval_path(node.func.value, env, file_rel), *args)
    return None


def literal(node: ast.AST, env: dict):
    """A string, or a list of strings/``None`` (``None`` = not a literal) for a literal ``node``; names bound to literals are followed."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        return [literal(e, env) if not isinstance(e, ast.Starred) else None for e in node.elts]
    if isinstance(node, ast.Name):
        return env.get(("lit", node.id))
    return None


def _insert_arg(call: ast.Call) -> tuple[bool, list[ast.AST]]:
    """``(goes to the front of sys.path, the path expressions)``: ``insert`` prepends, ``append`` and ``extend`` go to the end."""
    name = call_name(call.func)
    if name == "sys.path.insert" and len(call.args) >= 2:
        return True, [call.args[1]]
    if name == "sys.path.append" and call.args:
        return False, [call.args[0]]
    if name == "sys.path.extend" and call.args and isinstance(call.args[0], (ast.List, ast.Tuple)):
        return False, list(call.args[0].elts)
    return False, []


def walk_env(body: list[ast.stmt], file_rel: str, env: dict, on_call=None) -> None:
    """Visit statements in order, binding simple names (paths and string literals) in ``env`` and calling ``on_call(call, env)`` per call.

    A ``for`` loop over a literal tuple/list runs its body once per element (the loop name bound to it); function and class bodies see a copy of ``env``."""
    for st in body:
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            name, val = st.targets[0].id, eval_path(st.value, env, file_rel)
            env[name] = val
            env[("lit", name)] = literal(st.value, env)
        if isinstance(st, ast.For):
            if isinstance(st.target, ast.Name) and isinstance(st.iter, (ast.Tuple, ast.List)) and len(st.iter.elts) <= _MAX_LOOP:
                for elt in st.iter.elts:
                    walk_env(st.body, file_rel, {**env, st.target.id: eval_path(elt, env, file_rel)}, on_call)
            else:
                walk_env(st.body, file_rel, {**env}, on_call)
            continue
        nested = [(getattr(st, f), isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))) for f in ("body", "orelse", "finalbody")
                  if isinstance(getattr(st, f, None), list)] + [(h.body, False) for h in getattr(st, "handlers", [])]
        if nested:
            for sub, scoped in nested:
                walk_env(sub, file_rel, {**env} if scoped else env, on_call)
            continue
        if on_call is not None:
            for sub in ast.walk(st):
                if isinstance(sub, ast.Call):
                    on_call(sub, env)


def sys_path_inserts(tree: ast.Module, file_rel: str) -> tuple[list[str], list[str], bool, dict]:
    """``(front, tail, unresolved, env)``: the directories the file puts at the front of sys.path (the last inserted first: it wins),
    those it appends (lowest priority), True if an insertion could not be placed, and the module's final name environment."""
    front: list[str] = []
    tail: list[str] = []
    unresolved = [False]
    env: dict = {}

    def on_call(call: ast.Call, scope: dict) -> None:
        at_front, args = _insert_arg(call)
        for arg in args:
            val = eval_path(arg, scope, file_rel)
            if val is None or val[0] != "p":
                unresolved[0] = True
            else:
                (front if at_front else tail).append(val[1])

    walk_env(tree.body, file_rel, env, on_call)
    return front[::-1], tail, unresolved[0], env
