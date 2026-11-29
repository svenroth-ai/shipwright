"""CI test groups, guard side: the CI-gate guard counts mapped roots only when ci.yml runs the
groups, and combine_coverage folds the matrix's coverage labels correctly.

iterate-2026-11-29-ci-parallel-groups (FR-01.17/AC08).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.lib import ci_groups as cg  # noqa: E402



def _cfg() -> dict:
    return {"groups": {"g": {"roots": ["a/tests"]}}}


@pytest.mark.parametrize("label, plugin", [
    ("shipwright-x.shard-2-of-3", "shipwright-x"), ("shipwright-x", "shipwright-x"),
    ("shared-tests.shard-1-of-3", None), ("integration-tests", None), ("shared-scripts-tests", None),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_combine_remaps_plugin_shards_and_leaves_other_labels_repo_relative(tmp_path, label, plugin):
    import scripts.tools.combine_coverage as combine

    (tmp_path / "plugins" / "shipwright-x" / "scripts").mkdir(parents=True)
    assert combine.resolve_plugin_label(label, tmp_path) == plugin


@pytest.mark.parametrize("workflow, run, covered", [
    ("ci.yml", "uv run --with pytest shared/scripts/tools/ci_test_groups.py run --group g", True),
    ("ci.yml", "# uv run shared/scripts/tools/ci_test_groups.py run --group g\necho off", False),
    ("other.yml", "uv run shared/scripts/tools/ci_test_groups.py run --group g", False),
    ("ci.yml", "uv run shared/scripts/tools/ci_test_groups.py matrix", False),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_the_gate_guard_counts_mapped_roots_only_when_ci_yml_runs_the_groups(tmp_path, workflow, run, covered):
    import scripts.tools.check_ci_gate_coverage as guard
    from scripts.lib.ci_gate_scan import Step

    (tmp_path / "shipwright_test_config.json").write_text(
        json.dumps({"suite": {"ci_groups": _cfg()}}), encoding="utf-8")
    steps = [Step(workflow, "j", "Run", run, "", False)]
    roots = cg.mapped_roots_if_run(tmp_path, steps)
    assert roots == (["a/tests"] if covered else [])
    assert guard.check_test_dir_coverage(["a/tests/sub"], steps, roots) == ([] if covered else ["a/tests/sub"])
