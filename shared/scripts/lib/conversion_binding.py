"""The binding analysis: one class per test of a plugin's test roots (campaign dfp-binding, unit G11; programme rule P18).

``analyse(definition, view)`` reads the tests by AST (nothing is imported, no pytest collection runs; ``conversion_binding_scan``) and gives
every test function exactly one class, in this order:

1. ``orphan``: the test's module certainly no longer exists (a module-level import into the plugin's own tree ends nowhere in a regular
   package, the test is unmarked and nothing else is in doubt), or the operator's list names it. Never when a path insertion, a helper
   that changes ``sys.path``, a namespace directory or a marker the scan cannot read is in play: that is ``uncertain``.
2. ``bound``: a ``covers(...)`` or ``scenario(...)`` marker (inherited and parametrised ones included). ``skip`` says ``static`` (covered
   but skipped: counted, never covering), ``conditional`` (``skipif`` / ``importorskip``, counted and listed), ``unreadable`` (a marker
   the scan cannot read may be a skip: counted, never covering) or ``None``.
3. ``gate_or_hook``: the test file imports or names a script of the weight inventory's gates and hooks.
4. ``uncertain``: the test executes the plugin's code dynamically (``runpy``, ``importlib`` loading, a ``subprocess`` that runs the plugin's
   own script or CLI, or whose program is not a literal; ``os.exec*``, ``os.spawn*``, ``pty.spawn`` and ``getoutput`` included), its source
   does not parse, a marker cannot be read, it reads a data or prose file of the plugin (``hooks.json``, ``SKILL.md``, ...: "reads plugin
   data"), an import cannot be placed (a ``sys.path`` insertion in its scope cannot be read, a namespace directory, or a name that is
   neither stdlib nor resolved but is also a name of the plugin's own tree), or the analysis ran out of time.
5. ``module_anchored``: it reaches, by import, a plugin module that a bound test (not statically skipped) also reaches; a bound test that is itself
   dynamic reaches every module of the plugin. Reach is per test file: a file's imports count for each test in it.
6. ``candidate``: no class places it.

The rules shield on doubt: they take tests out of the panel's input, never add one. ``counts.shielded_by_dynamic_reach`` says how many tests
are shielded only by dynamic reach. A parametrised function is one unit. Bounded: indexes are built once; past ``time_bound`` seconds the
tests whose reach is not yet computed are ``uncertain``. Returns plain data; the chain from capability to test is ``conversion_binding_chain``.
"""

from __future__ import annotations

import posixpath
import time

from lib.conversion_binding_chain import chain
from lib.conversion_binding_modules import Index
from lib.conversion_binding_reads import data_hit, plugin_data, source_names
from lib.conversion_weight_sources import entries_for

__all__ = ["CLASSES", "VERSION", "analyse", "blocking"]

VERSION = 1
CLASSES = ("orphan", "bound", "gate_or_hook", "uncertain", "module_anchored", "candidate")
_EXTERNAL = {"git", "gh", "ls", "echo", "cat", "which", "where", "curl", "docker", "pip"}   # programs that are not the plugin's own code
_PYTHONS = {"python", "python3", "py", "uv", "uvx", "pythonw"}


def _plugin_hit(token, idx: Index, stems: set[str], as_module: bool = False) -> bool:
    if not isinstance(token, str):
        return True   # a non-literal argument is doubt
    tok = token.replace("\\", "/").lstrip("./")
    base = posixpath.basename(tok)
    return idx.under(tok, idx.plugin_root) or (not as_module and base in stems) or (as_module and any(seg in {s[:-3] for s in stems} for seg in tok.split(".")))


def _subprocess_hit(argv, idx: Index, stems: set[str]) -> bool:
    toks = argv.split() if isinstance(argv, str) else argv
    if not toks or not isinstance(toks, list):
        return True
    toks = [t if isinstance(t, str) else None for t in toks]   # a nested list or any other non-string element is as unreadable as a name
    if toks[0] is None:
        return True
    first = toks[0]
    interp = first == "<python>" or posixpath.basename(first.replace("\\", "/")).lower().removesuffix(".exe") in _PYTHONS
    if not interp:   # a literal argument naming the plugin's own file is dynamic reach whatever the program is; a non-literal one is doubt unless the program is a known external tool
        if any(isinstance(t, str) and _plugin_hit(t, idx, stems) for t in toks):
            return True
        return first not in _EXTERNAL and any(t is None for t in toks)
    rest, i = toks[1:], 0
    if any(isinstance(t, str) and not t.startswith("-") and _plugin_hit(t, idx, stems) for t in rest):
        return True   # ``uv run python <script>`` and option values: any literal argument naming the plugin's own script
    while i < len(rest):
        t = rest[i]
        if t is None:
            return True
        if t in ("-m", "-c"):
            nxt = rest[i + 1] if i + 1 < len(rest) else ""
            if nxt is None:
                return True
            return _plugin_hit(nxt, idx, stems, as_module=True) if t == "-m" else any(s[:-3] in nxt for s in stems)
        if t.startswith("-") or t == "run":
            i += 1
            continue
        return _plugin_hit(t, idx, stems)
    return False


