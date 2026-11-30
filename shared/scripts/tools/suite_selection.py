#!/usr/bin/env python3
"""F0 suite runner - diff-driven unit selection (iterate-2026-11-30-f0-diff-selection).

Operator principle (2026-11-29): tests run when they make sense for the change; CI is the
full net and runs every test on every PR, so local F0 must not double-test blindly. Once
per F0 invocation the merge-base diff (``suite_gating_paths.changed_paths``: committed,
staged, unstaged, deleted, both sides of a rename, untracked) decides which test units
(roots) can be affected; the others are SKIPPED locally, printed with the reason, and
recorded as skipped (never as passed) in the retained run manifest and the staged
evidence. The rules, applied per changed file, are read from ``suite.selection`` in
``shipwright_test_config.json`` (the one source of truth):

1. a ``run_all_paths`` match (repo-wide test inputs), the test config itself or a file of
   the selector -> EVERY unit;
2. a file inside a unit's own tree (``plugins/<p>/**``, a shared test root,
   ``integration-tests/**``) -> that unit; ``plugins/<p>/**`` without a unit -> every unit;
3. ``plugins/<p>/**`` -> also ``plugin_dependents``; ``shared/**`` outside the test roots
   -> also ``shared_units``;
4. every unit that names the file, directly or through the shared code that names it
   (``suite_selection_refs``) - this is how a shared change reaches the plugins that use it;
5. a file no rule claims -> ``unclaimed_units`` (repo-wide guards live there);
6. per run: every unit holding a test tagged with one of the run's frozen acceptance
   criteria (``suite_selection_ac``) - the F11 layer gate needs those tests executed.

Fail open: no ``origin/main``, no merge base, any git or read failure, a malformed rule
-> every unit runs, and the reason is printed. ``SHIPWRIGHT_F0_FULL=1`` (or
``run_test_suite.py --full``) forces the full run, diff-gated markers included.

ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import os
import subprocess  # nosec B404 - fixed argv, shell=False
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from scripts.tools.suite_units import SHARED_TEST_DIRS, INTEGRATION_DIR, SuiteConfigError, _sp
from scripts.tools.suite_gating_paths import changed_paths, first_match
from scripts.tools.suite_selection_refs import names_of
from scripts.tools.suite_selection_ac import ac_units

ENV_FULL = "SHIPWRIGHT_F0_FULL"
_KEYS = {"run_all_paths", "plugin_dependents", "plugin_doc_units", "shared_units",
         "unclaimed_units", "inert_paths", "_comment"}
#: The selector judges itself: a change to any of these runs everything.
SELF_PATHS = ("shared/scripts/tools/suite_selection.py",
              "shared/scripts/tools/suite_selection_refs.py",
              "shared/scripts/tools/suite_selection_ac.py",
              "shared/scripts/tools/suite_gating_paths.py",
              "shared/scripts/tools/suite_gating.py",
              "shared/scripts/tools/suite_worktree_diff.py",
              "shared/scripts/tools/suite_units.py",
              "shared/scripts/tools/run_test_suite.py")


#: Code trees whose files are followed through their importers (``scripts/`` = the
#: repo's top-level tools: verify_local.py, run_full_suite_evidence.py, ...).
CODE_PREFIXES = ("shared/", "scripts/")


class SelectionConfigError(SuiteConfigError, ValueError):
    """``suite.selection`` is malformed (F0 exit 2)."""


@dataclass(frozen=True)
class SelectionRules:
    run_all_paths: tuple[str, ...]
    plugin_dependents: tuple[str, ...]
    shared_units: tuple[str, ...]
    unclaimed_units: tuple[str, ...]
    inert_paths: tuple[str, ...] = ()  # per-run artifacts: no "claimed by nobody" fan-out
    plugin_doc_units: tuple[str, ...] = ()  # a plugin's non-Python file (prompts, hooks.json)


@dataclass
class Selection:
    """What one F0 invocation runs, and why it skips the rest."""

    full: bool
    reason: str                                   # why everything runs (full) / summary
    selected: dict[str, str] = field(default_factory=dict)  # unit -> first reason
    skipped: dict[str, str] = field(default_factory=dict)   # unit -> why skipped
    base: str | None = None

    def lines(self) -> list[str]:
        if self.full:
            return [f"F0 unit selection: running EVERY unit - {self.reason}"]
        out = [f"F0 unit selection: {len(self.selected)} unit(s) run, {len(self.skipped)} "
               f"SKIPPED locally (merge base {(self.base or '?')[:12]}; CI still runs "
               f"every unit; {ENV_FULL}=1 forces all)"]
        out += [f"  run  {u}: {why}" for u, why in sorted(self.selected.items())]
        out += [f"  SKIP {u}: {why}" for u, why in sorted(self.skipped.items())]
        return out

    def as_dict(self) -> dict[str, Any]:
        return {"full": self.full, "reason": self.reason, "merge_base": self.base,
                "selected": dict(sorted(self.selected.items())),
                "skipped": dict(sorted(self.skipped.items()))}


def _ids(value: object, label: str, known: set[str]) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise SelectionConfigError(f"{label} must be a list of unit ids, got {value!r}")
    stray = sorted(set(value) - known)
    if stray:
        raise SelectionConfigError(f"{label} names unknown unit(s) {stray}. "
                                   f"Discovered units: {sorted(known)}")
    return tuple(value)


def parse_rules(raw: object, unit_ids) -> SelectionRules | None:
    """None = no ``suite.selection`` block: F0 runs every unit, as before."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise SelectionConfigError("'suite.selection' must be a JSON object.")
    unknown = sorted(set(raw) - _KEYS)
    if unknown:
        raise SelectionConfigError(f"suite.selection: unknown key(s) {unknown}; allowed: "
                                   f"{sorted(_KEYS)}")
    globs = raw.get("run_all_paths", [])
    if not isinstance(globs, list) or not all(isinstance(g, str) and g.strip() for g in globs):
        raise SelectionConfigError("suite.selection.run_all_paths must be a list of globs.")
    inert = raw.get("inert_paths", [])
    if not isinstance(inert, list) or not all(isinstance(g, str) and g.strip() for g in inert):
        raise SelectionConfigError("suite.selection.inert_paths must be a list of globs.")
    known = set(unit_ids)
    return SelectionRules(
        tuple(g.strip() for g in globs) + tuple(_sp.known_rels("test_config")) + SELF_PATHS,
        *(_ids(raw.get(k, []), f"suite.selection.{k}", known)
          for k in ("plugin_dependents", "shared_units", "unclaimed_units")),
        tuple(g.strip() for g in inert),
        _ids(raw.get("plugin_doc_units", []), "suite.selection.plugin_doc_units", known))


