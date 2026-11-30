"""Adopt's writers land under ``.shipwright/`` - never a legacy top-level dir.

Moved here from ``shared/tests/test_setup_writes_canonical.py`` (trg-c6eec31c):
from a shared/tests session these could not import adopt's ``lib`` package
(one test root per pytest process, ADR-044), so they never ran in CI. In the
adopt root ``lib`` IS adopt's, and they run in its normal leg.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib.artifact_writer import write_agent_docs, write_spec
from lib.config_writer import write_project_config


def _assert_no_legacy_planning(project_root: Path) -> None:
    legacy = project_root / "planning"  # artifact-path-canon: legacy
    assert not legacy.exists(), (
        f"Legacy `planning/` directory was created at {legacy}. "  # artifact-path-canon: legacy
        f"Migration violation: writer is still using the pre-migration path."
    )


@pytest.mark.covers("FR-01.13")
def test_adopt_artifact_writer_writes_under_dot_shipwright(tmp_path: Path) -> None:
    paths = write_spec(
        tmp_path,
        project_name="contract-test",
        split_name="01-adopted",
        product_description="Sample project for migration safety net.",
        features=[
            {"id": "FR-01.01", "name": "auth", "priority": "Must"},
        ],
        qr_items=["NFR-01: 99% uptime"],
        constraints=["Python 3.11+"],
    )

    _assert_no_legacy_planning(tmp_path)
    # write_spec returns [spec, requirements summary] (spec first) since the
    # summary is written in the same pass; both must sit under .shipwright/.
    spec_path = paths[0]
    assert spec_path == tmp_path / ".shipwright" / "planning" / "01-adopted" / "spec.md"
    assert spec_path.is_file()
    canonical = tmp_path / ".shipwright"
    for p in paths:
        assert canonical in p.parents and p.is_file(), f"written outside .shipwright/: {p}"


@pytest.mark.covers("FR-01.13")
def test_adopt_config_writer_emits_canonical_planning_dir(tmp_path: Path) -> None:
    config_path = write_project_config(
        tmp_path,
        scope="full_app",
        profile="custom",
        split_name="01-adopted",
        fr_count=3,
        qr_count=2,
    )
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["planning_dir"] == ".shipwright/planning", (
        f"Adopt config_writer must emit `.shipwright/planning` as planning_dir; "
        f"got {config['planning_dir']!r}"
    )


@pytest.mark.covers("FR-01.13")
def test_adopt_write_agent_docs_writes_under_dot_shipwright(tmp_path: Path) -> None:
    """write_agent_docs writes only under .shipwright/agent_docs/ - no legacy
    top-level dir, no double prefix (.shipwright/.shipwright or agent_docs/agent_docs)."""
    paths = write_agent_docs(
        tmp_path,
        project_name="canon-test", profile="vite-hono", scope="full_app",
        stack={"runtime": {}, "frontend": {}, "backend": {}, "database": {}, "auth": {}},
        layers=[], loc_by_layer={},
        architecture_diagram="```\n(diag)\n```",
        data_flow_description="flow",
        conventions={"linter": "eslint", "formatter": "prettier"},
        conventions_prose="conventions prose",
        features_count=0, commits_total=0, contributors_total=0,
        nested_excluded=[], commit_sha=None, retroactive_adrs=[],
    )

    canonical = tmp_path / ".shipwright" / "agent_docs"
    assert canonical.is_dir(), (
        f"Canonical `.shipwright/agent_docs/` was NOT created under {tmp_path}."
    )
    for fname in ("architecture.md", "conventions.md", "decision_log.md", "build_dashboard.md"):
        assert (canonical / fname).is_file(), f"missing canonical {fname}"
    assert not (tmp_path / "agent_docs").exists(), (
        "Legacy top-level `agent_docs/` directory was created"
    )
    assert not (tmp_path / ".shipwright" / ".shipwright").exists(), (
        "Double `.shipwright/.shipwright/` prefix detected"
    )
    assert not (canonical / "agent_docs").exists(), (
        "Double `agent_docs/agent_docs/` suffix detected"
    )
    assert paths, "write_agent_docs reported no written path"
    # Agent docs land under .shipwright/agent_docs/; the adoption ADR it also
    # seeds lands under .shipwright/planning/adr/. Nothing escapes .shipwright/.
    adr_dir = tmp_path / ".shipwright" / "planning" / "adr"
    for p in paths:
        assert canonical in p.parents or adr_dir in p.parents, (
            f"write_agent_docs returned a path outside agent_docs/ and planning/adr/: {p}"  # artifact-path-canon: legacy
        )
