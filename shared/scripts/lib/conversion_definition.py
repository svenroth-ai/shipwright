"""Plugin conversion definition: the validator and the loader (campaign dfp-generator, unit G4).

A definition file (``plugins/<name>/conversion_definition.json``) describes one plugin once, so a conversion campaign
can be generated from it. Shape: ``shared/schemas/conversion_definition.schema.json``. This module checks the shape
and then the FACTS against a repository view (``lib.conversion_repo_view``): the working tree, or the tree at the
definition's own ``base_commit`` when it carries one.

Two tiers, in order; the second only runs on a structurally valid definition:
  1. shape (the schema), every error reported;
  2. facts: every named path exists, ``skill_path`` lies under ``plugin_root``, scenario axes use declared axes and
     values, a ``match`` pattern is found in its file. Then the MONOREPO-ONLY checks, each skipped when its source is
     absent so a customer repository validates without them: FR ids exist in the spec; test roots are registered in
     ``suite.ci_groups`` (the plugin's own roots in the named ``group``); the entry in the Tz registry
     ``shared/config/plugin_conversion.json``, when one exists, names the same skill (a link, never a copy).

Reads only. Returns problems as data; ``load_definition`` raises one ``DefinitionError`` holding them all.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator

from lib import ci_groups as _ci_groups
from lib import shipwright_paths as _sp
from lib.shipwright_layout import LayoutError
from lib.conversion_definition_prose import prose_problems
from lib.conversion_repo_view import ViewError, open_view

__all__ = ["DefinitionError", "Problem", "SCHEMA_PATH", "default_path", "known_fr_ids", "load_definition", "validate"]

SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "conversion_definition.schema.json"
#: The Tz registry of check_plugin_conversion.py. The definition links to it by plugin name; it is never copied.
REGISTRY_REL = "shared/config/plugin_conversion.json"
_PLANNING = ".shipwright/planning"
_FR_ROW = re.compile(r"^\|\s*(FR-\d+\.\d+)\s*\|", re.M)
_FR_HEAD = re.compile(r"^#{2,4}\s+(FR-\d+\.\d+)\b", re.M)


@dataclass(frozen=True)
class Problem:
    pointer: str   # JSON pointer into the definition ("" = the whole file)
    message: str

    def __str__(self) -> str:
        return f"{self.pointer or '/'}: {self.message}"


class DefinitionError(Exception):
    """The definition is unreadable, malformed or contradicts the repository; ``problems`` lists every reason."""

    def __init__(self, problems: list[Problem]):
        self.problems = problems
        super().__init__("; ".join(str(p) for p in problems))


def default_path(plugin: str, repo_root: Path | str) -> Path:
    """Where this monorepo keeps a plugin's definition (brief decision d). A customer repository passes its own path."""
    return Path(repo_root) / "plugins" / plugin / "conversion_definition.json"


def _pointer(parts) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def _shape_problems(definition) -> list[Problem]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(definition), key=lambda e: list(map(str, e.absolute_path)))
    return [Problem(_pointer(e.absolute_path), e.message) for e in errors]


def _path_entries(d: dict):
    """Every repo path the definition names that must exist: (pointer, path)."""
    yield "/plugin_root", d["plugin_root"]
    yield "/skill_path", d["skill_path"]
    for field in ("prose_inputs", "prose_exclude", "runtime_inputs", "test_roots", "other_plugin_callers"):
        for i, rel in enumerate(d.get(field, [])):
            yield f"/{field}/{i}", rel
    for i, src in enumerate(d["enforcement_sources"]):
        yield f"/enforcement_sources/{i}/path", src["path"]


def _fact_problems(d: dict, view) -> list[Problem]:
    out = [Problem(ptr, f"path {rel!r} does not exist{_at(view)}") for ptr, rel in _path_entries(d) if not view.exists(rel)]
    if not view.is_dir(d["plugin_root"]) and view.exists(d["plugin_root"]):
        out.append(Problem("/plugin_root", "plugin_root is not a directory"))
    if not d["skill_path"].startswith(d["plugin_root"] + "/"):
        out.append(Problem("/skill_path", f"skill_path must lie under plugin_root {d['plugin_root']!r}"))
    for i, rel in enumerate(d["test_roots"]):
        if view.exists(rel) and not view.is_dir(rel):
            out.append(Problem(f"/test_roots/{i}", f"test root {rel!r} is not a directory"))
    for i, src in enumerate(d["enforcement_sources"]):
        out.extend(_match_problem(i, src, view))
    out += [Problem(ptr, msg) for ptr, msg in prose_problems(d, view)]
    return out + _scenario_problems(d)


