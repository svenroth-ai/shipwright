"""Tests for clone + open_target — the URL clone-and-grade seam (G4).

Covers the scheme allowlist, an offline real shallow clone (from a local repo via
the test-only ``allow_local`` transport relaxation), the size cap, remote-vs-local
detection, and — critically — that the throwaway tempdir is purged even when the
clone crashes mid-flight.
"""

from __future__ import annotations

from pathlib import Path

import clone
import pytest
from clone import (
    MAX_CLONE_BYTES,
    _dir_size_over,
    _run_clone,
    clone_repo,
    normalize_url,
)
from resolve_target import TargetError, is_remote_target, open_target


@pytest.mark.covers("FR-01.18/AC01")
class TestNormalizeUrl:
    @pytest.mark.parametrize("raw, expected", [
        ("https://github.com/o/r", "https://github.com/o/r"),
        ("https://gitlab.com/o/r.git", "https://gitlab.com/o/r.git"),
        ("git@github.com:o/r.git", "git@github.com:o/r.git"),
        ("ssh://git@github.com/o/r", "ssh://git@github.com/o/r"),
    ])
    def test_accepts_allowlisted(self, raw, expected):
        assert normalize_url(raw) == expected

    @pytest.mark.parametrize("raw", [
        "http://github.com/o/r",            # insecure scheme
        "git://github.com/o/r",             # unauthenticated git protocol
        "file:///etc/passwd",               # local file exfiltration
        "ext::sh -c 'id'",                  # arbitrary command transport (RCE)
        "ftp://host/x",
        "octocat/Hello-World",              # name/name is no address (finding F-15)
        "octocat/Hello-World.git",
        "../../../etc",                     # traversal shorthand
        "not a url at all",
        "",
        "git@-oProxyCommand=x:o/r",         # ssh option-injection (leading-dash host)
        "ssh://git@-evil/o/r",              # ssh option-injection via ssh:// form
        "https://-evil/o/r",                # leading-dash host over https
    ])
    def test_rejects_everything_else(self, raw):
        with pytest.raises(TargetError):
            normalize_url(raw)


class TestNonInteractive:
    def test_git_runner_env_disables_prompts(self):
        # The clone runner must never block on a credential/host-key prompt.
        from git_exec import _noninteractive_env
        env = _noninteractive_env()
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert "BatchMode=yes" in env["GIT_SSH_COMMAND"]
        assert env.get("GIT_ASKPASS")  # neutralised askpass helper


class TestRealClone:
    """A real, offline shallow clone from a local source (allow_local=True)."""

    def test_run_clone_checks_out_working_tree(self, well_run_repo: Path, tmp_path: Path):
        dest = tmp_path / "cloned"
        _run_clone(str(well_run_repo), dest, allow_local=True)
        assert (dest / ".git").is_dir()
        assert (dest / "app" / "api.py").is_file()      # working tree checked out

    def test_run_clone_rejects_unreachable(self, tmp_path: Path):
        with pytest.raises(TargetError, match="clone failed"):
            _run_clone(str(tmp_path / "nope"), tmp_path / "d", allow_local=True)

    @pytest.mark.covers("FR-01.18/AC02")
    def test_run_clone_fetches_the_whole_history(self, tmp_path: Path, monkeypatch):
        # A URL grade must read the history a local folder's grade reads: every commit
        # (without its files), never a `--depth` cut that counts merges as steps.
        captured: dict = {}

        def fake_run_git(args, *, cwd=None, timeout=None):
            captured["args"] = list(args)
            (tmp_path / "d" / ".git").mkdir(parents=True, exist_ok=True)
            return 0, ""
        monkeypatch.setattr(clone, "run_git", fake_run_git)
        _run_clone("https://github.com/o/r", tmp_path / "d")
        args = captured["args"]
        assert "--filter=tree:0" in args
        assert not [a for a in args if a.startswith("--depth")]

    def test_dir_size_over_short_circuits(self, well_run_repo: Path):
        assert _dir_size_over(well_run_repo, 0) is True          # any content > 0
        assert _dir_size_over(well_run_repo, 10**12) is False    # under a huge cap

    @pytest.mark.covers("FR-01.18/AC01")
    def test_clone_repo_enforces_size_cap(self, tmp_path: Path, monkeypatch):
        # A valid URL passes normalize_url; a fake clone drops >0 bytes; the
        # 0-byte cap then trips the guard (the real wiring, no network).
        def fake_run(url, dest, **kwargs):
            dest.mkdir(parents=True, exist_ok=True)
            (dest / ".git").mkdir()
            (dest / "big").write_text("x" * 1000, encoding="utf-8")
        monkeypatch.setattr(clone, "_run_clone", fake_run)
        with pytest.raises(TargetError, match="size cap"):
            clone_repo("https://github.com/o/r", tmp_path / "d", max_bytes=0)


