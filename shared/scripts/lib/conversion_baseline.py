"""The enforcement baseline and the probe records (campaign dfp-generator, unit G9).

**Enforcement baseline** (brief G9): the required checks of ``ci.yml``, the guards ``verify_local.py`` mirrors, the hooks of ``hooks.json``, every
constitution rule's enforcing gate, the CODEOWNERS sensitive paths, and the frozen ``REQUIRED`` set of the pilot's freeze test
(``docs/hooks-and-pipeline.md``, "The lock (stop 2, P2-op)"). :func:`baseline_hits` says which of those a weight entry belongs to; the wave checker
refuses a removal that hits any of them unless a promise test replaces it and a probe record proves that test goes red when the gate's condition is
broken. It recomputes the hits itself, from the repository and the entry, and does not trust T0's ``removable`` flag.

**Execution points** (:data:`REPLACEABLE`): a promise test runs in F0 and in CI, so it can replace only a gate that runs there: a required ``ci.yml``
job (CI) and a ``verify_local`` guard (F0). A hook is keep-only; an F11 verifier and any other kind run elsewhere, so no promise test replaces them.

**Probe records** (``probe_records.json`` beside the decisions file): ``{"version": 1, "records": [{"test_id", "row", "broken_condition", "red_run_id"}]}``; a record counts for the row it names, never for another gate that happens to use the same test.
The code checks the shape and that the record names the very test the row names; it cannot check that the named run really happened and was red
(that evidence lives in CI or the F0 report): stated limit, the recorded run id is what a reviewer follows. Pure functions over a repository view.
"""

from __future__ import annotations

import ast

from lib.conversion_weight import codeowners_anchor, constitution_rules

__all__ = ["REPLACEABLE", "baseline_hits", "load_context", "probe_for", "probe_problems", "required_paths"]

#: kind of a weight entry -> where it runs; only these two run where a promise test runs (F0, CI)
REPLACEABLE = {"ci_job": "ci", "guard": "f0"}
_FREEZE_TEST = "{root}/tests/golden/test_trace_freeze.py"


def _module_scope(tree: ast.Module):
    """``(node, in_class_body)`` for every node that runs when the module is imported: function bodies and lambda bodies are other scopes and are not
    entered, but what is evaluated at definition time is (decorators, defaults, annotations, return types, class bases and keywords, and a class body)."""
    stack: list[tuple[ast.AST, bool]] = [(n, False) for n in tree.body]
    while stack:
        node, in_class = stack.pop()
        yield node, in_class
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            parts = [*args.defaults, *[d for d in args.kw_defaults if d is not None]]
            if not isinstance(node, ast.Lambda):
                every = [*args.posonlyargs, *args.args, *args.kwonlyargs, *[x for x in (args.vararg, args.kwarg) if x]]
                parts += [*node.decorator_list, *[x.annotation for x in every if x.annotation], *([node.returns] if node.returns else [])]
            stack.extend((x, in_class) for x in parts)
        elif isinstance(node, ast.ClassDef):
            stack.extend((x, in_class) for x in [*node.decorator_list, *node.bases, *[k.value for k in node.keywords]])
            stack.extend((x, True) for x in node.body)
        else:
            stack.extend((x, in_class) for x in ast.iter_child_nodes(node))


def _names_required(node: ast.AST) -> bool:
    return any(isinstance(x, ast.Name) and x.id == "REQUIRED" for x in ast.walk(node))


def _targets(node: ast.AST) -> list[ast.AST]:
    """What a statement or comprehension assigns to or deletes."""
    if isinstance(node, (ast.Assign, ast.Delete)):
        return list(node.targets)
    if isinstance(node, (ast.AugAssign, ast.AnnAssign, ast.For, ast.AsyncFor, ast.comprehension)):
        return [node.target]
    if isinstance(node, (ast.With, ast.AsyncWith)):
        return [i.optional_vars for i in node.items if i.optional_vars is not None]
    return []


def _binds_required(node: ast.AST, in_class: bool) -> bool:
    """Whether this module-time node binds the name itself (a class body binds a class attribute instead, so a plain name there is not a hit)."""
    if isinstance(node, ast.Name):
        return node.id == "REQUIRED" and isinstance(node.ctx, (ast.Store, ast.Del)) and not in_class
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == "REQUIRED" and not in_class
    if isinstance(node, ast.alias):
        return (node.asname or node.name.split(".")[0]) == "REQUIRED" and not in_class
    if isinstance(node, ast.ExceptHandler):
        return node.name == "REQUIRED" and not in_class
    if isinstance(node, (ast.MatchAs, ast.MatchStar)):
        return node.name == "REQUIRED" and not in_class
    return isinstance(node, ast.MatchMapping) and node.rest == "REQUIRED" and not in_class


def _bindings_of_required(tree: ast.Module) -> list[ast.AST]:
    """Every textual place that binds or edits the module-level name ``REQUIRED``: a plain or compound assignment, loop, ``with`` or comprehension
    target, walrus, import, def or class of that name, an ``except ... as`` name, a ``match`` capture, ``del``, an item or attribute assignment on it (also inside an unpacking
    target, and in a class body, which runs at import), and a ``global REQUIRED`` declaration anywhere (a function that declares it can rebind it). A
    local name or parameter called ``REQUIRED`` inside a function is another variable and is not a hit. The runtime sees the last binding that
    runs, so the reader refuses any shape it cannot read as one literal."""
    hits: list[ast.AST] = [n for n in ast.walk(tree) if isinstance(n, (ast.Global, ast.Nonlocal)) and "REQUIRED" in n.names]
    for node, in_class in _module_scope(tree):
        if _binds_required(node, in_class):
            hits.append(node)
        for target in _targets(node):
            hits += [x for x in ast.walk(target) if isinstance(x, (ast.Subscript, ast.Attribute)) and _names_required(x)]
    return hits


