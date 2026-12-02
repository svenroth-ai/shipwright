"""Hook discovery, collapsing and the old-version probe (root-files campaign R1e-1, BRIEF 14.6, AC3/AC4).

The probe tool runs another commit's hooks against this tree's migrated fixture; it is shown here on a
throw-away repo whose two commits hold a harmless and a harmful fake hook.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.append(str(Path(__file__).resolve().parent))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)
sys.path.append(str(REPO / "shared" / "scripts" / "lib"))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)
sys.path.append(str(REPO / "shared" / "scripts" / "tools"))  # appended: a front entry would shadow `tools`/`lib` for later tests (xdist)

import _hook_matrix_fakes as fakes  # noqa: E402
import hook_matrix as hm  # noqa: E402
import hook_matrix_probe as probe  # noqa: E402



def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=",
                    *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    """Commit 1: a harmless hook. Commit 2: the same plugin's hook rewrites the stub."""
    root = tmp_path / "repo"
    fakes.make_plugins(root, {"x": fakes.BODIES["clean"]})
    (root / "shared").mkdir()
    (root / "shared" / "README").write_text("shared\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "clean")
    (root / "plugins" / "fake-x" / "h.py").write_text(fakes.BODIES["rewrite_stub"] + "\n", encoding="utf-8")
    _git(root, "commit", "-qam", "harmful")
    return root


def _run(capsys, *argv: str) -> tuple[int, dict]:
    code = probe.main([*argv, "--jobs", "1"])
    return code, json.loads(capsys.readouterr().out)


@pytest.mark.covers("FR-01.11")
def test_the_probe_runs_the_hooks_of_the_named_commit(repo, capsys):
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD~1")
    assert (code, report["exit"], report["entries"]) == (0, 0, 1)
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD")
    assert code == 1 and report["results"][0]["findings"] == ["the root stub was rewritten"]


@pytest.mark.covers("FR-01.11")
def test_the_probe_never_reports_clean_when_it_could_not_judge(repo, capsys, tmp_path):
    code, report = _run(capsys, "--repo", str(repo), "--ref", "no-such-ref")
    assert code == 2 and "error" in report
    shutil.rmtree(repo / "plugins" / "fake-x")
    (repo / "plugins" / "keep").mkdir(parents=True)
    (repo / "plugins" / "keep" / "README").write_text("no hooks\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "no hooks")
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD")
    assert code == 2 and "no command hooks" in report["error"]


@pytest.mark.covers("FR-01.11")
def test_the_probe_registers_no_worktree_and_leaves_no_temp_tree(repo, capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(probe.tempfile, "tempdir", str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    _run(capsys, "--repo", str(repo), "--ref", "HEAD~1")
    assert list((tmp_path / "tmp").iterdir()) == []
    listed = subprocess.run(["git", "worktree", "list"], cwd=repo, capture_output=True, text=True).stdout
    assert len(listed.strip().splitlines()) == 1


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("manifest", [
    '{"hooks": {"Stop": [{"matcher": "*"}]}}',                                    # group without hooks
    '{"hooks": {"Stop": [{"hooks": ["python x.py"]}]}}',                          # entry not an object
    '{"hooks": {"Stop": [{"hooks": [{"command": "python x.py"}]}]}}',             # entry without a type
    '{"hooks": {"PreToolUse": [{"matcher": {"tools": ["Bash"]}, "hooks": []}]}}',  # pre-2.1.132 matcher
    '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": " "}]}]}}',     # empty command
    '[1, 2]',
])
def test_a_broken_manifest_is_an_error_never_a_silent_skip(tmp_path, manifest):
    plugins = fakes.make_plugins(tmp_path, {"x": "pass"})
    (plugins / "fake-x" / "hooks" / "hooks.json").write_text(manifest, encoding="utf-8")
    with pytest.raises(hm.HookManifestError):
        hm.enumerate_hooks(plugins)


@pytest.mark.covers("FR-01.11")
def test_a_command_that_cannot_be_split_makes_the_probe_unable_to_judge(repo, capsys):
    manifest = repo / "plugins" / "fake-x" / "hooks" / "hooks.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = 'python "unbalanced'
    manifest.write_text(json.dumps(data), encoding="utf-8")
    _git(repo, "commit", "-qam", "unsplittable")
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD")
    assert code == 2 and report["results"][0]["findings"][0].startswith("hook could not start: command cannot")


_SHARED_READER = ("import os, pathlib\n"
                  "mode = (pathlib.Path(os.environ['CLAUDE_PLUGIN_ROOT']) / '..' / '..' / 'shared' / 'mode')"
                  ".read_text().strip()\n"
                  "if mode == 'harm': open('shipwright_run_config.json', 'w').write('{}')")


@pytest.mark.covers("FR-01.11")
def test_the_probe_pairs_old_plugins_with_another_releases_shared_tree(tmp_path, capsys):
    """A cached plugin version runs with the cache's ONE shared tree, possibly from another release."""
    root = tmp_path / "repo"
    fakes.make_plugins(root, {"x": _SHARED_READER})
    (root / "shared").mkdir()
    (root / "shared" / "mode").write_text("clean\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "plugins + clean shared")
    (root / "shared" / "mode").write_text("harm\n", encoding="utf-8")
    _git(root, "commit", "-qam", "harmful shared")
    code, report = _run(capsys, "--repo", str(root), "--ref", "HEAD~1")
    assert code == 0 and report["scope"].startswith("idle+") and report["scope"] != "idle"
    code, report = _run(capsys, "--repo", str(root), "--ref", "HEAD~1", "--shared-ref", "HEAD")
    assert code == 1 and report["shared_ref"] == "HEAD" == report["mirror_ref"]


_MIRROR_READER = _SHARED_READER.replace("'shared' / 'mode'", "'plugins' / 'mode'")


@pytest.mark.covers("FR-01.11")
def test_the_probe_reads_the_plugin_mirror_from_its_own_ref(tmp_path, capsys):
    """Shared code reaches <shared>/../plugins: the cache's mirror, filled from the newest install."""
    root = tmp_path / "repo"
    fakes.make_plugins(root, {"x": _MIRROR_READER})
    (root / "plugins" / "mode").write_text("clean\n", encoding="utf-8")
    (root / "shared").mkdir()
    (root / "shared" / "README").write_text("shared\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "main")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "clean mirror")
    (root / "plugins" / "mode").write_text("harm\n", encoding="utf-8")
    _git(root, "commit", "-qam", "harmful mirror")
    assert _run(capsys, "--repo", str(root), "--ref", "HEAD~1")[0] == 0
    assert _run(capsys, "--repo", str(root), "--ref", "HEAD~1", "--mirror-ref", "HEAD")[0] == 1


@pytest.mark.covers("FR-01.11")
def test_every_tool_of_a_matcher_runs_and_write_tools_also_edit_a_moved_config():
    case = hm.HookCase("p", "PreToolUse", "Skill|Write|Bash", "x")
    expanded = hm.per_tool([case])
    assert [(c.tool, c.target) for c in expanded] == [
        ("Skill", "src/app.py"), ("Write", "src/app.py"), ("Write", hm.CONFIG_TARGET), ("Bash", "src/app.py")]
    assert hm.per_tool([hm.HookCase("p", "Stop", None, "x")]) == [hm.HookCase("p", "Stop", None, "x")]


@pytest.mark.covers("FR-01.11")
def test_the_moved_config_edit_survives_the_collapse(tmp_path):
    plugins = fakes.make_plugins(tmp_path, {"a": "pass", "b": "pass"}, matcher="Write")
    kept = hm.distinct(hm.per_tool(hm.enumerate_hooks(plugins)), plugins)
    assert sorted(c.target for c in kept) == sorted(["src/app.py", hm.CONFIG_TARGET])


@pytest.mark.covers("FR-01.11")
def test_distinct_collapses_identical_code_only(tmp_path):
    plugins = fakes.make_plugins(tmp_path, {"a": "pass", "b": "pass", "c": "print(1)"})
    cases = hm.enumerate_hooks(plugins)
    kept = hm.distinct(cases, plugins)
    assert len(cases) == 3 and sorted(c.plugin for c in kept) == ["fake-a", "fake-c"]


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("matcher, key, value", [
    ("Bash", "command", "echo ok"), ("Bash|PowerShell", "command", "echo ok"),
    ("Agent|Task", "subagent_type", "general-purpose"), ("Skill|Write", "skill", "probe"),
])
def test_stdin_follows_the_matchers_first_tool(tmp_path, matcher, key, value):
    case = hm.HookCase("p", "PreToolUse", matcher, "x")
    payload = json.loads(hm.stdin_for(case, tmp_path))
    assert payload["tool_name"] == matcher.split("|")[0] and payload["tool_input"][key] == value
    edit = json.loads(hm.stdin_for(hm.HookCase("p", "PostToolUse", "Write|Edit", "x"), tmp_path))
    assert edit["tool_input"]["file_path"].endswith("app.py") and "tool_response" in edit


@pytest.mark.covers("FR-01.11")
def test_a_hook_never_sees_the_callers_repository(tmp_path, monkeypatch):
    """Inside a git hook GIT_DIR points at the caller's repo; the fixture's hooks must not inherit it."""
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "elsewhere" / ".git"))
    monkeypatch.setenv("GH_TOKEN", "secret")
    monkeypatch.setenv("SHIPWRIGHT_PROJECT_ROOT", str(tmp_path / "caller"))
    env = hm.hook_env(hm.HookCase("p", "Stop", None, "x"), tmp_path, tmp_path, tmp_path / "gh")
    assert "GIT_DIR" not in env and "GH_TOKEN" not in env and env["GH_CONFIG_DIR"] == str(tmp_path / "gh")
    # Claude Code sets no project root for a hook: it resolves the project from its cwd, as it will in R3.
    assert "SHIPWRIGHT_PROJECT_ROOT" not in env


@pytest.mark.covers("FR-01.11")
def test_the_scope_names_only_the_states_that_ran(repo, capsys):
    """R1e-2b: the one fake hook is a PreToolUse hook, so only the states that concern that event ran; a
    state no hook of the ref concerns (review transcripts, the slash command) is not claimed. Every result
    names its state, so R3 can reconcile the label against what ran."""
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD~1")
    assert code == 0 and report["scope"] == "idle+iterate-active+gate-armed"
    assert [r["state"] for r in report["results"]] == ["idle", "iterate-active", "gate-armed"]
    assert report["runs"] == 3 and report["entries"] == 1


@pytest.mark.covers("FR-01.11")
def test_a_state_that_cannot_be_built_ends_the_probe_with_exit_2_naming_it(repo, capsys, monkeypatch):
    """R1e-2b: never a silent idle run, never a violation: the probe could not judge."""
    from dataclasses import replace
    import hook_matrix_states as hs
    broken = replace(hs.STATES[0], apply=lambda root: (_ for _ in ()).throw(OSError("disk full")))
    monkeypatch.setattr(hs, "STATES", (broken, *hs.STATES[1:]))
    code, report = _run(capsys, "--repo", str(repo), "--ref", "HEAD~1")
    assert code == 2 and "state iterate-active could not be built: disk full" in report["error"]
