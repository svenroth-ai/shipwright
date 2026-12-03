"""Where a plugin's gates, verifiers, checks and hooks are found (campaign dfp-generator, unit G5).

One reader per ``enforcement_sources`` kind of the plugin definition; each returns entries
``{"id", "kind", "source", "name", "script", "text", "shared"}``. ``script`` is the repo path whose text is read for
anchors, ``shared`` is true for anything outside the plugin's own root (it serves other plugins too, so a single plugin's
campaign can never remove it). ``match`` narrows a source to the plugin's own part: a CI job's text, a verifier function's
source, a directory's file names. ``codeowners`` is not a source of entries; it supplies anchors (see ``conversion_weight``).
"""

from __future__ import annotations

import ast
import json
import posixpath
import re


from lib.conversion_definition_prose import covered_by

__all__ = ["entries_for"]

_SCRIPT = re.compile(r"[^\s\"']+\.py\b")
_SKIP_DIRS = ("__pycache__", ".git", "node_modules")


def _entry(kind, source, name, script, text, shared, id_=None):
    return {"id": id_ or f"{kind}:{source}:{name}", "kind": kind, "source": source, "name": name, "script": script,
            "text": text, "shared": shared}


def _hooks(src, d, view):
    try:
        data = json.loads(view.read(src["path"]) or "")
    except ValueError as exc:   # present but unreadable: a problem, never an empty list that looks clean
        raise ValueError(f"{src['path']}: hooks file is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("hooks"), dict):
        raise ValueError(f"{src['path']}: hooks file has no 'hooks' mapping")
    rx = re.compile(src["match"]) if src.get("match") else None   # a shared hooks file is narrowed to the commands that match
    out = []
    for event, groups in data["hooks"].items():
        for group in groups if isinstance(groups, list) else []:
            for hook in (group.get("hooks", []) if isinstance(group, dict) else []):
                if not isinstance(hook, dict):
                    continue
                cmd = str(hook.get("command", ""))
                if rx is not None and not rx.search(cmd):
                    continue
                scripts = [posixpath.normpath(s.replace("${CLAUDE_PLUGIN_ROOT}", d["plugin_root"]).replace("$CLAUDE_PLUGIN_ROOT", d["plugin_root"]))
                           for s in _SCRIPT.findall(cmd)]
                for s in scripts or [None]:
                    name = f"{event}: {s or cmd[:60]}"
                    shared = not covered_by(s, [d["plugin_root"]]) if s else False
                    text = (view.read(s) or "") if s else cmd
                    out.append(_entry("hook", src["path"], name, s, text, shared))
    return out


def _ci(src, d, view):
    """One entry per job of the workflow's ``jobs`` mapping (parsed, so indentation, quoting and comments do not matter)."""
    import yaml   # local: a consumer project may not have PyYAML, and only a ci_workflow source needs it
    try:
        jobs = (yaml.safe_load(view.read(src["path"]) or "") or {}).get("jobs") or {}
    except (yaml.YAMLError, AttributeError):
        jobs = {}
    if not isinstance(jobs, dict) or not jobs:
        raise ValueError(f"{src['path']}: a ci_workflow source with no readable 'jobs' mapping")
    rx = re.compile(src["match"]) if src.get("match") else None
    out = []
    for name, job in jobs.items():
        block = f"{name}\n{yaml.safe_dump(job, sort_keys=False, default_flow_style=False, width=10**6)}"
        if rx is None or rx.search(block):
            entry = _entry("ci_job", src["path"], str(name), None, block, True)
            entry["aliases"] = [str(job["name"])] if isinstance(job, dict) and job.get("name") else []   # the name GitHub reports as the check
            out.append(entry)
    return out


def _functions(rel, text, rx):
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:   # a verifier that does not parse is a problem, never a gate that silently vanishes
        raise ValueError(f"{rel}: verifier source does not parse: {exc}") from exc
    segs = [(n.name, ast.get_source_segment(text, n) or "") for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("check_")]
    return [(name, seg) for name, seg in segs if rx is None or rx.search(seg)]


def _py_files(view, rel):
    if not view.is_dir(rel):
        return [rel] if view.exists(rel) else []
    out = []
    for n in view.list_dir(rel):
        if n in _SKIP_DIRS:
            continue
        child = f"{rel}/{n}"
        out += _py_files(view, child) if view.is_dir(child) else ([child] if n.endswith(".py") else [])
    return out


def _verifiers(src, d, view):
    rx = re.compile(src["match"]) if src.get("match") else None
    is_dir = view.is_dir(src["path"])
    out = []
    for f in _py_files(view, src["path"]):
        if is_dir and rx is not None and not rx.search(f.rsplit("/", 1)[-1]):
            continue   # a directory: the pattern narrows by file name
        text = view.read(f) or ""
        # a function's own source is what names its promise: a file-wide FR id would anchor every check in it
        out += [_entry("verifier", f, n, f, seg, not covered_by(f, [d["plugin_root"]]))
                for n, seg in _functions(f, text, None if is_dir else rx)]
    return out


def _file_gate(src, d, view):
    rx = re.compile(src["match"]) if src.get("match") else None
    out, is_dir = [], view.is_dir(src["path"])
    for f in _py_files(view, src["path"]):
        text = view.read(f) or ""
        if rx is None or rx.search(f.rsplit("/", 1)[-1] if is_dir else text):   # a directory: by file name, as the validator does
            out.append(_entry(src["kind"], f, f.rsplit("/", 1)[-1], f, text, not covered_by(f, [d["plugin_root"]])))
    return out


_READERS = {"hooks": _hooks, "ci_workflow": _ci, "verifier_registry": _verifiers, "guard": _file_gate, "other": _file_gate}


def entries_for(definition: dict, view) -> list[dict]:
    """Every gate/verifier/check/hook of the plugin, in source order, ids unique (a repeat of an id is dropped)."""
    callers = "\n".join(view.read(c) or "" for c in definition["other_plugin_callers"])
    seen, out = set(), []
    for src in definition["enforcement_sources"]:
        reader = _READERS.get(src["kind"])
        for e in (reader(src, definition, view) if reader else []):
            if e["id"] not in seen:
                seen.add(e["id"])
                if e["script"] and not e["shared"] and e["script"].rsplit("/", 1)[-1] in callers:
                    e["shared"] = True   # a file outside the plugin names it: it serves more than this plugin
                out.append(e)
    return out
