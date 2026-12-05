"""The ``gh`` stub contract, part two: squash, rebase and merge-commit merges and ``pr view`` with the merge commit.

Split out of test_gh_stub.py (which had grown past the size the bloat gate watches). The file is created and listed in
shared/config/infra_test_paths.json in this merge; the tests move in the next one, because the test-tag gate reads that
catalog at the merge-base.
"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.covers_none("tooling")  # a test of the golden-trace / promise-lock harness: proves no product requirement (infrastructure class, shared/config/infra_test_paths.json)
