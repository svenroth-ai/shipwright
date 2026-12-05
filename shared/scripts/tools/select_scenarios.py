#!/usr/bin/env python3
"""Which key scenarios can this change reach, within 2 scenarios and 5 minutes (intent-pyramid U8a).

Reads the ``pytest.mark.scenario("SCN-xx")`` bindings of the tests, the changed files (merge-base diff of the
working tree against ``--base-ref``) and ``shared/config/scenario_selection.json`` (limits, measured minutes,
the scenarios that are deliberately unbound), and prints the selection. The decision lives in
``scenario_select`` (pure), the reach in ``scenario_reach``, the marks in ``scenario_index``.

    select_scenarios.py [--project-root DIR] [--base-ref origin/main] [--frs FR-01.10,FR-01.11] [--json]
    select_scenarios.py --check [--json]     # the bindings, the intent and the config agree

``--json`` prints one object (schema in ``scenario_select.select``); each ``selected[].runs[]`` is one
pytest invocation (``root`` + ``args``) because the repo allows one test root per pytest process.
Nothing here runs a test: wiring the selection into F0 is a later unit.

Exit codes: ``0`` a selection was made (possibly empty: nothing reaches a scenario) or ``--check`` is clean
- ``2`` bad usage or an unreadable/invalid config or intent - ``3`` the changed files cannot be worked out
(no merge base, git failure): the selection is EMPTY and says why, because a guess would pick scenarios by
chance - ``5`` ``--check`` found a problem.
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import argparse
import json
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
for _p in (str(_SCRIPTS), str(_SCRIPTS.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib.intent_parser import read_intent  # noqa: E402
from scripts.tools.scenario_index import bind  # noqa: E402
from scripts.tools.scenario_reach import FR_ID, build_graph  # noqa: E402
from scripts.tools.scenario_select import Limits, select  # noqa: E402
from scripts.tools.suite_gating_paths import changed_paths  # noqa: E402

CONFIG = _SCRIPTS.parent / "config" / "scenario_selection.json"
EXIT_OK, EXIT_USAGE, EXIT_NO_DIFF, EXIT_CHECK = 0, 2, 3, 5


class ConfigError(ValueError):
    """The config or the intent file cannot be used (exit 2)."""


def load_config(path: Path) -> tuple[Limits, dict[str, str]]:
    """``(limits, unbound reasons)``; ``ConfigError`` names the first thing wrong."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    try:
        limits = Limits(int(raw["max_scenarios"]), float(raw["budget_minutes"]), int(raw["max_hops"]),
                        float(raw["default_minutes"]), frozenset(raw["ignore_names"]),
                        {k: float(v) for k, v in raw["minutes"].items()},
                        tuple(str(p) for p in raw.get("ignore_paths", ())))
        unbound = {str(k): str(v) for k, v in raw["unbound"].items()}
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise ConfigError(f"{path} is malformed ({type(exc).__name__}: {exc})") from exc
    if limits.max_scenarios < 1 or limits.budget_minutes <= 0 or limits.default_minutes <= 0:
        raise ConfigError(f"{path}: max_scenarios, budget_minutes and default_minutes must be positive")
    if any(v <= 0 for v in limits.minutes.values()):
        raise ConfigError(f"{path}: every measured 'minutes' value must be positive")
    return limits, unbound


def unmeasured(bound: dict, limits: Limits) -> list[str]:
    """Bound scenarios with no measured minutes: a selection or a history built on the default would mislead."""
    return sorted(set(bound) - set(limits.minutes))


def tracked_files(root: Path) -> list[str]:
    proc = subprocess.run(  # nosec B603 - fixed argv, shell=False
        ["git", "-C", str(root), "ls-files", "-co", "--exclude-standard", "-z"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", shell=False, timeout=120)
    if proc.returncode != 0:
        raise ConfigError(f"git ls-files failed in {root}")
    return [p.replace("\\", "/") for p in proc.stdout.split("\0") if p]


def intent_scenarios(root: Path) -> list[str]:
    try:
        doc = read_intent(root)
    except ValueError as exc:
        raise ConfigError(f"intent.md does not parse: {exc}") from exc
    if doc is None:
        raise ConfigError("no .shipwright/planning/intent.md: there are no scenarios to bind")
    return [s["id"] for s in doc["scenarios"]]


def check(bound: dict, broken: dict, scenarios: list[str], limits: Limits, unbound: dict[str, str]) -> list[str]:
    """Every disagreement between the marks, the intent and the config, one sentence each."""
    problems = [f"{rel}: {msg}" for rel, msgs in sorted(broken.items()) for msg in msgs]
    problems += [f"{scn} is bound in a test but is not a scenario of intent.md" for scn in sorted(set(bound) - set(scenarios))]
    for scn in scenarios:
        if scn in bound and scn in unbound:
            problems.append(f"{scn} is bound AND listed as unbound in the config: drop the unbound entry")
        elif scn not in bound and not unbound.get(scn, "").strip():
            problems.append(f"{scn} has no bound test and no reason in the config's 'unbound' list")
    problems += [f"config 'unbound' names {scn}, which is not a scenario of intent.md" for scn in sorted(set(unbound) - set(scenarios))]
    problems += [f"{scn} is bound but the config has no measured 'minutes' for it" for scn in unmeasured(bound, limits)]
    problems += [f"{scn} needs {m} min, more than the {limits.budget_minutes} min budget: it can never be selected"
                 for scn, m in sorted(limits.minutes.items()) if m > limits.budget_minutes]
    problems += [f"config 'minutes' names {scn}, which has no bound test" for scn in sorted(set(limits.minutes) - set(bound))]
    return problems


def _args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--frs", default="", help="comma-separated FR ids of the change (ranks by FR overlap)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    return ap.parse_args()


def main() -> int:
    args = _args()
    root = Path(args.project_root).resolve()
    try:
        limits, unbound = load_config(Path(args.config))
        files = tracked_files(root)
        bound, broken = bind(root, [f for f in files if f.endswith(".py")])
        scenarios = intent_scenarios(root)
    except ConfigError as exc:
        print(f"select_scenarios: {exc}", file=sys.stderr)
        return EXIT_USAGE
    if args.check:
        problems = check(bound, broken, scenarios, limits, unbound)
        out = {"ok": not problems, "problems": problems, "bound": sorted(bound), "unbound": sorted(unbound)}
        print(json.dumps(out, indent=2) if args.json else "\n".join(problems or ["scenario bindings consistent"]))
        return EXIT_CHECK if problems else EXIT_OK
    changed, why, base = changed_paths(root, args.base_ref)
    if changed is None:
        out = {"schema": 1, "error": f"changed files unknown: {why}", "selected": [], "reached": [], "dropped": []}
        print(json.dumps(out, indent=2) if args.json else out["error"])
        return EXIT_NO_DIFF
    frs = frozenset(f for f in (x.strip() for x in args.frs.split(",")) if FR_ID.fullmatch(f or ""))
    result = select(sorted(changed), bound, build_graph(root, files), limits, frs,
                    {s: unbound[s] for s in scenarios if s in unbound})
    result["merge_base"] = base
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{result['changed_files']} changed file(s); reached {len(result['reached'])} scenario(s); "
              f"selected {', '.join(s['scenario'] for s in result['selected']) or 'none'} "
              f"({result['minutes_total']} min of {limits.budget_minutes})")
        for d in result["dropped"]:
            print(f"  dropped {d['scenario']}: {d['reason']}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