def _match_problem(i: int, src: dict, view) -> list[Problem]:
    if "match" not in src:
        return []
    try:
        rx = re.compile(src["match"])
    except re.error as exc:
        return [Problem(f"/enforcement_sources/{i}/match", f"not a valid regular expression: {exc}")]
    if view.is_dir(src["path"]):   # a directory source (e.g. a verifier package): match narrows by file name
        if not any(rx.search(name) for name in view.list_dir(src["path"])):
            return [Problem(f"/enforcement_sources/{i}/match", f"no file name in {src['path']!r} matches {src['match']!r}")]
        return []
    text = view.read(src["path"])
    if text is None:
        if not view.exists(src["path"]):
            return []   # a missing path is already reported
        return [Problem(f"/enforcement_sources/{i}/path", f"{src['path']!r} is not a readable file, so 'match' cannot be checked")]
    if not rx.search(text):
        return [Problem(f"/enforcement_sources/{i}/match", f"{src['path']!r} does not contain {src['match']!r}")]
    return []


def _scenario_problems(d: dict) -> list[Problem]:
    out, seen, axes = [], set(), d["truth_table_axes"]
    for i, sc in enumerate(d["scenarios"]):
        if sc["id"] in seen:
            out.append(Problem(f"/scenarios/{i}/id", f"duplicate scenario id {sc['id']!r}"))
        seen.add(sc["id"])
        for axis, value in sc.get("axes", {}).items():
            if axis not in axes:
                out.append(Problem(_pointer(["scenarios", i, "axes", axis]), f"axis {axis!r} is not in truth_table_axes"))
            elif value not in axes[axis]:
                out.append(Problem(_pointer(["scenarios", i, "axes", axis]), f"{value!r} is not a value of axis {axis!r} {axes[axis]}"))
    return out


def _at(view) -> str:
    return f" at commit {view.commit[:12]}" if view.commit else ""


def _json_at(view, rel: str, what: str):
    """(data, problem): ``(None, None)`` when the source is absent, a problem when present but unreadable."""
    text = view.read(rel)
    if text is None:
        return None, None
    try:
        return json.loads(text), None
    except ValueError as exc:
        return None, Problem("", f"{what} ({rel}) is not valid JSON: {exc}")


def _fr_ids(view) -> tuple[set[str], bool]:
    """``(FR ids, spec_text_seen)``: a spec file with text that yields no id is not the same as no spec."""
    ids: set[str] = set()
    seen = False
    for split in view.list_dir(_PLANNING):
        if split == "iterate":
            continue
        text = view.read(f"{_PLANNING}/{split}/spec.md")
        if text and text.strip():
            seen = True
            ids.update(_FR_ROW.findall(text))
            ids.update(_FR_HEAD.findall(text))
    return ids, seen


known_fr_ids = _fr_ids   # public name for the G5 tools: the requirement ids a repository view's spec holds


def _fr_problems(d: dict, view) -> list[Problem]:
    known, seen = _fr_ids(view)
    if not seen:   # no spec at all (a customer repository): nothing to compare against
        return []
    if not known:  # a spec is there but this reader finds no requirement in it: fail closed, never skip silently
        return [Problem("/scope_frs", f"the spec{_at(view)} has text but no requirement id could be read from it")]
    return [Problem(f"/scope_frs/{i}", f"{fr} is not a requirement of the spec{_at(view)}")
            for i, fr in enumerate(d["scope_frs"]) if fr not in known]