def _unit_dirs(units) -> dict[str, str]:
    return {u.id: (u.cwd if u.cwd not in ("", ".") else u.target) for u in units}


def select(units, rules: SelectionRules, changed: frozenset[str], index) -> dict[str, str]:
    """unit -> first reason it must run; the unit list is complete when every unit runs."""
    all_ids = [u.id for u in units]
    dirs = _unit_dirs(units)
    ordered = sorted(dirs.items(), key=lambda kv: -len(kv[1]))
    test_dirs = (*SHARED_TEST_DIRS, INTEGRATION_DIR)
    chosen: dict[str, str] = {}

    def _add(ids, why: str) -> bool:
        for uid in ids:
            chosen.setdefault(uid, why)
        return bool(ids)

    for rel in sorted(changed):
        hit = first_match([rel], rules.run_all_paths)
        if hit:
            return {u: f"{rel} matches run-all path '{hit[1]}'" for u in all_ids}
        parts = rel.split("/")
        plugin = parts[1] if parts[0] == "plugins" and len(parts) > 2 else None
        owner = next((u for u, d in ordered if rel.startswith(d + "/")), None)
        if plugin and owner is None:
            return {u: f"{rel} is in plugin {plugin}, which has no test unit" for u in all_ids}
        claimed = _add([owner] if owner else [], f"{rel} is in its tree")
        if plugin:
            claimed |= _add(rules.plugin_dependents, f"plugin file {rel} changed")
            claimed |= _add(sorted(index.walkers(PurePosixPath(rel).suffix) - {owner}),
                            f"walks plugins/** files like {rel}")
            if not rel.endswith(".py"):  # repo-wide guards walk plugins/** without naming it
                claimed |= _add(rules.plugin_doc_units, f"plugin prompt/config {rel} changed")
        elif rel.startswith("shared/") and not any(rel.startswith(t + "/") for t in test_dirs):
            claimed |= _add(rules.shared_units, f"shared file {rel} changed")
        # Code is followed through the shared code that imports it; a document or an
        # artifact only reaches the units that name it (a reader's importers do not read it).
        code = rel.endswith(".py") and (plugin is not None or rel.startswith(CODE_PREFIXES))
        own = names_of(rel)
        names = index.closure(rel) if code else own
        # The plugin companion guards the file's OWN generic name (SKILL.md); a name
        # reached through shared code is a shared module's and needs none.
        users = (index.referencing_units(own, plugin)
                 | index.referencing_units(names - own)) - {owner}
        claimed |= _add(sorted(users), f"names {rel} (directly or via shared code)")
        if not code and index.named_by_shared(names):  # the reader's tests are shared
            claimed |= _add(rules.shared_units, f"shared code reads {rel}")
        if not claimed and not first_match([rel], rules.inert_paths):
            _add(rules.unclaimed_units, f"{rel} is claimed by no unit")
    return chosen


