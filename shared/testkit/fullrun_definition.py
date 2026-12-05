"""Full-run harness, generic scenario loader: which plugin, which golden scenario modules, driven by the conversion definition.

G10a moved the harness with the changelog's scenario modules named in the code. Here the plugin comes from its
conversion definition (``plugins/<name>/conversion_definition.json``, schema ``shared/schemas/conversion_definition.schema.json``):
``plugin_root``, ``skill_path``, the one ``test_roots`` entry inside the plugin, and the scenario ids it lists. The golden root
is found by convention, the way the changelog pilot laid it out: ``<tests_root>/golden/`` is a package, every
``scenarios_*.py`` in it holds a ``SCENARIOS`` dict. The loader reads only what it needs and does not re-validate the
definition (``lib.conversion_definition`` does that); it refuses a path that leaves the exported tree. Trust: the definition
and the exported tree are trusted input, the loader imports Python from the tree (as the original harness did).

A definition that is not in the tree can be passed (``--definition``). The changelog plugin has none of its own yet, so
``PILOT`` stands in for exactly that plugin; any other plugin without a definition is refused. Standard library only.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path

PILOT = {"version": 2, "plugin": "shipwright-changelog", "plugin_root": "plugins/shipwright-changelog",
         "skill_path": "plugins/shipwright-changelog/skills/changelog/SKILL.md",
         "test_roots": ["plugins/shipwright-changelog/tests"], "scenarios": []}
# What capture and collect still take from the changelog's golden root (G10b limit): refuse early, in plain words, without them.
HELPERS = ("scenario_core", "driver_replay", "scenario_support")
CAPTURE_MODULES = ("scenarios_release", "scenarios_modes")
DEFINITION_NAME = "conversion_definition.json"
NAME = re.compile(r"[a-z][a-z0-9-]*")
REQUIRED = ("plugin", "plugin_root", "skill_path", "test_roots")


@dataclass(frozen=True)
class Conversion:
    plugin: str
    plugin_root: str
    skill_path: str
    tests_root: str
    scenario_ids: tuple[str, ...]
    source: str  # where the definition came from: a file path, or "built-in pilot definition"

    def as_run(self) -> dict:
        return asdict(self)

    @classmethod
    def from_run(cls, data: dict) -> "Conversion":
        """The definition a run recorded, read back through ``parse`` so a hand-edited run.json passes the same checks."""
        names = {f.name for f in fields(cls)}
        if not isinstance(data, dict) or set(data) != names or not isinstance(data["scenario_ids"], (list, tuple)):
            raise SystemExit(f"run.json: the recorded definition must hold exactly {', '.join(sorted(names))}")
        return parse({"version": 2, "plugin": data["plugin"], "plugin_root": data["plugin_root"], "skill_path": data["skill_path"],
                      "test_roots": [data["tests_root"]], "scenarios": [{"id": i} for i in data["scenario_ids"]]},
                     str(data["source"]))


def _relative(value, what: str) -> str:
    if not isinstance(value, str) or not value or value.startswith(("/", "\\")) or ":" in value or "\\" in value \
            or ".." in value.split("/"):
        raise SystemExit(f"definition: {what} must be a repo-relative POSIX path, got {value!r}")
    return value


def parse(definition, source: str) -> Conversion:
    if not isinstance(definition, dict) or definition.get("version") != 2:
        raise SystemExit(f"definition {source}: not a version-2 conversion definition (see shared/schemas/conversion_definition.schema.json)")
    missing = [k for k in REQUIRED if k not in definition]
    if missing:
        raise SystemExit(f"definition {source}: missing {', '.join(missing)}")
    root = _relative(definition["plugin_root"], "plugin_root")
    skill = _relative(definition["skill_path"], "skill_path")
    roots = definition["test_roots"]
    listed = definition.get("scenarios", [])
    if not isinstance(listed, list) or not all(isinstance(s, dict) and "id" in s for s in listed) \
            or not isinstance(roots, list) or not all(isinstance(r, str) for r in roots):
        raise SystemExit(f"definition {source}: scenarios must be a list of objects with an id, test_roots a list of paths")
    inside = [_relative(r, "test_roots entry") for r in roots if r.startswith(root + "/")]
    if len(inside) != 1:
        raise SystemExit(f"definition {source}: test_roots needs exactly one entry inside {root}, found {len(inside)}")
    ids = tuple(str(s["id"]) for s in listed)
    if len(set(ids)) != len(ids):
        raise SystemExit(f"definition {source}: a scenario id is listed twice")
    if not isinstance(definition["plugin"], str) or not NAME.fullmatch(definition["plugin"]) or not skill.startswith(root + "/"):
        raise SystemExit(f"definition {source}: plugin must be a plugin name (lower case, digits, hyphens) and skill_path must lie under {root}")
    return Conversion(definition["plugin"], root, skill, inside[0], ids, source)


def run_conversion(run: dict) -> Conversion:
    """The definition a built run recorded; a run built before G10b recorded none and was a changelog run."""
    if "definition" in run:
        return Conversion.from_run(run["definition"])
    return parse(PILOT, "built-in pilot definition (run built before the loader)")


def resolve(tree: Path, plugin: str | None = None, definition_path: str | None = None) -> Conversion:
    """The definition: the file passed (its plugin must match ``plugin`` when that is given), else the plugin's own file in the
    exported tree, else the pilot's built-in one. ``plugin`` None means the changelog pilot, or whatever the file names."""
    if plugin is not None and not NAME.fullmatch(plugin):
        raise SystemExit(f"--plugin {plugin!r} is not a plugin name")
    if definition_path:
        got = parse(_read(Path(definition_path)), definition_path)
    else:
        plugin = plugin or PILOT["plugin"]
        path = tree / "plugins" / plugin / DEFINITION_NAME
        if path.is_file():
            got = parse(_read(path), f"{plugin}/{DEFINITION_NAME}")
        elif plugin == PILOT["plugin"]:
            got = parse(PILOT, "built-in pilot definition")
        else:
            raise SystemExit(f"no definition for {plugin}: expected {path} in the repository, or pass --definition")
    if plugin is not None and got.plugin != plugin:
        raise SystemExit(f"definition {got.source} names plugin {got.plugin}, not {plugin}")
    return got


