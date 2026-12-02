"""The hook matrix's violation rules, shown on fake hooks (root-files campaign R1e-1, BRIEF 14.6, AC2).

Each fake hook does exactly one thing to the project it runs in; the rule that should fire does, and the
side effects the migrated layout allows (a root lock, a block that also happens in the legacy layout)
pass. The real hooks run in ``test_hook_matrix_migrated_layout.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(Path(__file__).resolve().parent))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)
sys.path.append(str(REPO / "shared" / "scripts" / "lib"))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)

import _hook_matrix_fakes as fakes  # noqa: E402
import hook_matrix as hm  # noqa: E402
import hook_matrix_fixture as fx  # noqa: E402



@pytest.fixture(scope="module")
def templates(tmp_path_factory):
    return fx.build_templates(tmp_path_factory.mktemp("hook-matrix-templates"))


def _check(tmp_path: Path, templates: dict, name: str, *, head: bool = True, timeout: int | None = None,
           event: str = "PreToolUse", matcher: str | None = "Bash") -> list[str]:
    plugins = fakes.make_plugins(tmp_path / "tree", {name: fakes.BODIES[name]}, event=event, matcher=matcher)
    (case,) = hm.enumerate_hooks(plugins)
    return fx.check_case(case, plugins, templates, tmp_path / "work", head=head, timeout=timeout)


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("name", ["clean", "always_exit2", "root_lock", "switch_mechanism"])
def test_harmless_hooks_pass(tmp_path, templates, name):
    """A guard that blocks this input in BOTH layouts does its job; a root lock is the dual-lock window."""
    assert _check(tmp_path, templates, name) == []


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("name, expected", [
    ("migrated_exit2", "blocks only in the migrated layout (exit 2)"),
    ("migrated_deny", "blocks only in the migrated layout (permissionDecision: deny)"),
    ("migrated_block", "blocks only in the migrated layout (decision: block)"),
    ("migrated_pretty_deny", "blocks only in the migrated layout (permissionDecision: deny)"),
    ("corrupt_yaml", ".shipwright/config/shipwright_accepted_risks.yaml no longer parses (or holds a stub)"),
    ("rewrite_stub", "the root stub was rewritten"),
    ("delete_stub", "the root stub was deleted"),
    ("root_copy", "second copy: shipwright_sync_config.json appeared at the root"),
    ("tmp_residue", "temp residue: shipwright_sync_config.json.tmp left at the root"),
    ("corrupt_new", ".shipwright/config/shipwright_test_config.json no longer parses (or holds a stub)"),
    ("stub_at_new", ".shipwright/config/shipwright_test_config.json no longer parses (or holds a stub)"),
    ("delete_new", ".shipwright/config/shipwright_iterate_config.json was deleted"),
    ("layout_code", "a LayoutError was raised (output or a written file names one)"),
    ("layout_file", "a LayoutError was raised (output or a written file names one)"),
    ("traceback", "uncaught traceback on stderr"),
    ("unknown_root", "unknown root file shipwright_surprise.json appeared"),
    ("migrated_continue_false", "blocks only in the migrated layout (continue: false)"),
    ("migrated_exit1", "fails only in the migrated layout (exit 1)"),
    ("git_commit", "the git index or HEAD changed"),
])
def test_each_rule_fires(tmp_path, templates, name, expected):
    assert expected in _check(tmp_path, templates, name)


@pytest.mark.covers("FR-01.11")
def test_temp_residue_is_reported_once(tmp_path, templates):
    assert _check(tmp_path, templates, "tmp_residue") == ["temp residue: shipwright_sync_config.json.tmp left at the root"]


@pytest.mark.covers("FR-01.11")
def test_an_old_versions_traceback_is_only_a_note_when_the_legacy_layout_crashes_too(tmp_path, templates):
    assert _check(tmp_path, templates, "traceback", head=False) == [
        fx.NOTE + "uncaught traceback on stderr (in the legacy layout too)"]


@pytest.mark.covers("FR-01.11")
def test_an_old_version_that_crashes_only_on_the_stub_is_harm(tmp_path, templates):
    """The likeliest R3 failure: an old hook json-loads the root run config and gets the stub."""
    found = _check(tmp_path, templates, "migrated_crash", head=False)
    assert found == ["fails only in the migrated layout (traceback json.decoder.JSONDecodeError)"]


@pytest.mark.covers("FR-01.11")
def test_a_different_failure_in_each_layout_is_harm(tmp_path, templates):
    """Legacy exits 1 for its own reason; the migrated run crashes on the stub: not the same failure."""
    found = _check(tmp_path, templates, "crash_differs", head=False)
    assert found == ["fails only in the migrated layout (traceback json.decoder.JSONDecodeError)"]


@pytest.mark.covers("FR-01.11")
def test_a_hung_hook_times_out_twice_and_is_a_violation(tmp_path, templates):
    assert "timed out (process tree killed)" in _check(tmp_path, templates, "sleep", timeout=3)
    assert (tmp_path / "work" / "migrated-2").is_dir()  # the retry ran on a fresh copy


@pytest.mark.covers("FR-01.11")
def test_a_block_whose_legacy_control_cannot_finish_is_unjudged_not_harm(tmp_path, templates):
    found = _check(tmp_path, templates, "legacy_hangs", timeout=3)
    assert len(found) == 1 and found[0].startswith(fx.INFRA)


@pytest.mark.covers("FR-01.11")
def test_a_hook_that_cannot_start_is_an_infra_finding(tmp_path, templates):
    plugins = fakes.make_plugins(tmp_path / "tree", {"clean": "pass"})
    (case,) = hm.enumerate_hooks(plugins)
    broken = hm.HookCase(case.plugin, case.event, case.matcher, '"/no/such/interpreter" x.py')
    (found,) = fx.check_case(broken, plugins, templates, tmp_path / "work")
    assert found.startswith(fx.INFRA)


@pytest.mark.covers("FR-01.11")
def test_the_migrated_fixture_is_the_full_r3_state(templates):
    """Every moving file at its new place, the stub at the root, nothing moving left at its root name."""
    root, stub = templates[fx.MIGRATED]
    import shipwright_paths as sp
    for key in fx.moving_keys():
        if key == "dev_server":
            continue
        assert (root / sp.new_rel(key)).is_file(), key
        assert key == "run_config" or not (root / sp.legacy_rel(key)).exists(), key
    assert (root / sp.legacy_rel("run_config")).read_bytes() == stub
    assert (root / ".git").is_dir() and (root / sp.legacy_rel("events")).is_file()
    legacy, _ = templates[fx.LEGACY]
    assert (legacy / sp.legacy_rel("sync_config")).is_file() and not (legacy / ".shipwright" / "config").exists()


def _state_check(tmp_path: Path, templates: dict, name: str, state_name: str) -> list[str]:
    import hook_matrix_states as hs
    state = next(s for s in hs.STATES if s.name == state_name)
    plugins = fakes.make_plugins(tmp_path / "tree", {name: fakes.BODIES[name]})
    (case,) = hm.enumerate_hooks(plugins)
    return fx.check_case(case, plugins, templates, tmp_path / "work", state=state)


@pytest.mark.covers("FR-01.11")
def test_harm_done_inside_the_linked_worktree_is_a_violation(tmp_path, templates):
    """R1e-2b: in the iterate-active state the hook works in the linked worktree, and a moved file deleted
    THERE counts like one deleted at the main root."""
    found = _state_check(tmp_path, templates, "delete_new", "iterate-active")
    assert any("shipwright_iterate_config.json was deleted" in f for f in found), found


@pytest.mark.covers("FR-01.11")
def test_a_state_that_cannot_be_built_is_an_error_never_an_idle_run(tmp_path, templates, monkeypatch):
    import hook_matrix_states as hs
    from dataclasses import replace
    broken = replace(next(s for s in hs.STATES if s.name == "iterate-active"),
                     apply=lambda root: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(hs.StateError, match="iterate-active could not be built: disk full"):
        fx.copy_fixture(templates[fx.MIGRATED][0], tmp_path / "x", broken)
