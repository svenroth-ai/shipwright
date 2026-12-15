"""Git fixture for the delegated review path with a committed F5c contract."""

import json

import pytest

from _review_cli_harness import RUN_ID, make_project
from test_review_round_history import _commit, _git


@pytest.fixture
def project(tmp_path):
    root = make_project(tmp_path)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.test")
    _git(root, "config", "user.name", "Test")
    spec = ".shipwright/planning/iterate/campaigns/test/sub-iterates/C1-assigned-spec.md"
    (root / spec).parent.mkdir(parents=True, exist_ok=True)
    (root / spec).write_text("The assigned campaign specification\n", encoding="utf-8")
    entry = f".shipwright/agent_docs/iterates/{RUN_ID}.json"
    info = json.loads((root / entry).read_bytes())
    (root / entry).write_text(json.dumps({**info, "spec": spec}), encoding="utf-8")
    _git(root, "add", spec, entry)
    _commit(root, "initial")
    return root