def resolve_selection(units, rules: SelectionRules | None, project_root: Path,
                      changed: frozenset[str] | None, why_unknown: str = "",
                      base: str | None = None, *, env: dict | None = None,
                      index_fn: Callable[..., Any] | None = None,
                      allow_empty: bool = False, run_id: str | None = None) -> Selection:
    """Never raises: any doubt is a full run with the reason. ``run_id``: the units
    holding tests of that iterate's frozen acceptance criteria run too (rule 6)."""
    ids = [u.id for u in units]
    env = os.environ if env is None else env

    def _full(reason: str) -> Selection:
        return Selection(True, reason, {u: reason for u in ids}, {}, base)
    if env.get(ENV_FULL) == "1":
        return _full(f"{ENV_FULL}=1 forces the full run")
    if rules is None:
        return _full("no suite.selection rules configured")
    if changed is None:
        return _full(f"changed files unknown ({why_unknown}) - fail safe")
    if not changed:  # a suite that runs nothing must never report GREEN
        return _full("no changed file since the merge base - nothing to select by")
    try:
        if index_fn is None:
            from scripts.tools.suite_selection_refs import build_index as index_fn
        index = index_fn(project_root, _unit_dirs(units), CODE_PREFIXES,
                         (*SHARED_TEST_DIRS, INTEGRATION_DIR))
        chosen = select(units, rules, changed, index)
        by_ac = ac_units(project_root, run_id, index)  # rule 6: added AFTER the fallback
    except Exception as exc:  # noqa: BLE001 - a selector bug must widen, never crash F0
        return _full(f"selection failed ({type(exc).__name__}: {exc}) - fail safe")
    if not chosen and allow_empty and not by_ac:  # the resume: "no unit reached" is an answer
        return Selection(False, "no unit reached", {}, {u: "not reached" for u in ids}, base)
    if not chosen and not allow_empty:  # only per-run artifacts: never an empty GREEN suite
        chosen = {u: f"only per-run artifacts changed ({len(changed)} file(s)) - the "
                     f"unclaimed-file units still run" for u in rules.unclaimed_units}
        if not chosen:  # decided by the diff alone: rule 6 never narrows this full run
            return _full("the change selects no unit - nothing to select by")
    for uid, why in by_ac.items():
        chosen.setdefault(uid, why)
    if len(chosen) == len(ids):
        return Selection(True, f"the change reaches every unit ({len(changed)} changed "
                               f"file(s))", chosen, {}, base)
    skipped = {u: f"none of {len(changed)} changed file(s) is in its tree, a rule's "
                  f"scope, or named by it" for u in ids if u not in chosen}
    return Selection(False, "selected", chosen, skipped, base)


