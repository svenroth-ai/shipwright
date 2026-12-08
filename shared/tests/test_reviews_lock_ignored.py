"""The review record's lock file is never committed (FR-01.11 AC129)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from lib.gitignore_canon import read_canonical_rules
from lib.review_record_core import lock_path, record_path

_TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "shipwright-gitignore.template"


@pytest.mark.covers("FR-01.11/AC129")
def test_the_canonical_rules_ignore_the_lock_and_keep_the_record(tmp_path: Path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text(
        "\n".join(read_canonical_rules(_TEMPLATE)) + "\n", encoding="utf-8")

    def ignored(path: Path) -> bool:
        rel = path.relative_to(tmp_path).as_posix()
        return subprocess.run(
            ["git", "-C", str(tmp_path), "check-ignore", "--no-index", "-q", rel],
            check=False).returncode == 0

    assert ignored(lock_path(tmp_path, "iterate-2026-12-07-x"))
    assert ignored(lock_path(tmp_path, "iterate-2026-10-28-e3-design-composes-from-kit"))
    assert not ignored(record_path(tmp_path, "iterate-2026-12-07-x"))
