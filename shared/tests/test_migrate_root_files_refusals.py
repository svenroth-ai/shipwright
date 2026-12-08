"""``migrate_root_files.py``: further refusals and edge cases (split from ``test_migrate_root_files.py``).

The ``repo`` fixture writes ``shipwright_events.jsonl``, so these tests stay in the events replay gate, which picks
files by content.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lib import root_files_apply, root_files_gates, root_files_plan  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402
from lib import shipwright_pointer as ptr  # noqa: E402

from .test_migrate_root_files import (  # noqa: E402
    RUN,
    _git,
    _run,
)
from .test_migrate_root_files import repo as _repo

repo = _repo  # the fixture, re-exported so pytest finds it in this module

pytestmark = pytest.mark.covers("FR-01.11")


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
