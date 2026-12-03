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


def test_unanswerable_ignore_probe_refuses(repo, monkeypatch):
    from lib import config_gitignore
    monkeypatch.setattr(config_gitignore, "ignored_by", lambda *a, **k: None)
    out = _run(repo)
    assert out["status"] == "refused_gate" and "could not answer" in out["missing"]["ignore_rules"]


def test_second_worktree_refuses(repo, tmp_path_factory):
    _git(repo, "worktree", "add", "-q", str(tmp_path_factory.mktemp("wt") / "w"), "-b", "other")
    assert "quiet" in _run(repo)["missing"]


@pytest.mark.parametrize("kind", ["too_new", "edited"])
def test_odd_stub_at_the_root_is_refused_not_moved_as_config(repo, kind):
    data = b"SHIPWRIGHT-POINTER/2\n" if kind == "too_new" else ptr.render("0.5.0") + b"x" * 600
    (repo / RUN).write_bytes(data)
    assert _run(repo)["status"] == "refused_pointer_not_plain"
    assert (repo / RUN).read_bytes() == data


def test_stub_at_the_new_place_is_refused(repo):
    (repo / ".shipwright/config").mkdir(parents=True)
    (repo / ".shipwright/config" / RUN).write_bytes(ptr.render("0.5.0"))
    assert _run(repo)["status"] == "refused_stub_at_new_path"


def test_ignored_untracked_root_file_is_moved_but_not_staged(repo):
    (repo / ".gitignore").write_text("/shipwright_deploy_config.json\n!/.shipwright/config/shipwright_*.json\n")
    (repo / "shipwright_deploy_config.json").write_text("{\"private\": 1}\n")
    out = _run(repo)
    assert out["status"] == "migrated" and ".shipwright/config/shipwright_deploy_config.json" in out["kept_unstaged"]
    assert ".shipwright/config/shipwright_deploy_config.json" not in _git(repo, "diff", "--cached", "--name-only")


def test_stub_write_never_overwrites_a_file_that_appeared(repo):
    p = root_files_plan.plan(repo)
    (repo / RUN).replace(repo / ".shipwright_tmp")
    (repo / ".shipwright/config").mkdir(parents=True, exist_ok=True)
    (repo / ".shipwright_tmp").replace(repo / ".shipwright/config" / RUN)     # the run config is "moved" by hand
    p.moves = [m for m in p.moves if m[0] != RUN]
    (repo / RUN).write_text("a writer recreated me")
    out = root_files_apply.apply(repo, p, "0.5.0")
    assert out["status"] == "collision_midway" and (repo / RUN).read_text() == "a writer recreated me"


def test_the_run_config_moves_after_every_other_file(repo):
    out = _run(repo)
    order = [m["from"] for m in out["moved"]]
    assert order[-1] == RUN and len(order) == len(set(order))


def test_agents_md_imports_and_skipped_files_are_reported(repo):
    (repo / "AGENTS.md").write_bytes(b"@shipwright_sync_config.json\n")
    (repo / "CLAUDE.md").write_bytes(b"\xff\xfe not utf-8")
    out = _run(repo, apply=False)
    assert {"file": "AGENTS.md", "line": 1, "from": "shipwright_sync_config.json",
            "to": ".shipwright/config/shipwright_sync_config.json"} in out["imports"]
    assert {"file": "CLAUDE.md", "skipped": "not a plain UTF-8 file"} in out["imports"]


def test_rewritten_imports_are_staged(repo):
    (repo / "CLAUDE.md").write_bytes(b"@shipwright_sync_config.json\n")
    _git(repo, "add", "CLAUDE.md")
    _git(repo, "commit", "-qm", "claude")
    _run(repo, rewrite_imports=True)
    assert "CLAUDE.md" in _git(repo, "diff", "--cached", "--name-only")


def test_reverse_needs_the_operator_statement_too(repo):
    _run(repo)
    assert "gate_confirmed" in _run(repo, reverse=True, plugin_downgraded=True, gate_confirmed=False)["missing"]


def test_fixed_tmp_names_belong_to_a_writer_that_builds_them():
    """AC7: a fixed temp name in the registry is only kept while a WRITER (not the registry or this tool) names the
    file together with a .tmp sibling; delete the writer and the pin fails."""
    repo_root = Path(__file__).resolve().parents[2]
    skip = {"shipwright_paths.py", "shipwright_layout.py", "migrate_root_files.py"}
    writers = {p: p.read_text(encoding="utf-8", errors="replace") for base in ("shared/scripts", "plugins") for p in (repo_root / base).rglob("*.py")
               if "tests" not in p.parts and p.name not in skip and not p.name.startswith("root_files_")}
    for s in sp.SPECS.values():
        for tmp in s.fixed_tmp:
            assert tmp.endswith(".tmp")
            hits = [p.name for p, src in writers.items() if s.basename in src and ".tmp" in src]
            assert hits, f"no writer names {s.basename} with a .tmp sibling ({tmp}); is the registry entry stale?"


def test_tracked_twin_with_uncommitted_changes_is_refused(repo):
    (repo / ".shipwright/config").mkdir(parents=True)
    (repo / ".shipwright/config/shipwright_sync_config.json").write_text('{"x": 2}\n')
    (repo / "shipwright_sync_config.json").write_text('{"x": 2}\n')       # equals the new copy, but HEAD holds other bytes
    out = _run(repo)
    assert out["status"] == "refused_uncommitted_change"
    assert (repo / "shipwright_sync_config.json").exists() and (repo / RUN).read_text().startswith("{")



def test_a_real_run_is_refused_until_r3_sets_the_flip_release(repo, monkeypatch):
    monkeypatch.setattr(root_files_gates, "FLIP_RELEASE", None)
    out = _run(repo)
    assert out["status"] == "refused_gate" and "flip_release_known" in out["missing"]
    assert _run(repo, apply=False)["status"] == "dry_run"          # the dry run still works
    assert (repo / RUN).read_text().startswith("{")


def test_a_typed_flip_version_must_be_the_flip_release(repo):
    assert "flip_version" in _run(repo, flip_version="0.9.9")["missing"]


def test_symlinked_dot_shipwright_is_refused(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    try:
        (repo / ".shipwright").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks need a privilege on this host")
    assert _run(repo)["status"] == "refused_unexpected_entry"
    assert not list(outside.iterdir())


def test_the_dev_server_state_is_moved_but_never_staged(repo):
    out = _run(repo)
    assert ".shipwright/runtime/shipwright_dev_server.json" in out["kept_unstaged"]
    assert ".shipwright/runtime/shipwright_dev_server.json" not in _git(repo, "diff", "--cached", "--name-only")
