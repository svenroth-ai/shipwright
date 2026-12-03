"""The prose inputs of a conversion definition (campaign dfp-generator, G5): schema fields, facts, directory match."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib.conversion_definition import validate  # noqa: E402
from shared.tests.conversion_definition_helpers import GOOD, _messages, _repo  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC78")


def _with(**changes):
    d = copy.deepcopy(GOOD)
    d.update(changes)
    return d


def test_prose_inputs_are_required_and_must_name_something(tmp_path):
    d = copy.deepcopy(GOOD)
    del d["prose_inputs"]
    assert "prose_inputs" in _messages(validate(d, _repo(tmp_path)))
    assert "prose_inputs" in _messages(validate(_with(prose_inputs=[]), _repo(tmp_path)))


def test_a_prose_path_that_does_not_exist_is_named(tmp_path):
    out = _messages(validate(_with(prose_inputs=["tools/acme/skill", "tools/acme/none"]), _repo(tmp_path)))
    assert "/prose_inputs/1: path 'tools/acme/none' does not exist" in out


def test_the_skill_must_be_prose_and_not_excluded(tmp_path):
    repo = _repo(tmp_path, {"tools/acme/other/x.md": "x"})
    assert "skill_path is not covered by prose_inputs" in _messages(validate(_with(prose_inputs=["tools/acme/other"]), repo))
    assert "skill_path is excluded" in _messages(validate(_with(prose_exclude=["tools/acme/skill/SKILL.md"]), repo))


def test_an_exclusion_must_lie_inside_the_prose(tmp_path):
    repo = _repo(tmp_path, {"tools/acme/other/x.md": "x"})
    assert "does not lie inside prose_inputs" in _messages(validate(_with(prose_exclude=["tools/acme/other/x.md"]), repo))
    assert validate(_with(prose_exclude=[]), repo) == []


def test_a_directory_source_is_narrowed_by_file_name(tmp_path):
    repo = _repo(tmp_path, {"tools/acme/checks/acme_one.py": "x", "tools/acme/checks/other.py": "x"})
    src = {"kind": "verifier_registry", "path": "tools/acme/checks", "match": "^acme"}
    assert validate(_with(enforcement_sources=[src]), repo) == []
    out = _messages(validate(_with(enforcement_sources=[{**src, "match": "^zzz"}]), repo))
    assert "no file name in 'tools/acme/checks' matches '^zzz'" in out
