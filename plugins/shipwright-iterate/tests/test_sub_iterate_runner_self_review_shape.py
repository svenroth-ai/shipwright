"""The runner result schema accepts the medium+ shape of the self-review entry."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

SCHEMA_FILE = Path(__file__).resolve().parents[1] / "agents" / "sub_iterate_runner_contract.schema.json"


def _find(node, key):
    if isinstance(node, dict):
        if key in node:
            return node[key]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _find(child, key)
            if found:
                return found
    return None


@pytest.mark.covers("FR-01.11/AC140")
def test_schema_accepts_the_medium_self_review_shape():
    """A medium+ runner reports no self-review of its own (Step 3.6)."""
    schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
    status = _find(schema, "self_review")["properties"]["status"]
    assert status["enum"] == ["completed", "not_applicable"]
