#!/usr/bin/env python3
"""F0 suite runner - diff-gated test markers (iterate-2026-11-29-f0-changelog-slow-git).

Operator principle (2026-11-29): tests run when they make sense for the change, not
blindly. A ``suite.diff_gated_markers`` entry in ``shipwright_test_config.json`` names a
pytest marker, the units it applies to and the repo paths whose change could break the
marked tests. When the merge-base diff touches none of those paths, F0 deselects the
marked tests in those units (``-m "not <marker>"``) and SAYS so; otherwise - or when the
changed files cannot be worked out - everything runs. CI never loads any of this and keeps
running every test on every PR.

Optional ``mark_files``: repo-relative globs of test files the runner marks itself, via the
one-module pytest plugin in ``shared/scripts/pytest_plugins`` (for a unit whose own pytest
config is frozen and so cannot register or apply the marker). The RUNNER expands the globs
to concrete repo-relative files (one glob implementation, this one); the plugin only compares
resolved paths. A unit that marks its tests in source simply omits ``mark_files``.

Fail-safe rules, each one tested:
* no ``origin/main``, no merge base, any git failure -> run everything;
* a stale ``origin/main`` only moves the merge base EARLIER, so the changed set can only
  grow (other people's commits join it) - a needless run, never a wrong skip;
* the decision is computed ONCE per F0 invocation and baked into the Unit (``markers`` +
  ``gate_payload``), which every attempt, retry and resume reads and which the resume
  signature hashes - never passed through ``extra_args`` (retries replace those).

ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import configparser
import json
import os
import re
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable

from scripts.tools.suite_units import SuiteConfigError, _sp
from scripts.tools.suite_gating_paths import (  # noqa: F401  (re-export: one import site)
    BASE_REF, changed_paths, expand, first_match, glob_regex,
)

#: The pytest plugin module ``-p`` loads, and the directory that holds it (and nothing else).
PLUGIN_MODULE = "shipwright_f0_marks"
PLUGIN_DIR = Path(__file__).resolve().parents[1] / "pytest_plugins"
#: env handed to the plugin: ``{"root": <abs repo root>, "marks": {marker: [repo-rel files]}}``.
MARKS_ENV = "SHIPWRIGHT_F0_MARKS"
_ENTRY_KEYS = {"units", "trigger_paths", "mark_files", "_comment"}
_MARKER_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")  # fullmatch: no trailing newline
_MARK_EXPR_WORDS = frozenset({"and", "or", "not", "True", "False", "None"})


def _config_triggers() -> tuple[str, ...]:
    """The gate's own config is always a trigger (a changed gate runs everything). Resolved
    per call, never spelled in the JSON: the root place and the post-move place (R1d) count."""
    return tuple(p for p in (_sp.legacy_rel("test_config"), _sp.new_rel("test_config")) if p)


class GateConfigError(SuiteConfigError, ValueError):
    """``suite.diff_gated_markers`` is malformed or cannot be applied (F0 exit 2)."""


@dataclass(frozen=True)
class Gate:
    marker: str
    units: tuple[str, ...]
    trigger_paths: tuple[str, ...]
    mark_files: tuple[str, ...] = ()


@dataclass(frozen=True)
class GateDecision:
    marker: str
    units: tuple[str, ...]
    skipped: bool
    reason: str
    base: str | None = None

    def line(self) -> str:
        verb = "SKIPPED locally" if self.skipped else "ran"
        return (f"F0 diff-gated marker '{self.marker}' ({', '.join(self.units)}): {verb} - "
                f"{self.reason}")

    def as_dict(self) -> dict[str, Any]:
        return {"marker": self.marker, "units": list(self.units), "skipped": self.skipped,
                "reason": self.reason, "merge_base": self.base}


def _globs(value: object, label: str, *, allow_empty: bool = False) -> tuple[str, ...]:
    if (not isinstance(value, list) or (not value and not allow_empty)
            or not all(isinstance(v, str) and v.strip() for v in value)):
        raise GateConfigError(f"{label} must be a {'' if allow_empty else 'non-empty '}"
                              f"list of non-empty strings, got {value!r}")
    out = tuple(v.strip().replace("\\", "/") for v in value)
    for glob in out:
        if glob.startswith("/") or re.match(r"^[A-Za-z]:", glob) or ".." in glob.split("/"):
            raise GateConfigError(f"{label}: {glob!r} must be repo-relative (no absolute "
                                  f"path, no '..').")
    return out


def parse_gates(raw: object, unit_ids) -> tuple[Gate, ...]:
    """Validate the whole block before a single subprocess starts."""
    if raw is None:
        return ()
    if not isinstance(raw, dict):
        raise GateConfigError("'suite.diff_gated_markers' must be a JSON object {marker: {...}}.")
    known = set(unit_ids)
    gates: list[Gate] = []
    for marker, entry in raw.items():
        if marker == "_comment":
            continue
        label = f"suite.diff_gated_markers[{marker!r}]"
        if not _MARKER_RE.fullmatch(marker) or marker in _MARK_EXPR_WORDS:
            raise GateConfigError(f"{label}: a marker must be a Python identifier that is "
                                  f"not a pytest -m keyword {sorted(_MARK_EXPR_WORDS)}.")
        if not isinstance(entry, dict):
            raise GateConfigError(f"{label} must be a JSON object.")
        unknown = sorted(set(entry) - _ENTRY_KEYS)
        if unknown:
            raise GateConfigError(f"{label}: unknown key(s) {unknown}; allowed: "
                                  f"{sorted(_ENTRY_KEYS)}")
        units = entry.get("units")
        if (not isinstance(units, list) or not units
                or not all(isinstance(u, str) for u in units)):
            raise GateConfigError(f"{label}.units must be a non-empty list of unit ids.")
        stray = sorted(set(units) - known)
        if stray:
            raise GateConfigError(f"{label}.units names unknown unit(s) {stray} (a typo would "
                                  f"silently gate nothing). Discovered units: {sorted(known)}")
        gates.append(Gate(marker, tuple(units),
                          _globs(entry.get("trigger_paths"), f"{label}.trigger_paths")
                          + _config_triggers(),
                          _globs(entry.get("mark_files", []), f"{label}.mark_files",
                                 allow_empty=True)))
    return tuple(gates)


def decide(gates, changed: frozenset[str] | None, why_unknown: str = "",
           base: str | None = None) -> list[GateDecision]:
    out = []
    for gate in gates:
        if changed is None:
            out.append(GateDecision(gate.marker, gate.units, False,
                                    f"changed files unknown ({why_unknown}) - fail safe, "
                                    f"running everything"))
            continue
        hit = first_match(changed, gate.trigger_paths)
        if hit:
            out.append(GateDecision(gate.marker, gate.units, False,
                                    f"changed file {hit[0]} matches trigger '{hit[1]}'", base))
        else:
            out.append(GateDecision(
                gate.marker, gate.units, True,
                f"none of {len(changed)} changed file(s) since merge base "
                f"{(base or '?')[:12]} matches its {len(gate.trigger_paths)} trigger path(s); "
                f"CI still runs these tests", base))
    return out


def _addopts_sources(project_root: Path, unit) -> list[str]:
    """Every ``addopts`` pytest would read for this unit, plus ``PYTEST_ADDOPTS``."""
    cwd = Path(project_root) / unit.cwd
    found = [os.environ.get("PYTEST_ADDOPTS", "")]
    try:
        opts = (tomllib.loads((cwd / "pyproject.toml").read_text(encoding="utf-8"))
                .get("tool", {}).get("pytest", {}).get("ini_options", {}).get("addopts", ""))
        found.append(opts if isinstance(opts, str) else " ".join(map(str, opts)))
    except (OSError, tomllib.TOMLDecodeError):
        pass
    for name, section in (("pytest.ini", "pytest"), ("tox.ini", "pytest"),
                          ("setup.cfg", "tool:pytest")):
        ini = configparser.ConfigParser(interpolation=None)
        try:
            ini.read(cwd / name, encoding="utf-8")
            found.append(ini.get(section, "addopts", fallback=""))
        except configparser.Error:
            found.append("-m <unreadable config>")  # cannot prove it is absent: refuse
    return found


def _addopts_selects(project_root: Path, unit) -> bool:
    """True when pytest would already receive ``-m`` from config or env (a CLI ``-m``
    would silently REPLACE it - pytest keeps the last one). ``-mEXPR`` counts: pytest
    parses ``-maxfail=2`` as ``-m axfail=2`` too."""
    return any(t.startswith("-m") for opts in _addopts_sources(project_root, unit)
               for t in opts.split())


def compose_markers(markers: tuple[str, ...], marker: str) -> tuple[str, ...]:
    """Add ``not <marker>`` to the unit's ``-m`` expression, never replacing it. The LAST
    ``-m`` is the one pytest honours, so that is the one composed."""
    out = list(markers)
    if "-m" in out:
        i = len(out) - 1 - out[::-1].index("-m")
        if i + 1 >= len(out):
            raise GateConfigError(f"a unit's '-m' has no expression: {markers!r}")
        out[i + 1] = f"({out[i + 1]}) and not {marker}"
    else:
        out += ["-m", f"not {marker}"]
    return tuple(out)


def apply_gates(units, gates, decisions, project_root: Path):
    """Bake the skip decisions into the units (``markers`` + ``gate_payload``)."""
    by_marker = {g.marker: g for g in gates}
    out = []
    for unit in units:
        marks: dict[str, list[str]] = {}
        markers = unit.markers
        for d in decisions:
            if not d.skipped or unit.id not in d.units:
                continue
            if "-m" not in markers and _addopts_selects(project_root, unit):
                raise GateConfigError(
                    f"unit {unit.id!r} sets '-m' in its pytest addopts; a gated '-m' would "
                    f"replace it. Restate it in the runner first.")
            markers = compose_markers(markers, d.marker)
            files = sorted({f for g in by_marker[d.marker].mark_files
                            for f in expand(project_root, g)})
            if files:
                marks[d.marker] = files
        payload = json.dumps(marks, sort_keys=True) if marks else ""
        out.append(replace(unit, markers=markers, gate_payload=payload)
                   if markers != unit.markers or payload else unit)
    return out


def gate_env_vars(unit, project_root: Path) -> dict[str, str]:
    """The two variables a gated unit needs: the marker map and the plugin's directory."""
    if not getattr(unit, "gate_payload", ""):
        return {}
    return {MARKS_ENV: json.dumps({"root": str(Path(project_root).resolve()),
                                   "marks": json.loads(unit.gate_payload)}),
            "PYTHONPATH": str(PLUGIN_DIR)}


