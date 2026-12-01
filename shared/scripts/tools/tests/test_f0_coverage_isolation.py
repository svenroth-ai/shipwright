"""F0 combines coverage from the current execution, not retired inputs."""

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from scripts.tools.suite_coverage import GATE_PASSED, prepare_coverage, run_gate


@pytest.mark.covers("FR-01.11/AC62")
def test_successor_excludes_a_late_write_in_the_retired_coverage_directory(tmp_path):
    (tmp_path / "pyproject.toml").touch()
    retired = prepare_coverage(tmp_path)
    current = prepare_coverage(tmp_path)
    # Model a late process write after the successor reset the worktree.
    retired.mkdir()
    (retired / ".coverage.skipped-unit").write_bytes(b"old")
    measured = current / ".coverage.current-unit"
    measured.write_bytes(b"current")
    diff = tmp_path / "fixture.diff"
    diff.touch()

    def runner(argv, **kw):
        if "--data-dir" in argv:
            source = Path(argv[argv.index("--data-dir") + 1])
            assert list(source.glob(".coverage.*")) == [measured]
            Path(argv[argv.index("--output") + 1]).write_text("<coverage/>", encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    result = run_gate(tmp_path, expected=[str(measured)], suite_green=True,
                      branch="origin/main", diff_file=diff, runner=runner)
    assert result.exit_code == GATE_PASSED