def _dyn_hit(d: dict, idx: Index, stems: set[str]) -> bool:
    if d["kind"] == "exec":
        return True   # exec/eval/compile of a source that is not a literal
    if d["kind"] == "subprocess":
        return _subprocess_hit(d["argv"], idx, stems)
    if d["kind"] == "importlib" and d["fn"] == "import_module" and d["literal"]:
        return False   # a literal module name is an import edge
    path = d.get("path")
    if d["kind"] == "runpy" or d["fn"] == "spec_from_file_location":
        return path is None or idx.under(path, idx.plugin_root)
    return True


def analyse(definition: dict, view, orphans=(), time_bound: float = 120.0, clock=time.monotonic, index: Index | None = None) -> dict:
    """The binding data of ``definition``'s plugin (see the module text). ``index`` (an ``Index`` of the same view) lets a caller reuse the reach it computes (``conversion_eligibility``)."""
    started = clock()
    idx = index or Index(view, definition["plugin_root"], definition["test_roots"])
    test_files = [f for f in sorted(idx.files) if idx.in_tests(f) and f.endswith(".py") and posixpath.basename(f) != "conftest.py"
                  and (posixpath.basename(f).startswith("test_") or f.endswith("_test.py"))]
    scans = {f: idx.scan(f) for f in test_files}
    stems = {posixpath.basename(f) for f in idx.files if idx.is_plugin(f) and posixpath.basename(f) != "__init__.py"}
    stems |= {posixpath.basename(f) for f in idx.files if idx.under(f, idx.plugin_root) and not idx.in_tests(f) and not f.endswith(".py")}   # hooks and scripts of any kind
    plugin_files = plugin_data(idx)   # hooks.json, SKILL.md, plugin.json, schemas, data directories, the plugin's .py names
    reads_memo: dict[str, tuple[bool, frozenset]] = {}

    def reads_of(h: str) -> tuple[bool, frozenset]:   # per file: names plugin data / the plugin's .py files by literal
        if h not in reads_memo:
            strings = (idx.scan(h).strings if idx.scan(h) else ())
            reads_memo[h] = (data_hit(strings, plugin_files), frozenset(source_names(strings, plugin_files)))
        return reads_memo[h]

    gates = {e["script"] for e in entries_for(definition, view) if e.get("script")}
    gate_names = {posixpath.basename(g) for g in gates}
    timed_out = False
    reaches: dict[str, dict | None] = {}
    for f in test_files:   # first, so that the helper modules outside the test roots that tests import are known before the dynamic calls are collected
        if scans[f] is not None and scans[f].ok:
            if clock() - started <= time_bound:
                reaches[f] = idx.reach(f)
            else:
                reaches[f], timed_out = None, True
    outside = sorted(set().union(*(r["outside"] for r in reaches.values() if r)))
    fn_dyn: dict[str, bool] = {}
    fn_calls: dict[str, set[str]] = {}
    autouse: dict[str, set[str]] = {}
    for f in [*(g for g in idx.files if idx.in_tests(g) and g.endswith(".py")), *outside]:
        sc = idx.scan(f)
        for name, info in (sc.funcs.items() if sc else []):
            fn_dyn[name] = fn_dyn.get(name, False) or any(_dyn_hit(d, idx, stems) for d in info["dyn"])
            fn_calls.setdefault(name, set()).update(info["calls"])
            if info["autouse"]:
                autouse.setdefault(f, set()).add(name)
    dynamic_names = {n for n, hit in fn_dyn.items() if hit}   # fixed point: a function that calls a dynamic one is dynamic (cycles and order cannot matter)
    changed = True
    while changed:
        changed = False
        for n, calls in fn_calls.items():
            if n not in dynamic_names and calls & dynamic_names:
                dynamic_names.add(n)
                changed = True

    def dyn_name(name: str) -> bool:
        return name in dynamic_names

    module_dyn_memo: dict[str, bool] = {}

    def module_dyn(f: str) -> bool:
        if f not in module_dyn_memo:
            sc = idx.scan(f)
            module_dyn_memo[f] = bool(sc) and (any(_dyn_hit(d, idx, stems) for d in sc.module_dyn) or any(dyn_name(c) for c in sc.module_calls))
        return module_dyn_memo[f]

    tests: list[dict] = []
    pending: list[tuple[dict, object, dict | None, bool]] = []   # (row, unit, reach, dynamic)
    for f in test_files:
        sc = scans[f]
        if sc is None or not sc.ok:
            tests.append({"id": f"{f}::*", "file": f, "class": "uncertain", "reason": "unparsable", "skip": None, "covers": [], "scenarios": [], "parametrised": False})
            continue
        reach = reaches.get(f)
        helpers = [f, *idx.conftests(f), *(reach["helpers"] if reach else []), *(sorted(reach["outside"]) if reach else [])]
        seen_reads = [reads_of(h) for h in helpers]   # the test file, its conftests, its helpers, the helpers outside the test roots
        imported_py = {posixpath.basename(p) for p in reach["plugin"]} if reach else set()
        reads_data = any(r[0] for r in seen_reads) or bool(set().union(*(r[1] for r in seen_reads)) - imported_py)   # a pin of a plugin script's text the test does not import
        file_dyn = any(module_dyn(h) for h in helpers) or any(dyn_name(n) for h in helpers for n in autouse.get(h, ()))
        file_gate = False
        if reach is not None:
            roots, _ = idx.roots_for(f)
            direct = idx.edges(f, roots)[0]
            file_gate = bool(direct & gates) or any(n in s for s in sc.strings for n in gate_names)
        for u in sc.units:
            dynamic = file_dyn or any(_dyn_hit(d, idx, stems) for d in u.dyn) or any(dyn_name(n) for n in (*u.calls, *u.params))
            row = {"id": u.id, "file": f, "class": "", "reason": "", "skip": u.skip, "covers": sorted(u.covers), "dead_covers": sorted(u.dead_covers), "scenarios": sorted(u.scenarios),
                   "parametrised": u.parametrised, "_gate": file_gate, "_data": reads_data}
            pending.append((row, u, reach, dynamic))
            tests.append(row)
    listed = set(orphans)
    universal = any(r is not None and (u.marked or u.covers or u.scenarios) and u.skip != "static" and dyn for _row, u, r, dyn in pending)
    anchored: set[str] = set()
    for _row, u, r, _dyn in pending:
        if r is not None and (u.marked or u.covers or u.scenarios) and u.skip != "static":
            anchored |= r["plugin"]
    anchors_unknown = timed_out or any(sc is None or not sc.ok for sc in scans.values()) or any(
        r is None and (u.marked or u.covers or u.scenarios) for _row, u, r, _dyn in pending)   # a bound test whose reach is unknown may anchor any module
    for row, u, r, dynamic in pending:
        marked = bool(u.marked or u.covers or u.scenarios or u.dead_covers)
        certainly_gone = (r is not None and r["missing"] and not marked and not dynamic and not u.opaque and not u.unreadable
                          and not (r["scope_unresolved"] or r["helper_path"] or r["doubt"]))   # an orphan never beats the doubt shield
        if u.id in listed or certainly_gone:
            row["class"], row["reason"] = "orphan", "listed" if u.id in listed else "module gone"
        elif marked:
            row["class"] = "bound"
        elif row["_gate"]:
            row["class"], row["reason"] = "gate_or_hook", "names a gate or hook script"
        elif r is None:
            row["class"], row["reason"] = "uncertain", "time bound"
        elif dynamic:
            row["class"], row["reason"] = "uncertain", "dynamic reach"
        elif u.opaque:
            row["class"], row["reason"] = "uncertain", "parameter cases not readable"
        elif u.unreadable:
            row["class"], row["reason"] = "uncertain", "marker not readable"
        elif row["_data"]:
            row["class"], row["reason"] = "uncertain", "reads plugin data"
        elif r["doubt"]:
            row["class"], row["reason"] = "uncertain", "an import cannot be placed"
        elif r["missing"]:
            row["class"], row["reason"] = "uncertain", "a missing module is not certain"
        elif r["unresolved"] and r["scope_unresolved"]:
            row["class"], row["reason"] = "uncertain", "unplaced path insertion"
        elif r["plugin"] & anchored:
            row["class"], row["reason"] = "module_anchored", "static"
        elif r["plugin"] and universal:
            row["class"], row["reason"] = "module_anchored", "only by dynamic reach"
        elif anchors_unknown:
            row["class"], row["reason"] = "uncertain", "an anchor is unknown (time bound, unparsable file)"
        else:
            row["class"], row["reason"] = "candidate", "no bound test reaches a module of this test"
    for row in tests:
        row.pop("_gate", None)
        row.pop("_data", None)
    tests.sort(key=lambda t: t["id"])
    by = {c: sum(t["class"] == c for t in tests) for c in CLASSES}
    counts = {"tests": len(tests), "classes": by,
              "bound_conditional": sum(t["class"] == "bound" and t["skip"] == "conditional" for t in tests),
              "covered_but_skipped": sum(t["class"] == "bound" and t["skip"] == "static" for t in tests),
              "parametrised": sum(t["parametrised"] for t in tests),
              "shielded_by_dynamic_reach": sum((t["class"] == "uncertain" and t["reason"] == "dynamic reach") or t["reason"] == "only by dynamic reach" for t in tests)}
    files = {"test_files": len(test_files), "with_covers": sum(bool(s and s.has_covers) for s in scans.values()),
             "with_scenario": sum(bool(s and s.has_scenario) for s in scans.values())}
    timed_out = timed_out or clock() - started > time_bound   # work past the bound counts too, wherever it happened
    live = [t for t in tests if t["class"] != "orphan"]
    ch = chain(definition, view, live)
    return {"version": VERSION, "plugin": definition["plugin"], "base_commit": definition.get("base_commit"), "scope_frs": definition["scope_frs"],
            "files": files, "counts": counts, "timed_out": timed_out, "tests": tests, "chain": ch, "blocking": ch["blocking"]}


def blocking(data: dict) -> list[str]:
    """What stops gate 1: the chain's gaps (the data's own ``blocking`` list, read back)."""
    return list(data.get("blocking") or [])