def _read(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"cannot read the definition {path}: {error}")


def golden_dir(tree: Path, conv: Conversion) -> Path:
    path = (tree / conv.tests_root / "golden").resolve()
    if not path.is_relative_to(tree.resolve()) or not (path / "__init__.py").is_file():
        raise SystemExit(f"{conv.plugin}: no golden root (a package) at {conv.tests_root}/golden in the exported tree")
    return path


def module_names(tree: Path, conv: Conversion) -> list[str]:
    names = sorted(p.stem for p in golden_dir(tree, conv).glob("scenarios_*.py"))
    if not names:
        raise SystemExit(f"{conv.plugin}: {conv.tests_root}/golden has no scenarios_*.py module")
    return names


def import_golden(tree: Path, conv: Conversion):
    """The golden package and its scenario modules, imported FROM THE EXPORTED TREE; every id the definition lists must exist."""
    golden_path = golden_dir(tree, conv)
    absent = [m for m in (*HELPERS, *CAPTURE_MODULES) if not (golden_path / f"{m}.py").is_file()]
    if absent:  # before anything of the tree is imported
        raise SystemExit(f"{conv.plugin}: the harness still follows the changelog's golden root; {conv.tests_root}/golden lacks "
                         f"{', '.join(m + '.py' for m in absent)}")
    sys.path[:0] = [str(tree / conv.tests_root), str(tree / "shared" / "testkit")]
    golden = importlib.import_module("golden")
    if Path(golden.__file__).resolve().parent != golden_path:
        raise SystemExit(f"golden imported from {golden.__file__}, not from {conv.tests_root}/golden of {tree}")
    mods = {m: importlib.import_module(f"golden.{m}") for m in module_names(tree, conv)}
    for name, mod in mods.items():
        if not isinstance(getattr(mod, "SCENARIOS", None), dict):
            raise SystemExit(f"{conv.tests_root}/golden/{name}.py has no SCENARIOS dict")
    known = {sid for mod in mods.values() for sid in mod.SCENARIOS}
    unknown_ids = sorted(set(conv.scenario_ids) - known)
    if unknown_ids:
        raise SystemExit(f"the definition lists scenarios the golden modules do not define: {', '.join(unknown_ids)}")
    return golden, mods


def all_scenarios(mods) -> dict:
    out: dict = {}
    for name, mod in mods.items():
        for sid, sc in mod.SCENARIOS.items():
            if sid in out:
                raise SystemExit(f"scenario {sid} is defined in {out[sid][0]} and in {name}")
            out[sid] = (name, sc)
    return out