def required_paths(source: str | None) -> set[str]:
    """The string members of the module-level ``REQUIRED = (...)`` of the freeze test (names resolved to earlier string constants).

    Fail closed on what the source text shows: the name may be bound exactly once, by a top-level plain assignment of one literal tuple or list whose
    members are strings or earlier string constants. Any other textual binding or edit (annotated or augmented assignment, one inside an ``if``,
    ``del``, an item or attribute assignment, a ``global`` declaration, a non-literal value, a starred member) raises. Stated limit: a change made at
    run time (a mutating call on the list, ``globals()``, ``setattr``, ``exec``, rebinding a member constant) is not visible to a reader of the text;
    it is the same class as a gate weakened in place."""
    if not source:
        return set()
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ValueError(f"the freeze test does not parse: {exc}") from None
    hits = _bindings_of_required(tree)
    if not hits:
        return set()
    top = [n for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "REQUIRED"]
    if len(hits) != 1 or len(top) != 1 or not isinstance(top[0].value, (ast.Tuple, ast.List)):
        raise ValueError("the freeze test must bind REQUIRED exactly once, at module level, to one literal tuple or list (any other binding is read differently by the runtime)")
    consts: dict[str, str] = {}
    for node in tree.body:
        if node is top[0]:
            break
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            consts[node.targets[0].id] = node.value.value
    found: set[str] = set()
    for el in top[0].value.elts:
        if isinstance(el, ast.Constant) and isinstance(el.value, str):
            found.add(el.value)
        elif isinstance(el, ast.Name) and el.id in consts:
            found.add(consts[el.id])
        else:
            raise ValueError("a member of the freeze test's REQUIRED is neither a string nor an earlier string constant")
    return found


def load_context(definition: dict, view, required_checks=None) -> dict:
    """The facts :func:`baseline_hits` needs, read once: required checks, the constitution's gate paths, CODEOWNERS text, the frozen set.

    Which checks are *required* is configured at the host (a ruleset), not in the repository, so the caller names them. When it names none
    (``required_checks`` is ``None``) every ``ci.yml`` job counts as required: the safe reading, because it only ever asks for more proof."""
    owners = [t for s in definition.get("enforcement_sources", []) if s.get("kind") == "codeowners" for t in [view.read(s["path"])] if t]
    freeze = view.read(_FREEZE_TEST.format(root=definition["plugin_root"]))
    return {"required_checks": None if required_checks is None else set(required_checks), "constitution": constitution_rules(view), "codeowners": owners,
            "required": required_paths(freeze), "plugin_root": definition["plugin_root"]}


def baseline_hits(entry: dict, ctx: dict) -> list[str]:
    """Which parts of the enforcement baseline a weight entry belongs to (an empty list: it is outside the baseline)."""
    path = entry.get("script") or entry.get("source") or ""
    hits = [a for a in entry.get("anchors", []) if a.split(":", 1)[0] in ("required_check", "constitution", "codeowners")]
    if entry.get("kind") == "hook":
        hits.append("hook:hooks.json")
    required = ctx.get("required_checks")
    if entry.get("kind") == "ci_job" and (required is None or {entry.get("name"), *entry.get("aliases", [])} & required):   # the job key or the name GitHub reports as the check
        hits.append(f"required_check:{entry['name']}")
    if entry.get("kind") == "guard" or str(entry.get("source", "")).endswith("verify_local.py"):
        hits.append("verify_local_guard")
    hits += [f"constitution:{r}" for r in ctx.get("constitution", {}).get(path, [])]
    if path in ctx.get("required", ()):
        hits.append("freeze_required")
    for text in ctx.get("codeowners", []):
        hit = codeowners_anchor(text, path, ctx.get("plugin_root"))
        if hit:
            hits.append(f"codeowners:{hit}")
    return sorted(set(hits))


def probe_problems(data: object) -> list[str]:
    """One line per problem of a probe records file; an empty list means every record is complete."""
    if data is None:
        return []
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("records"), list):
        return ['probe_records.json must be {"version": 1, "records": [...]}']
    out = []
    for i, r in enumerate(data["records"]):
        if not isinstance(r, dict):
            out.append(f"record {i}: not an object")
            continue
        out += [f"record {i}: {k} is missing or empty" for k in ("test_id", "broken_condition", "red_run_id") if not (isinstance(r.get(k), str) and r[k].strip())]
        out += [f"record {i}: unknown field {k}" for k in sorted(set(r) - {"test_id", "broken_condition", "red_run_id", "row"})]
    return out


def probe_for(test_id: str | None, data: object, row: str | None = None) -> dict | None:
    """The complete probe record that names exactly ``test_id`` and that ``row``, else None (a record that names no row proves nothing about this gate)."""
    if not test_id or probe_problems(data) or not data:
        return None
    for r in data["records"]:
        if r["test_id"] == test_id and r.get("row") == row:
            return r
    return None
