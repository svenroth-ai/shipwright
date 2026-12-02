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
import hook_matrix_states as hs  # noqa: E402

PLUGINS = REPO / "plugins"
CASES = hm.distinct(hm.per_tool(hm.enumerate_hooks(PLUGINS)), PLUGINS)


STATE_RUNS = [(c, s) for c in CASES for s in hs.STATES if c.event in s.events]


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


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("case,state", STATE_RUNS, ids=[f"{c.case_id()}@{s.name}" for c, s in STATE_RUNS])
def test_every_distinct_hook_does_no_harm_in_each_project_state(case, state, templates, tmp_path):
    """R1e-2b: the same matrix with an active iterate (pointer + linked worktree), an armed gate, a slash
    command and a review subagent's transcript, parseable and failed (BRIEF 16(a))."""
    assert fx.check_case(case, PLUGINS, templates, tmp_path, state=state) == []


def _run(event, plugin_hint, state, templates, tmp_path, tool=None):
    found = [c for c in CASES if c.event == event and plugin_hint in c.command and (tool is None or c.tool == tool)]
    assert found, f"no {event} hook runs {plugin_hint} (renamed?): the non-vacuity test has nothing to run"
    case = found[0]
    root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "p", state)
    return hm.run_hook(case, PLUGINS, root, state=state), root


def _state(name):
    return next(s for s in hs.STATES if s.name == name)


@pytest.mark.covers("FR-01.11")
def test_the_armed_gate_state_really_denies_a_main_tree_edit(templates, tmp_path):
    """Non-vacuity: if the marker name rule drifted from the gate's, the armed state would be idle."""
    run, _ = _run("PreToolUse", "iterate_worktree_gate", _state("gate-armed"), templates, tmp_path, tool="Edit")
    assert "deny" in run.stdout


@pytest.mark.covers("FR-01.11")
def test_the_slash_command_state_arms_the_gate(templates, tmp_path):
    run, root = _run("UserPromptSubmit", "iterate_worktree_gate", _state("slash-command"), templates, tmp_path)
    assert run.returncode == 0 and list((root / ".shipwright" / "runtime" / "iterate-worktree-gate").glob("*.json"))


@pytest.mark.covers("FR-01.11")
def test_the_review_transcript_state_is_salvaged_and_the_failed_one_is_not(templates, tmp_path):
    ok, root = _run("SubagentStop", "write-review-payload-on-stop", _state("review-transcript"), templates, tmp_path)
    assert any((root / ".shipwright" / "planning" / "iterate" / hs.RUN_ID).glob("*_review_reply.json")), ok.stderr
    bad, root = _run("SubagentStop", "write-review-payload-on-stop", _state("review-failed"), templates, tmp_path / "f")
    assert bad.returncode == 0, bad.stderr  # handled, not crashed: only then does "no file" mean "not salvaged"
    assert not any((root / ".shipwright" / "planning" / "iterate" / hs.RUN_ID).glob("*_review_reply.json")), bad.stderr


@pytest.mark.covers("FR-01.11")
def test_the_iterate_active_state_gives_the_hook_a_linked_worktree_and_a_pointer(templates, tmp_path):
    state = _state("iterate-active")
    root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "p", state)
    assert (state.workdir(root) / ".git").is_file()
    assert (root / ".shipwright" / "iterate_active" / f"{hs.SESSION}.json").is_file()


@pytest.mark.covers("FR-01.11")
def test_the_hand_built_states_follow_the_real_gate_and_pointer_rules():
    """Drift guard: the states are built from files (an old release hook must not set them up), so the marker
    name and the run pointer are copies of the producers' rules; here the real code reads them."""
    import importlib.util
    gate_state = REPO / "plugins" / "shipwright-iterate" / "scripts" / "hooks" / "iterate_worktree_gate_state.py"
    spec = importlib.util.spec_from_file_location("_hook_matrix_gate_state", gate_state)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module._marker_path(Path("x"), hs.SESSION).name == hs.marker_name()


@pytest.mark.covers("FR-01.11")
def test_the_real_pointer_reader_resolves_the_iterate_state_worktree(templates, tmp_path):
    import subprocess
    state = _state("iterate-active")
    root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "p", state)
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from lib.phase_quality._run_id import pointer_worktree_root; from pathlib import Path; "
            "print(pointer_worktree_root(Path(sys.argv[2]), sys.argv[3]))")
    # cwd = the MAIN checkout (a Stop subprocess runs there), so only the pointer can lead to the worktree
    out = subprocess.run([sys.executable, "-I", "-c", code, str(REPO / "shared" / "scripts"), str(root), hs.SESSION],
                         capture_output=True, text=True, check=True, cwd=root).stdout.strip()
    assert Path(out).resolve() == state.workdir(root).resolve()


@pytest.mark.covers("FR-01.11")
def test_the_iterate_active_state_edits_name_the_worktree_and_the_gate_state_the_main_tree(templates, tmp_path):
    """File tool inputs name the tree the session works in: the worktree for iterate-active (a hook that
    checks the edit is inside the worktree must reach its moved-file code), the main checkout for gate-armed."""
    import json
    (case,) = [c for c in CASES if c.event == "PreToolUse" and c.tool == "Edit" and "iterate_worktree_gate" in c.command][:1]
    for name, in_worktree in (("iterate-active", True), ("gate-armed", False)):
        state = _state(name)
        root = fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / name, state)
        target = Path(json.loads(hm.stdin_for(case, root, state))["tool_input"]["file_path"])
        assert (".worktrees" in target.parts) is in_worktree, target