def _group_problems(d: dict, view) -> list[Problem]:
    try:
        rel = _sp.rel_at("test_config", view.commit, view.root)
    except (LayoutError, OSError, ViewError) as exc:   # two copies / unfinished move / git unreadable (GitReadError is an OSError)
        return [Problem("", f"the test configuration could not be located: {exc}")]
    cfg, problem = _json_at(view, rel, "the test configuration")
    if problem or cfg is None:
        return [problem] if problem else []   # absent: a customer repo, skipped
    suite = cfg.get("suite") if isinstance(cfg, dict) else None
    if not isinstance(suite, dict) or "ci_groups" not in suite:
        return []                             # no suite.ci_groups here (a customer repo, an older commit): skipped
    try:   # the repository's own reader of this map, so the two cannot drift
        groups = _ci_groups.parse({k: v for k, v in suite["ci_groups"].items() if k not in _ci_groups.RETIRED_KEYS}
                                  if isinstance(suite["ci_groups"], dict) else suite["ci_groups"])
    except _ci_groups.CiGroupsError as exc:
        return [Problem("", f"suite.ci_groups in the test configuration ({rel}) is malformed: {exc}")]
    registered, out = groups.root_to_group(), []
    if d["group"] not in {g.id for g in groups.groups}:
        out.append(Problem("/group", f"group {d['group']!r} is not in suite.ci_groups.groups"))
    own = d["plugin_root"] + "/"
    for i, root in enumerate(d["test_roots"]):
        if root not in registered:
            out.append(Problem(f"/test_roots/{i}", f"test root {root!r} is not registered in suite.ci_groups"))
        elif root.startswith(own) and registered[root] != d["group"] and d["group"] in registered.values():
            out.append(Problem(f"/test_roots/{i}", f"the plugin's own test root {root!r} is not in group {d['group']!r}"))
    return out


def _registry_problems(d: dict, view) -> list[Problem]:
    reg, problem = _json_at(view, REGISTRY_REL, "the conversion registry")
    if problem or reg is None:
        return [problem] if problem else []
    plugins = reg.get("plugins") if isinstance(reg, dict) else None
    if not isinstance(plugins, list):
        return [Problem("", f"the conversion registry ({REGISTRY_REL}) has no 'plugins' list")]
    entry = next((p for p in plugins if isinstance(p, dict) and p.get("plugin") == d["plugin"]), None)
    if entry and entry.get("skill") != d["skill_path"]:
        return [Problem("/skill_path", f"the conversion registry names skill {entry.get('skill')!r} for {d['plugin']}, "
                                         f"the definition {d['skill_path']!r}: one of them is wrong")]
    return []


def validate(definition, repo_root: Path | str, *, use_pin: bool = False) -> list[Problem]:
    """Every problem of ``definition`` against the repository at ``repo_root``; empty = valid.

    By default the facts are read from the working tree, also for a definition that carries ``base_commit`` (a live
    definition must not validate against an old tree by accident). ``use_pin=True`` (fixtures, the G5 reproduction)
    checks a definition carrying ``base_commit`` against that commit's tree instead.
    """
    if not isinstance(definition, dict):
        return [Problem("", "a definition is a JSON object")]
    problems = _shape_problems(definition)
    if problems:
        return problems
    try:
        view = open_view(repo_root, definition.get("base_commit") if use_pin else None)
    except ViewError as exc:
        return [Problem("/base_commit" if definition.get("base_commit") else "", str(exc))]
    out: list[Problem] = []
    for name, check in (("paths and scenarios", _fact_problems), ("requirement ids", _fr_problems),
                        ("test groups", _group_problems), ("conversion registry", _registry_problems)):
        try:
            out += check(definition, view)
        except (ViewError, OSError) as exc:   # one source failing mid-check must not hide the other checks' findings
            out.append(Problem("", f"the repository could not be read for the {name} check: {exc}"))
    return out


def load_definition(path: Path | str, repo_root: Path | str, *, use_pin: bool = False) -> dict:
    """Read, validate and return the definition at ``path``; raise :class:`DefinitionError` listing every problem.

    ``repo_root`` is explicit: a customer repository has no ``plugins/<name>/``, so the definition's location says
    nothing about where the repository starts. ``use_pin`` is as in :func:`validate`.
    """
    p = Path(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DefinitionError([Problem("", f"{p} could not be read as JSON: {exc}")]) from exc
    problems = validate(data, repo_root, use_pin=use_pin)
    if problems:
        raise DefinitionError(problems)
    return data