def manifest_extra(selection: Selection | None) -> dict[str, Any]:
    """The retained run manifest's record of the selection (consumed by
    ``stage_f0_evidence``: a run that skipped units is never staged as a full run)."""
    return {"unit_selection": selection.as_dict()} if selection is not None else {}


#: Without a ``suite.selection`` block the resume still has to know which units a fix
#: reached: the same algorithm with no extra fan-out (own tree + whoever names the file).
DEFAULT_RULES = SelectionRules(tuple(_sp.known_rels("test_config")) + SELF_PATHS, (), (), ())


def affected_units(units, rules: SelectionRules | None, project_root: Path,
                   changed, **kwargs) -> dict[str, str]:
    """unit -> why its inputs changed, for ``changed`` (the resume's own file list).
    Any doubt answers 'every unit' (``resolve_selection`` fails open)."""
    if not changed:
        return {}
    rules = replace(rules, inert_paths=()) if rules is not None else None
    return resolve_selection(units, rules or DEFAULT_RULES, project_root,
                             frozenset(changed), env={}, allow_empty=True,
                             **kwargs).selected


def select_units(project_root: Path, config, *, run_id: str | None = None,
                 say: Callable[[str], None] | None = None):
    """Discover + ``resolve``: (every unit, units to run, gate decisions, selection).
    F0 calls it BEFORE its CPU lease, so the grant can follow the selection."""
    from scripts.tools.suite_units import discover_units
    units = discover_units(project_root)
    if not units:  # a suite that runs nothing must never report GREEN
        raise SuiteConfigError(
            f"no test units discovered under {project_root} - check --project-root.")
    return (units, *resolve(units, config, project_root, say=say, run_id=run_id))


def resolve(units, config, project_root: Path, *, say: Callable[[str], None] | None = None,
            runner: Callable[..., Any] = subprocess.run, run_id: str | None = None):
    """One call per F0 invocation: ONE merge-base diff feeds both the unit selection and
    the diff-gated markers (``suite_gating``). Returns (units to run, gate decisions,
    selection). No rules and no gates -> no git at all. ``run_id`` names the iterate
    whose frozen acceptance criteria pull in their tests' units (``suite_selection_ac``)."""
    from scripts.tools import suite_gating as gating  # lazy: suite_gating imports suite_units
    root = Path(project_root)
    full = os.environ.get(ENV_FULL) == "1"
    changed, why, base = None, "", None
    if not full and (config.gates or config.selection is not None):
        changed, why, base = changed_paths(root, runner=runner)
    if full:
        decisions = [gating.GateDecision(g.marker, g.units, False,
                                         f"{ENV_FULL}=1 forces the full run")
                     for g in config.gates]
    else:
        decisions = gating.decide(config.gates, changed, why, base)
    selection = resolve_selection(units, config.selection, root, changed, why, base,
                                  run_id=run_id)
    for line in [d.line() for d in decisions] + selection.lines():
        if say is not None:
            say(line)
    import sys
    sys.stdout.flush()  # seen at the start even when stdout is a file, not at exit
    run = [u for u in units if u.id in selection.selected]
    return gating.apply_gates(run, config.gates, decisions, root), decisions, selection
