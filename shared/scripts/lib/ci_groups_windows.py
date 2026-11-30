"""The Windows half of the CI test-group map: `suite.ci_groups.windows` (pure; stdlib + siblings).

`.github/workflows/windows-tests.yml` runs the shared test roots on a real Windows runner, the only place their
Windows-only tests run. It used to be ONE job looping over the roots (33-38 min, the CI critical path); it is now a
matrix built from this block of the same map ci.yml's matrix comes from, so it finishes in roughly the time of its
longest leg (iterate-2026-11-30-shared-tests-duration). Rules, each a refusal:

* the Windows groups hold exactly the discovered roots under ``shared/`` (the roots whose platform-gated tests
  only run here), each in exactly one Windows group - a new shared root cannot silently skip Windows;
* a Windows group is roots and shards only: no tasks, no scanners (the slow lanes and the replay gate are Linux).

Unlike ci.yml (serial by rule: it is the independent cross-check of F0's parallel runs, `test_ci_stays_SERIAL`),
this job keeps the in-process workers it always used - on a root in the suite's ``xdist`` allowlist, capped at the
runner's cores. ci.yml never runs a Windows leg, so its serial guarantee is untouched.
"""

from __future__ import annotations

import json
from pathlib import Path

from .ci_groups import CiGroups, CiGroupsError, Group, matrix, parse_group
import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parent); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402

#: The roots the Windows job covers: every discovered test root under this prefix.
ROOTS_PREFIX = "shared/"
#: windows-latest (GitHub-hosted, standard) has 4 vCPUs.
RUNNER_CORES = 4
_KEYS = {"groups", "_comment"}


def _suite(project_root: Path) -> dict:
    config = _sp.path("test_config", project_root)
    try:
        raw = json.loads(Path(config).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CiGroupsError(f"cannot read {config}: {exc}") from exc
    suite = raw.get("suite") if isinstance(raw, dict) else None
    return suite if isinstance(suite, dict) else {}


def parse(raw: object) -> tuple[Group, ...]:
    """Validate `suite.ci_groups.windows` (structure only; roots are checked by :func:`check_roots`)."""
    if not isinstance(raw, dict):
        raise CiGroupsError("suite.ci_groups.windows must be a JSON object")
    unknown = sorted(set(raw) - _KEYS)
    if unknown:
        raise CiGroupsError(f"unknown key(s) in suite.ci_groups.windows: {unknown}")
    specs = raw.get("groups")
    if not isinstance(specs, dict) or not specs:
        raise CiGroupsError("suite.ci_groups.windows.groups must be a non-empty JSON object")
    groups = tuple(parse_group(gid, spec, f"suite.ci_groups.windows.groups[{gid!r}]") for gid, spec in specs.items())
    for g in groups:
        if g.tasks or g.scanners:
            raise CiGroupsError(f"suite.ci_groups.windows.groups[{g.id!r}]: a Windows group runs roots only "
                                "(no tasks, no scanners)")
    return groups


def load(project_root: Path) -> tuple[Group, ...]:
    groups = _suite(project_root).get("ci_groups", {})
    if not isinstance(groups, dict) or "windows" not in groups:
        raise CiGroupsError("no suite.ci_groups.windows in the test config")
    return parse(groups["windows"])


def check_roots(groups: tuple[Group, ...], roots: list[str]) -> list[str]:
    """Every problem between the Windows groups and the discovered roots; empty = in sync."""
    problems: list[str] = []
    seen: dict[str, str] = {}
    for g in groups:
        for root in g.roots:
            if root in seen:
                problems.append(f"test root {root} is in two Windows groups: {seen[root]} and {g.id}")
            seen[root] = g.id
    wanted = {r for r in roots if r.startswith(ROOTS_PREFIX)}
    for root in sorted(wanted - set(seen)):
        problems.append(f"test root {root} is in no Windows group - add it to suite.ci_groups.windows "
                        "or its Windows-only tests never run")
    for root in sorted(set(seen) - wanted):
        problems.append(f"suite.ci_groups.windows names {root}, which is not a discovered test root under "
                        f"{ROOTS_PREFIX}")
    return problems


def windows_matrix(groups: tuple[Group, ...]) -> list[dict]:
    """One entry per Windows job (the same fan-out over shards as ci.yml's matrix)."""
    return [{k: leg[k] for k in ("group", "shard", "shards", "title")} for leg in matrix(CiGroups(groups))]


def group(groups: tuple[Group, ...], gid: str) -> Group:
    return CiGroups(groups).group(gid)


def workers(project_root: Path, rel_root: str) -> int | None:
    """In-process workers for a root on the Windows runner: its ``suite.xdist`` value capped at the runner's
    cores, or None (serial) for a root outside that allowlist."""
    value = (_suite(project_root).get("xdist") or {}).get(rel_root)
    if isinstance(value, bool) or not isinstance(value, int) or value < 2:
        return None
    return min(value, RUNNER_CORES)