def apply_env(env: dict[str, str], unit, project_root: Path) -> None:
    """Merge into a subprocess env; PYTHONPATH is PREPENDED, never replaced."""
    for key, value in gate_env_vars(unit, project_root).items():
        prior = env.get(key, "") if key == "PYTHONPATH" else ""
        env[key] = value + (os.pathsep + prior if prior else "")


def manifest_extra(decisions) -> dict[str, Any]:
    """The run manifest's record of what was deselected and why (empty when ungated)."""
    return {"diff_gated_markers": [d.as_dict() for d in decisions]} if decisions else {}


def plugin_args(unit) -> list[str]:
    return ["-p", PLUGIN_MODULE] if getattr(unit, "gate_payload", "") else []


def resolve(units, gates, project_root: Path, runner: Callable[..., Any] = subprocess.run,
            say: Callable[[str], None] | None = None):
    """One call per F0 invocation: compute, decide, apply, announce. No gates -> no git."""
    if not gates:
        return list(units), []
    changed, why, base = changed_paths(project_root, runner=runner)
    decisions = decide(gates, changed, why, base)
    for d in decisions:
        if say is not None:
            say(d.line())
    sys.stdout.flush()  # seen at the start even when stdout is a file, not at exit
    return apply_gates(units, gates, decisions, project_root), decisions