class TestIsRemoteTarget:
    def test_url_is_remote(self):
        assert is_remote_target("https://github.com/o/r") is True
        assert is_remote_target("git@github.com:o/r.git") is True

    @pytest.mark.covers("FR-01.18/AC01")
    @pytest.mark.parametrize("raw", [
        "https://github.com/o/r", "ssh://git@github.com/o/r", "git@github.com:o/r.git"])
    def test_each_full_address_form_is_remote_and_passes_the_allowlist(self, raw):
        assert is_remote_target(raw) is True
        assert normalize_url(raw) == raw

    @pytest.mark.covers("FR-01.18/AC01")
    @pytest.mark.parametrize("raw", ["git@host:", "git://github.com/o/r", "git+ssh://git@github.com/o/r"])
    def test_an_incomplete_or_unsupported_address_is_remote_but_refused_before_any_fetch(self, raw):
        assert is_remote_target(raw) is True
        with pytest.raises(TargetError):
            normalize_url(raw)

    @pytest.mark.covers("FR-01.18/AC01")
    def test_name_slash_name_is_never_remote(self, tmp_path: Path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        assert is_remote_target("octocat/Hello-World") is False  # no such folder: still not remote
        (tmp_path / "o").mkdir()
        (tmp_path / "o" / "r").mkdir()
        assert is_remote_target("o/r") is False  # a real local dir → not remote

    def test_absolute_local_path_is_not_remote(self, well_run_repo: Path):
        assert is_remote_target(str(well_run_repo)) is False


class TestOpenTarget:
    @pytest.mark.covers("FR-01.18/AC01")
    def test_local_path_resolves_without_cloning(self, well_run_repo: Path):
        with open_target(str(well_run_repo)) as target:
            assert target.is_git is True
            assert target.named_path == well_run_repo.resolve()

    def test_remote_is_cloned_and_resolved(
        self, well_run_repo: Path, monkeypatch
    ):
        def fake_clone(raw, dest, **kwargs):
            _run_clone(str(well_run_repo), dest, allow_local=True)
            return dest
        monkeypatch.setattr(clone, "clone_repo", fake_clone)
        with open_target("https://github.com/o/r") as target:
            assert target.is_git is True
            assert (target.local_path / "app" / "api.py").is_file()

    def test_local_path_carries_local_path_kind(self, well_run_repo: Path):
        with open_target(str(well_run_repo)) as target:
            assert target.input_kind == "local_path"

    def test_cloned_remote_carries_url_kind(self, well_run_repo: Path, monkeypatch):
        # The remote-vs-local distinction the network default keys on: a cloned
        # remote self-describes as input_kind="url" (its identity was already sent
        # to GitHub to fetch it), a local path stays "local_path" (privacy-first).
        def fake_clone(raw, dest, **kwargs):
            _run_clone(str(well_run_repo), dest, allow_local=True)
            return dest
        monkeypatch.setattr(clone, "clone_repo", fake_clone)
        with open_target("https://github.com/o/r") as target:
            assert target.input_kind == "url"

    def test_no_clone_forbids_remote(self):
        with pytest.raises(TargetError, match="requires cloning"):
            with open_target("https://github.com/o/r", allow_clone=False):
                pass

    def test_tempdir_purged_even_when_clone_crashes(self, monkeypatch):
        seen: dict[str, Path] = {}

        def boom(raw, dest, **kwargs):
            seen["tmp"] = dest.parent
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "marker").write_text("x", encoding="utf-8")
            raise TargetError("boom mid-clone")

        monkeypatch.setattr(clone, "clone_repo", boom)
        with pytest.raises(TargetError, match="boom mid-clone"):
            with open_target("https://github.com/o/r"):
                pass
        # The TemporaryDirectory was purged during exception unwinding.
        assert seen["tmp"].exists() is False


def test_max_clone_bytes_is_bounded():
    assert 0 < MAX_CLONE_BYTES <= 2_000_000_000
