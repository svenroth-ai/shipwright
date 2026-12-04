"""R3-4: the two F11 gates that meet a branch which flips the layout.

A branch that moves the config files forks from a base that still keeps them at the root:

* the derived-snapshot gate must not call the one-time MOVE of the ledger a rewrite
  (an unchanged blob at the new place is a relocation; a changed byte is still an offender);
* the base tree the coverage gates archive must be read in the layout it was written in,
  or the flipped resolver stops on it with ``root_after_flip`` and the gate cannot run.
"""

from __future__ import annotations

import pytest

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_integrate_main import _git, _set_repo_identity, _write  # noqa: E402

_RUN_ID = "iterate-2026-12-04-r3-flip4-final"
_ROOT_LEDGER = "shipwright_test_results.json"
_NEW_LEDGER = ".shipwright/config/shipwright_test_results.json"


def _fork_with_root_ledger(work: Path) -> None:
    _set_repo_identity(work)
    _write(work, _ROOT_LEDGER, '{"coverage": {"total": 87.2}}\n')
    _git(work, "add", "--", _ROOT_LEDGER)
    _git(work, "commit", "-m", "chore: the ledger at the root")
    _git(work, "push", "origin", "HEAD")
    _git(work, "fetch", "origin")
    _git(work, "checkout", "-b", "iterate/the-flip")  # a branch of its own, as in a real run


@pytest.mark.covers("FR-01.11")
def test_an_unchanged_ledger_that_only_moved_is_not_an_offender(git_origin_repo) -> None:
    from tools.verifiers.derived_snapshot_gate import check_no_derived_snapshots_committed

    work, _origin = git_origin_repo
    _fork_with_root_ledger(work)
    (work / ".shipwright" / "config").mkdir(parents=True)
    _git(work, "mv", _ROOT_LEDGER, _NEW_LEDGER)
    _git(work, "commit", "-m", "refactor(layout): the ledger moves")

    assert check_no_derived_snapshots_committed(work, _RUN_ID, "HEAD").ok is True


@pytest.mark.covers("FR-01.11")
def test_a_ledger_that_moved_and_changed_is_still_an_offender(git_origin_repo) -> None:
    from tools.verifiers.derived_snapshot_gate import check_no_derived_snapshots_committed

    work, _origin = git_origin_repo
    _fork_with_root_ledger(work)
    (work / ".shipwright" / "config").mkdir(parents=True)
    _git(work, "mv", _ROOT_LEDGER, _NEW_LEDGER)
    _write(work, _NEW_LEDGER, '{"coverage": {"total": 1.0}}\n')
    _git(work, "add", "--", _NEW_LEDGER)
    _git(work, "commit", "-m", "refactor(layout): the ledger moves and is rewritten")

    result = check_no_derived_snapshots_committed(work, _RUN_ID, "HEAD")

    assert result.ok is False
    assert _NEW_LEDGER in result.detail


@pytest.mark.covers("FR-01.11")
def test_a_new_ledger_with_no_root_original_is_still_an_offender(git_origin_repo) -> None:
    from tools.verifiers.derived_snapshot_gate import check_no_derived_snapshots_committed

    work, _origin = git_origin_repo
    _set_repo_identity(work)
    (work / ".shipwright" / "config").mkdir(parents=True)
    _write(work, _NEW_LEDGER, '{"coverage": {"total": 87.2}}\n')
    _git(work, "add", "--", _NEW_LEDGER)
    _git(work, "commit", "-m", "feat: a ledger from nowhere")

    assert check_no_derived_snapshots_committed(work, _RUN_ID, "HEAD").ok is False


@pytest.mark.covers("FR-01.11")
def test_the_legacy_layout_variable_reads_the_switch_as_off(monkeypatch) -> None:
    from lib import shipwright_paths as sp

    monkeypatch.setenv(sp.TEST_FLIPPED_ENV, "1")
    monkeypatch.delenv(sp.LEGACY_LAYOUT_ENV, raising=False)
    assert sp._flipped() is True
    monkeypatch.setenv(sp.LEGACY_LAYOUT_ENV, "1")
    assert sp._flipped() is False


@pytest.mark.covers("FR-01.11")
def test_the_base_layout_scope_sets_the_variable_and_puts_it_back(monkeypatch) -> None:
    from lib import shipwright_paths as sp
    from tools.verifiers import _layer_coverage_regen as regen

    assert regen._LEGACY_ENV == sp.LEGACY_LAYOUT_ENV
    monkeypatch.delenv(sp.LEGACY_LAYOUT_ENV, raising=False)
    with regen._base_layout():
        assert os.environ[sp.LEGACY_LAYOUT_ENV] == "1"
    assert sp.LEGACY_LAYOUT_ENV not in os.environ

    monkeypatch.setenv(sp.LEGACY_LAYOUT_ENV, "0")
    with regen._base_layout():
        assert os.environ[sp.LEGACY_LAYOUT_ENV] == "1"
    assert os.environ[sp.LEGACY_LAYOUT_ENV] == "0"

@pytest.mark.covers("FR-01.11")
def test_a_file_that_merely_shares_the_name_of_a_root_file_is_not_a_relocation(git_origin_repo) -> None:
    """The origin is the layout registry's legacy path for the key, not "same file name at the root"."""
    from tools.verifiers.derived_snapshot_gate import _is_unchanged_relocation

    work, _origin = git_origin_repo
    _fork_with_root_ledger(work)
    (work / "docs").mkdir()
    _write(work, "docs/shipwright_test_results.json", '{"coverage": {"total": 87.2}}\n')
    _git(work, "add", "--", "docs/shipwright_test_results.json")
    _git(work, "commit", "-m", "docs: a same-named file elsewhere")

    assert _is_unchanged_relocation(work, "HEAD", "docs/shipwright_test_results.json") is False
