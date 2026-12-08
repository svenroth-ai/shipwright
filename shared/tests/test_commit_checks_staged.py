"""`scripts/commit_checks.py staged` and the two git hooks that run it (agent-docs K2)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from commit_checks_repo import REPO_ROOT, clean_env, git, init_repo, run_check, stage  # noqa: E402
from test_hygiene import skip_or_fail_on_missing_binary  # noqa: E402

UP = "supabase/migrations/001_users.sql"
DOWN = "supabase/migrations/_rollback/001_users_down.sql"


@pytest.mark.covers("FR-01.17/AC12")
@pytest.mark.parametrize("path", [".env", "app/.env.local", ".env.production", "deploy/prod.env", "App/.ENV", "ä b/.env"])
def test_an_environment_file_is_refused_and_named(tmp_path: Path, path: str) -> None:
    repo = init_repo(tmp_path)
    stage(repo, path)
    done = run_check(repo, "staged")
    assert done.returncode == 1 and path in done.stderr


@pytest.mark.covers("FR-01.17/AC12")
@pytest.mark.parametrize(
    "path", [".env.example", "a/.env.local.sample", "example.env", ".env.template", ".envrc", "environment.py"]
)
def test_examples_and_look_alikes_pass(tmp_path: Path, path: str) -> None:
    repo = init_repo(tmp_path)
    stage(repo, path)
    assert run_check(repo, "staged").returncode == 0


@pytest.mark.covers("FR-01.17/AC12")
def test_removing_an_environment_file_passes(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    stage(repo, ".env")
    git(repo, "commit", "-q", "-m", "chore: seed")
    git(repo, "rm", "-q", "--cached", ".env")
    assert run_check(repo, "staged").returncode == 0


@pytest.mark.covers("FR-01.17/AC12")
def test_renaming_into_an_environment_file_is_refused(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    stage(repo, "settings.txt")
    git(repo, "commit", "-q", "-m", "chore: seed")
    git(repo, "mv", "settings.txt", ".env")
    assert run_check(repo, "staged").returncode == 1


@pytest.mark.covers("FR-01.17/AC12")
def test_a_new_migration_needs_its_staged_rollback_file(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    stage(repo, UP)
    done = run_check(repo, "staged")
    assert done.returncode == 1 and DOWN in done.stderr

    (repo / DOWN).parent.mkdir(parents=True)
    (repo / DOWN).write_text("x\n", encoding="utf-8")
    assert run_check(repo, "staged").returncode == 1, "on disk but not staged does not travel with the commit"
    stage(repo, DOWN)
    assert run_check(repo, "staged").returncode == 0


@pytest.mark.covers("FR-01.17/AC12")
def test_editing_an_old_migration_and_sql_elsewhere_pass(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    stage(repo, UP)
    git(repo, "commit", "-q", "-m", "chore: seed without rollback")
    stage(repo, UP, "changed\n")
    stage(repo, "queries/report.sql")
    stage(repo, "fixtures/supabase/migrations/001_x.sql")
    stage(repo, "supabase/seed.sql")
    assert run_check(repo, "staged").returncode == 0


@pytest.mark.covers("FR-01.17/AC12")
@pytest.mark.parametrize("name", ["001_users_down.sql", "down.sql", "001_users.down.sql"])
def test_a_rollback_file_among_the_forward_migrations_is_refused(tmp_path: Path, name: str) -> None:
    repo = init_repo(tmp_path)
    stage(repo, f"supabase/migrations/{name}")
    # Even with the file a forward migration of that name would need, it does not belong there.
    stage(repo, f"supabase/migrations/_rollback/{Path(name).stem}_down.sql")
    done = run_check(repo, "staged")
    assert done.returncode == 1 and "is applied as one" in done.stderr


@pytest.mark.covers("FR-01.17/AC12")
def test_renaming_a_migration_without_its_rollback_file_is_refused(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    stage(repo, UP, "create table users (id int);")
    stage(repo, DOWN)
    git(repo, "commit", "-q", "-m", "chore: seed")
    git(repo, "mv", UP, "supabase/migrations/002_users.sql")
    done = run_check(repo, "staged")
    assert done.returncode == 1 and "002_users_down.sql" in done.stderr


@pytest.mark.covers("FR-01.17/AC12")
def test_the_migrations_folder_comes_from_the_stack_profile(tmp_path: Path) -> None:
    repo = init_repo(tmp_path)
    profile = json.loads((REPO_ROOT / "shared" / "profiles" / "supabase-nextjs.json").read_text(encoding="utf-8"))
    profile["name"] = "local-db"
    profile["migrations"]["dir"] = "db/changes/"
    config = repo / ".shipwright" / "config" / "shipwright_run_config.json"
    config.parent.mkdir(parents=True)
    config.write_text(json.dumps({"profile": "local-db"}), encoding="utf-8")
    own = repo / ".shipwright" / "profiles" / "local-db.json"
    own.parent.mkdir(parents=True)
    own.write_text(json.dumps(profile), encoding="utf-8")
    stage(repo, "db/changes/001_users.sql")

    # shipwright_paths reads the legacy layout under pytest unless this is set; the config above is the new one.
    done = run_check(repo, "staged", env={"SHIPWRIGHT_TEST_FLIPPED": "1"})
    assert done.returncode == 1
    assert "db/changes/_rollback/001_users_down.sql" in done.stderr
    assert "not read" not in done.stderr


def _installed_clone(tmp_path: Path) -> Path:
    """A repository carrying just the files the installer and the hooks need."""
    skip_or_fail_on_missing_binary("bash", "bash ships on every CI runner; install Git Bash locally")
    skip_or_fail_on_missing_binary("uv", "the hooks run their checker with uv")
    repo = init_repo(tmp_path / "clone")
    shutil.copytree(REPO_ROOT / "scripts" / "hooks", repo / "scripts" / "hooks")
    for name in ("commit_checks.py", "install-hooks.sh"):
        shutil.copy2(REPO_ROOT / "scripts" / name, repo / "scripts" / name)
    return repo


def _install(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [shutil.which("bash"), "scripts/install-hooks.sh"], cwd=repo, env=clean_env(),
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )


@pytest.mark.covers("FR-01.17/AC11")
@pytest.mark.covers("FR-01.17/AC12")
def test_installed_hooks_refuse_a_bad_message_and_a_staged_env_file(tmp_path: Path) -> None:
    repo = _installed_clone(tmp_path)
    assert _install(repo).returncode == 0

    stage(repo, "a.txt")
    bad = git(repo, "commit", "-m", "quick fix", check=False)
    assert bad.returncode != 0 and "not a Conventional Commit" in bad.stderr
    # With -m git keeps a '#' line as the subject, so the hook must not read it as a comment.
    hashed = git(repo, "commit", "-m", "#12 quick fix", check=False)
    assert hashed.returncode != 0 and "#12 quick fix" in hashed.stderr
    good = git(repo, "commit", "-m", "feat: a", check=False)
    assert good.returncode == 0, good.stderr

    stage(repo, ".env")
    leak = git(repo, "commit", "-m", "feat: leak", check=False)
    assert leak.returncode != 0 and ".env" in leak.stderr


@pytest.mark.covers("FR-01.17/AC11")
def test_a_real_merge_commit_passes_the_installed_hooks(tmp_path: Path) -> None:
    repo = _installed_clone(tmp_path)
    assert _install(repo).returncode == 0
    git(repo, "checkout", "-q", "-b", "side")
    stage(repo, "side.txt")
    git(repo, "commit", "-q", "-m", "feat: side")
    git(repo, "checkout", "-q", "main")
    stage(repo, "main.txt")
    git(repo, "commit", "-q", "-m", "feat: main")
    merged = git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    assert merged.returncode == 0, merged.stderr


@pytest.mark.covers("FR-01.17")
def test_the_installer_leaves_a_different_hooks_path_alone(tmp_path: Path) -> None:
    repo = _installed_clone(tmp_path)
    git(repo, "config", "--local", "core.hooksPath", "their/hooks")
    assert _install(repo).returncode == 1
    assert git(repo, "config", "--local", "--get", "core.hooksPath").stdout.strip() == "their/hooks"


@pytest.mark.covers("FR-01.17/AC11")
def test_the_commit_msg_hook_is_executable_in_the_index() -> None:
    listed = git(REPO_ROOT, "ls-files", "-s", "--", "scripts/hooks/commit-msg").stdout
    assert listed.startswith("100755")
