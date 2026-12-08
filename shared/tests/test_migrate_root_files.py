"""``migrate_root_files.py``: dry run, gated apply, never-overwrite, stub, reverse, @imports (R2)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib import root_files_apply, root_files_gates, root_files_plan  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402
from lib import shipwright_pointer as ptr  # noqa: E402
from tools import migrate_root_files as tool  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")
RUN = "shipwright_run_config.json"
_V = ["0.5.0"]     # the installed plugin version the patched lookup answers
ARGS = dict(reverse=False, apply=True, flip_version="0.5.0", gate_confirmed=True, plugin_downgraded=False,
            rewrite_imports=False)


def _git(root, *a):
    return subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, check=True).stdout


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.org")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / RUN).write_text('{"status": "complete"}\n')
    (tmp_path / "shipwright_sync_config.json").write_text("{}\n")
    (tmp_path / "shipwright_bloat_baseline.json").write_text("{}\n")
    (tmp_path / "shipwright_dev_server.json").write_text("{}\n")
    (tmp_path / "shipwright_test_results.json").write_text("{}\n")
    (tmp_path / "shipwright_events.jsonl").write_text("")
    (tmp_path / "shipwright_run_config.json.lock").write_text("")
    (tmp_path / "shipwright_sync_config.json.tmp").write_text("x")
    _git(tmp_path, "add", RUN, "shipwright_sync_config.json")
    _git(tmp_path, "commit", "-qm", "init")
    _V[0] = "0.5.0"
    monkeypatch.setattr(root_files_gates, "installed_plugin_version", lambda: _V[0])
    monkeypatch.setattr(root_files_gates, "FLIP_RELEASE", "0.5.0")
    return tmp_path


def _run(root, **over):
    if over.get("reverse"):
        _V[0] = "0.4.9"           # a rollback runs with the plugins below the flip version
    return tool.run(root, **{**ARGS, **over})


def test_dry_run_changes_nothing_and_lists_plan_and_gates(repo):
    out = _run(repo, apply=False, gate_confirmed=False)
    assert out["status"] == "dry_run" and out["ready"] is False
    assert {m["from"] for m in out["moves"]} >= {RUN, "shipwright_sync_config.json", "shipwright_dev_server.json"}
    assert out["derived_not_migrated"] == ["shipwright_test_results.json"]
    assert out["gates"]["gate_confirmed"]["ok"] is False
    assert (repo / RUN).is_file() and not (repo / ".shipwright" / "config").exists()


def test_apply_moves_tracked_with_git_mv_untracked_by_rename_and_leaves_stub(repo):
    out = _run(repo)
    assert out["status"] == "migrated"
    assert (repo / ".shipwright/config/shipwright_sync_config.json").is_file()
    assert (repo / ".shipwright/config/shipwright_bloat_baseline.json").is_file()
    assert (repo / ".shipwright/runtime/shipwright_dev_server.json").is_file()
    assert ptr.classify((repo / RUN).read_bytes()).kind == ptr.STUB
    tracked = _git(repo, "ls-files").split()
    assert ".shipwright/config/shipwright_sync_config.json" in tracked and "shipwright_sync_config.json" not in tracked
    assert ".shipwright/config/shipwright_bloat_baseline.json" in tracked      # untracked file: renamed and staged
    # untouched: lock, tmp, event log, derived results
    for name in ("shipwright_run_config.json.lock", "shipwright_sync_config.json.tmp", "shipwright_events.jsonl"):
        assert (repo / name).exists()
    assert not (repo / "shipwright_test_results.json").exists()    # derived: regenerated at the new place
    assert RUN in _git(repo, "diff", "--cached", "--name-only").split()      # the stub is staged
    assert _run(repo)["status"] == "nothing_to_migrate"      # re-runnable


def test_interrupted_move_converges(repo):
    (repo / ".shipwright/config").mkdir(parents=True)
    (repo / "shipwright_sync_config.json").replace(repo / ".shipwright/config/shipwright_sync_config.json")
    assert _run(repo)["status"] == "migrated"
    assert not (repo / "shipwright_bloat_baseline.json").exists()


def test_identical_twin_is_dropped_different_twin_refuses_before_moving(repo):
    (repo / ".shipwright/config").mkdir(parents=True)
    (repo / ".shipwright/config/shipwright_sync_config.json").write_text("{}\n")
    out = _run(repo)
    assert out["status"] == "migrated" and "shipwright_sync_config.json" in out["dropped"]
    (repo / "shipwright_sync_config.json").write_text('{"a": 1}\n')
    refused = _run(repo)
    assert refused["status"] == "refused_name_exists_in_both_places"
    assert (repo / "shipwright_sync_config.json").read_text() == '{"a": 1}\n'


def test_symlink_and_incomplete_migration_refuse(repo):
    target = repo / "elsewhere.json"
    target.write_text("{}")
    try:
        (repo / "shipwright_deploy_config.json").symlink_to(target)
    except OSError:
        pytest.skip("symlinks need a privilege on this host")
    assert _run(repo)["status"] == "refused_unexpected_entry"
    (repo / "shipwright_deploy_config.json").unlink()
    (repo / RUN).write_bytes(ptr.render("0.5.0"))
    out = _run(repo)
    assert out["status"] == "refused_incomplete_migration"
    assert (repo / "shipwright_sync_config.json").is_file()      # nothing moved


@pytest.mark.parametrize("over, gate", [
    ({"flip_version": "9.9.9"}, "flip_version"),
    ({"gate_confirmed": False}, "gate_confirmed"),
])
def test_missing_gate_refuses_with_the_list(repo, over, gate):
    out = _run(repo, **over)
    assert out["status"] == "refused_gate" and gate in out["missing"]
    assert (repo / RUN).read_text().startswith("{")


def test_plugin_older_than_flip_version_refuses(repo, monkeypatch):
    _V[0] = "0.4.9"
    assert "plugin_version" in _run(repo)["missing"]
    _V[0] = "0.5.0-rc.1"      # a pre-release is not at the release
    assert "plugin_version" in _run(repo)["missing"]


def test_the_real_version_lookup_finds_the_run_plugin_in_this_checkout():
    assert root_files_gates.triple(root_files_gates.installed_plugin_version(), release_only=True) is not None


def test_ignore_rule_hiding_a_new_path_refuses(repo):
    (repo / ".gitignore").write_text("shipwright_*.json\n.shipwright/config/\n")
    out = _run(repo)
    assert out["status"] == "refused_gate" and "ignore_rules" in out["missing"]
    assert (repo / RUN).read_text().startswith("{")


def test_active_iterate_run_or_second_worktree_refuses(repo):
    (repo / ".shipwright/iterate_active").mkdir(parents=True)
    (repo / ".shipwright/iterate_active/s.json").write_text("{}")
    assert "quiet" in _run(repo)["missing"]


def test_reverse_restores_root_layout_and_removes_stub(repo):
    _run(repo)
    out = _run(repo, reverse=True, plugin_downgraded=True)
    assert out["status"] == "migrated"
    assert (repo / RUN).read_text().startswith("{")
    assert (repo / "shipwright_sync_config.json").is_file()
    assert not (repo / ".shipwright/config/shipwright_sync_config.json").exists()


def test_reverse_refuses_overwritten_stub_and_new_plugin(repo):
    _run(repo)
    _V[0] = "0.5.0"           # the plugins are still at the flip release: a reverse needs the downgrade statement
    assert "plugin_version" in tool.run(repo, **{**ARGS, "reverse": True, "plugin_downgraded": False})["missing"]
    _V[0] = "0.4.9"           # a detected older plugin is enough on its own
    assert "plugin_version" not in tool.run(repo, **{**ARGS, "reverse": True, "plugin_downgraded": False, "apply": False})["missing"]
    (repo / RUN).write_text('{"status": "other"}\n')
    assert _run(repo, reverse=True, plugin_downgraded=True)["status"] == "refused_stub_overwritten"


def test_imports_reported_and_rewritten_only_on_consent_keeping_crlf(repo):
    text = b"# P\r\n- @shipwright_run_config.json state\r\n- @shipwright_sync_config.json\r\nmail a@shipwright_run_config.json.bak\r\n"
    (repo / "CLAUDE.md").write_bytes(text)
    out = _run(repo)
    assert {i["from"] for i in out["imports_pending"]} == {RUN, "shipwright_sync_config.json"}
    assert (repo / "CLAUDE.md").read_bytes() == text
    _run(repo, reverse=True, plugin_downgraded=True)
    _V[0] = "0.5.0"
    out = _run(repo, rewrite_imports=True)
    new = (repo / "CLAUDE.md").read_bytes()
    assert b"@.shipwright/config/shipwright_run_config.json state\r\n" in new
    assert b"@.shipwright/config/shipwright_sync_config.json\r\n" in new
    assert b"a@shipwright_run_config.json.bak" in new       # not an import: preceded by a word character
    assert len(out["imports_rewritten"]) == 2
    _run(repo, reverse=True, plugin_downgraded=True, rewrite_imports=True)
    assert (repo / "CLAUDE.md").read_bytes() == text


def test_registry_fixed_tmp_names_match_the_files_the_tool_never_moves():
    """Locks and fixed temp names stay out: the tool only handles exact registry basenames."""
    movable = {sp.spec(k).basename for k in root_files_plan.movable_keys()}
    for s in sp.SPECS.values():
        for tmp in s.fixed_tmp:
            assert tmp not in movable and tmp.endswith(".tmp")
        if s.lock:
            assert s.lock not in movable
    assert "shipwright_test_results.json" not in movable and "shipwright_events.jsonl" not in movable
    assert root_files_plan.movable_keys()[-1] == "run_config"


def test_apply_helper_never_overwrites_a_destination_that_appeared(repo):
    p = root_files_plan.plan(repo)
    (repo / ".shipwright/config").mkdir(parents=True)
    (repo / ".shipwright/config/shipwright_sync_config.json").write_text("mine")
    out = root_files_apply.apply(repo, p, "0.5.0")
    assert out["status"] == "collision_midway"
    assert (repo / ".shipwright/config/shipwright_sync_config.json").read_text() == "mine"


def test_cli_exit_codes(repo, capsys):
    assert tool.main(["--project-root", str(repo)]) == 0
    assert tool.main(["--project-root", str(repo), "--apply"]) == 1
    assert tool.main(["--project-root", str(repo / "nope")]) == 2
