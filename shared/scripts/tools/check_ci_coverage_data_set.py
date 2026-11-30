#!/usr/bin/env python3
"""Fail closed when a coverage data file did not reach the gather job.

``ci.yml`` measures coverage in every leg of its test-group matrix; each leg's ``.cov-data/``
travels to the gather job ``python-checks`` as an artifact. ``ci_junit_plan.py verify`` proves the JUnit reports
arrived; nothing proved the coverage data did. ``combine_coverage.py`` reports ``ok`` on
whatever arrived and ``Diff coverage (gate)`` is skipped when no ``coverage.xml`` exists, so
a dropped ``.coverage.<name>`` would leave that tier's changed lines ungated while the
required check stays green.

The expected set is derived from the SAME map the CI test matrix runs from -
``suite.ci_groups`` in shipwright_test_config.json, via ``lib.ci_groups.coverage_files`` -
never a hand-maintained list (iterate-2026-11-29-ci-parallel-groups):

* ``.coverage.<plugin>`` for every plugin root whose plugin has ``scripts/`` (a plugin without
  ``scripts/`` runs its tests but is not measured);
* ``.coverage.<root path with / as ->`` for every other root (``shared-tests``,
  ``integration-tests``, ...), all measuring ``shared/``;
* a sharded root contributes one ``.coverage.<label>.shard-K-of-N`` per shard.

It also refuses a plugin label that ``combine_coverage.resolve_plugin_label`` would not map
back onto that plugin's ``scripts/``: such data would be combined as if already repo-relative,
``coverage xml`` would find no sources, and the diff-coverage gate would be skipped green.

Exit 0 = every expected file is present and non-empty. Exit 1 = at least one is missing.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SHARED = Path(__file__).resolve().parents[2]
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripts.lib import ci_groups as cg  # noqa: E402
import combine_coverage as combine  # noqa: E402


def expected_files(project_root: Path) -> list[str]:
    return cg.coverage_files(cg.load(project_root), project_root)


def unresolvable_plugin_labels(project_root: Path) -> list[str]:
    """Plugin-root data files combine_coverage would NOT remap onto plugins/<name>/scripts/."""
    cfg = cg.load(project_root)
    bad = []
    for g in cfg.groups:
        for root in g.roots:
            if not cg.is_plugin_root(root) or cg.cov_source(root, project_root) is None:
                continue
            plugin = root.split("/")[1]
            for name in cg.coverage_files(cg.CiGroups((g,)), project_root):
                label = name[len(".coverage."):]
                if (label == plugin or label.startswith(plugin + ".")) and \
                        combine.resolve_plugin_label(label, project_root) != plugin:
                    bad.append(name)
    return bad


def missing_files(project_root: Path, data_dir: Path) -> list[str]:
    missing = []
    for name in expected_files(project_root):
        path = data_dir / name
        if not path.is_file() or path.stat().st_size == 0:
            missing.append(name)
    return missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-root", default=Path("."), type=Path)
    ap.add_argument("--data-dir", default=None, type=Path, help="default: <project-root>/.cov-data")
    args = ap.parse_args(argv)
    root = args.project_root.resolve()
    data_dir = (args.data_dir or root / ".cov-data").resolve()
    try:
        expected = expected_files(root)
    except cg.CiGroupsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    unresolvable = unresolvable_plugin_labels(root)
    if unresolvable:
        print(f"ERROR: coverage file(s) {unresolvable} would not be remapped onto their plugin's "
              "scripts/ by combine_coverage - the diff-coverage gate would skip them.", file=sys.stderr)
        return 1
    missing = missing_files(root, data_dir)
    if missing:
        print(
            f"ERROR: {len(missing)} of {len(expected)} coverage data file(s) missing or empty in "
            f"{data_dir}: {missing} - a test job's coverage did not reach the gather job, so "
            "those tiers' changed lines would pass the diff-coverage gate unmeasured.",
            file=sys.stderr,
        )
        return 1
    print(f"coverage data set complete: {len(expected)} file(s) in {data_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
