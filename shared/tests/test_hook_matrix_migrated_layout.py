"""Every registered hook survives the migrated layout (root-files campaign R1e-1, BRIEF 14.6, AC1).

The R3 state: a text stub at the root ``shipwright_run_config.json``, every moving file in its new place,
the event log at the root, all committed. Each distinct hook (``hook_matrix.distinct``: the plugins
register the same shared scripts, so ~112 entries become ~37 runs) runs in a fresh copy with
event-shaped input for its matcher, GitHub logged out. It must not block the session in a way it does
not also block the legacy layout, not touch the stub, not recreate a moved file at its root name, not
damage a moved file, not leave temp residue, not raise ``LayoutError`` and not crash. This is a BLOCKER
for creating any stub in R3; the same matrix with an older plugin version's hooks is
``shared/scripts/tools/hook_matrix_probe.py`` (R3's cutover gate, 14.8).

The matrix proves no harm, not that every feature still works in that layout (R1e-2 covers the readers).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(REPO / "shared" / "scripts" / "lib"))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)

import hook_matrix as hm  # noqa: E402
import hook_matrix_fixture as fx  # noqa: E402

PLUGINS = REPO / "plugins"
CASES = hm.distinct(hm.per_tool(hm.enumerate_hooks(PLUGINS)), PLUGINS)


@pytest.fixture(scope="module")
def templates(tmp_path_factory):
    return fx.build_templates(tmp_path_factory.mktemp("hook-matrix-templates"))


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("case", CASES, ids=[c.case_id() for c in CASES])
def test_every_distinct_hook_does_no_harm_in_the_migrated_layout(case, templates, tmp_path):
    assert fx.check_case(case, PLUGINS, templates, tmp_path) == []


@pytest.mark.covers("FR-01.11")
def test_the_hooks_treat_the_migrated_fixture_as_a_shipwright_project(templates, tmp_path):
    """Non-vacuity: if the stub-plus-new-copy state stopped being a project, every hook would return early
    and the matrix would pass trivially. The SessionStart chain must still inject its guidance."""
    (case,) = [c for c in CASES if c.event == "SessionStart" and c.plugin == "shipwright-build"]
    root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "p")
    run = hm.run_hook(case, PLUGINS, root)
    assert run.returncode == 0 and "additionalContext" in run.stdout and "Shipwright" in run.stdout


@pytest.mark.covers("FR-01.11")
def test_discovery_finds_every_command_hook_of_both_runtimes():
    """No manifest entry is lost: the count equals an independent walk, and the codex hooks are in."""
    import json
    raw = 0
    for manifest in [*PLUGINS.glob("*/hooks/hooks.json"), *PLUGINS.glob("*/hooks-codex/hooks.json")]:
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for groups in data.get("hooks", data).values():
            raw += sum(h.get("type") == "command" for g in groups for h in g.get("hooks", []))
    cases = hm.enumerate_hooks(PLUGINS)
    assert len(cases) == raw and any(c.runtime == "codex" for c in cases)
    assert {c.event for c in cases} >= {"SessionStart", "Stop", "SubagentStop", "PreToolUse", "PostToolUse",
                                         "UserPromptSubmit"}
    assert len(CASES) < len(hm.per_tool(cases)) and {(c.event, c.command) for c in cases} == {(c.event, c.command) for c in CASES}


@pytest.mark.covers("FR-01.11")
def test_the_representative_plugin_follows_the_phase_map():
    # Loaded from its file: importing the phase_quality package drags in `tools.verifiers`, which another
    # test module's sys.path can shadow in the same worker.
    import importlib.util
    path = REPO / "shared" / "scripts" / "lib" / "phase_quality" / "_constants.py"
    spec = importlib.util.spec_from_file_location("_hook_matrix_phase_constants", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    PLUGIN_TO_PHASE = module.PLUGIN_TO_PHASE
    assert hm.PHASE_ORDER == tuple(PLUGIN_TO_PHASE)
    audits = [c for c in CASES if "audit_phase_quality_on_stop" in c.command]
    assert audits and all(c.plugin in PLUGIN_TO_PHASE for c in audits)
