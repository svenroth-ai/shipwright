"""Lost links end to end: real git, the real collector, the real review record (unit S1a)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib.ac_move_map import render_section
from lib.review_attestation import record_rel
from shared.tests.test_tag_binding_criterion_moves import (
    _check, _ID, _MOVE, _SOURCE, _SPEC as _SPLIT_SPEC, _spec, _TEST, _test, _TEXT,
)
from shared.tests.test_tag_binding_gate_integration import RUN, _commit, _git, _repo, _write
from tools.verifiers import tag_binding_gate as gate

_SPEC = (
    "# Spec\n\n## Functional Requirements\n\n"
    "| FR | Description | Priority | Layers |\n|----|----|----|----|\n"
    "| FR-02.01 | Log in | Must | unit |\n| FR-02.02 | Log out | Must | unit |\n\n"
    "### FR-02.01 — Log in\n\n- (E) [AC01] Given a user, when they log in, then they see the dashboard.\n\n"
    "### FR-02.02 — Log out\n\n- (E) [AC01] Given a user, when they log out, then the session ends.\n"
)
_TWO = ('import pytest\n\n\n@pytest.mark.covers("FR-02.01")\n@pytest.mark.covers("FR-02.02")\ndef test_x():\n    assert 1\n')
_ONE = ('import pytest\n\n\n@pytest.mark.covers("FR-02.01")\ndef test_x():\n    assert 1\n')
_OTHER = ('import pytest\n\n\n@pytest.mark.covers("FR-02.02")\ndef test_y():\n    assert 2\n')
LINE = "tests/test_a.py::test_x::FR-02.02"
SCOPE = {"kind": "test_exemption", "scope": LINE, "reason_code": "tag-misfit"}


def _setup(tmp_path, head_src=_ONE):
    base = {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": _TWO, "tests/test_b.py": _OTHER}
    return _repo(tmp_path, base, {"tests/test_a.py": head_src}, exemptions=[SCOPE])


def _record(root: Path, commit: str, sha: str, verdict="accept", operator=True) -> str:
    """Commit a review record whose code row (and operator block) binds to ``sha``; return the new head."""
    rec = {"schema_version": 1, "run_id": RUN, "reviews": {"code": {
        "review_type": "code", "status": "completed", "verdict": "pass", "recorded_by": "code-reviewer",
        "reviewed_commit": sha, "findings": [], "findings_count": 0,
        "misfit_verdicts": [{"kind": "verdict", "scope": LINE, "reason_code": verdict}]}}}
    if operator:
        rec["operator_records"] = {"reviewed_commit": sha, "items": [
            {"kind": "operator_decision", "scope": "change", "reason_code": "lost-link-share"}]}
    _write(root, {record_rel(RUN): json.dumps(rec)})
    return _commit(root)


@pytest.mark.covers("FR-01.11/AC148")
def test_dropped_second_tag_fails_with_the_lost_link_line_and_passes_with_exemption_and_verdict(tmp_path):
    root, head = _setup(tmp_path)
    red = gate.check_test_tag_binding(root, RUN, head)
    assert red.ok is False and "lost-link" in red.detail and f"\n{LINE}\n" in red.detail
    green = gate.check_test_tag_binding(root, RUN, _record(root, head, head))
    assert green.severity == "warning" and "name no requirement" not in green.detail, green.detail  # passes, never blocking
    assert "OPERATOR RECORDS honoured: lost-link-share=change" in green.detail  # the operator record is always shown


@pytest.mark.covers("FR-01.11/AC148")
def test_refused_stale_or_missing_verdict_and_missing_operator_record_each_fail(tmp_path):
    root, head = _setup(tmp_path)
    assert "refused" in gate.check_test_tag_binding(root, RUN, _record(root, head, head, "refuse")).detail
    base_sha = _git(root, "rev-parse", "main")
    stale = gate.check_test_tag_binding(root, RUN, _record(root, head, base_sha))
    assert stale.ok is False and "bad-misfit-record" in stale.detail
    share = gate.check_test_tag_binding(root, RUN, _record(root, head, head, operator=False))
    assert share.ok is False and "lost-link-share" in share.detail and "lost-link]" not in share.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_swapping_the_requirement_is_one_lost_link(tmp_path):
    swapped = _TWO.replace('@pytest.mark.covers("FR-02.01")\n', "")  # now only FR-02.02: FR-02.01 is lost
    root, head = _setup(tmp_path, swapped)
    red = gate.check_test_tag_binding(root, RUN, head)
    assert red.ok is False and red.detail.count("\ntests/test_a.py::test_x::FR-02.01\n") == 1
    assert f"\n{LINE}\n" not in red.detail  # exactly the one lost link is listed


@pytest.mark.covers("FR-01.11/AC148")
def test_the_verdict_alone_carries_a_loss_below_the_share_threshold(tmp_path):
    many = "import pytest\n\n\n" + "".join(
        f'@pytest.mark.covers("FR-02.02")\ndef test_m{i}():\n    assert {i} == {i}\n\n\n' for i in range(30))
    base = {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": _TWO, "tests/test_b.py": _OTHER,
            "tests/test_many.py": many}
    root, head = _repo(tmp_path, base, {"tests/test_a.py": _ONE}, exemptions=[SCOPE])
    assert "lost-link" in gate.check_test_tag_binding(root, RUN, head).detail
    ok = gate.check_test_tag_binding(root, RUN, _record(root, head, head, operator=False))
    assert "name no requirement" not in ok.detail and "OPERATOR" not in ok.detail, ok.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_the_only_test_of_a_criterion_loses_it_with_the_real_collector(tmp_path):
    ac = 'import pytest\n\n\n@pytest.mark.covers("FR-02.01/AC01")\ndef test_x():\n    assert 1\n'
    fr = ac.replace("/AC01", "")
    many = "import pytest\n\n\n" + "".join(
        f'@pytest.mark.covers("FR-02.02")\ndef test_m{i}():\n    assert {i} == {i}\n\n\n' for i in range(40))
    base = {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": ac, "tests/test_many.py": many}
    root, head = _repo(tmp_path, base, {"tests/test_a.py": fr})
    red = gate.check_test_tag_binding(root, RUN, head)
    assert red.ok is False and "lost-link-uncovered" in red.detail and "FR-02.01/AC01" in red.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_the_shipped_threshold_has_no_minimum_count_two_lost_of_four_needs_the_operator_record(tmp_path):
    two = ('import pytest\n\n\n@pytest.mark.covers("FR-02.01")\n@pytest.mark.covers("FR-02.02")\ndef test_x():\n    assert 1\n')
    other = ('import pytest\n\n\n@pytest.mark.covers("FR-02.01")\n@pytest.mark.covers("FR-02.02")\ndef test_y():\n    assert 2\n')
    base = {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": two, "tests/test_b.py": other}
    drop = lambda src: src.replace('@pytest.mark.covers("FR-02.02")\n', "")  # noqa: E731 - both tests lose FR-02.02
    root, head = _repo(tmp_path, base, {"tests/test_a.py": drop(two), "tests/test_b.py": drop(other)}, exemptions=[SCOPE])
    red = gate.check_test_tag_binding(root, RUN, _record(root, head, head, operator=False))  # 2 of 4 lost = 50% > 10%
    assert red.ok is False and "lost-link-share" in red.detail, red.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("keep_bare", [False, True])
def test_rename_preserves_explicit_binding_during_a_split_without_moved_test_tags(tmp_path, keep_bare):
    tags = (_SOURCE + "/AC02", *((_SOURCE,) if keep_bare else ()))
    result = _check(tmp_path, (_SOURCE,), tags, name="test_renamed", changed_spec=_spec(rows=_MOVE))
    assert result.data["lost_links"] == ([] if keep_bare else [f"{_ID}::{_SOURCE}"]), result.detail


@pytest.mark.covers("FR-01.11/AC148")
@pytest.mark.parametrize("retire_criterion", [False, True])
def test_prose_after_a_move_table_does_not_change_the_unrelated_rename_rule(tmp_path, retire_criterion):
    history = "\n" + render_section({"FR-02.04/AC01": "FR-02.05/AC01"})
    spec = _spec(before=True) + history
    after = spec.replace(f"- (E) [AC01] {_TEXT}\n", "") if retire_criterion else spec
    after += f"\n{_SOURCE}/AC01 | Example for reviewers\n"
    old_tags = (_SOURCE + "/AC01", _SOURCE + "/AC02") if retire_criterion else (_SOURCE,)
    root, head = _repo(tmp_path, {_SPLIT_SPEC: spec, _TEST: _test(*old_tags)},
                       {_SPLIT_SPEC: after, _TEST: _test(_SOURCE + "/AC02", name="test_renamed")})
    result = gate.check_test_tag_binding(root, RUN, head)
    assert result.data["lost_links"] == [], result.detail


@pytest.mark.covers("FR-01.11/AC148")
def test_every_lost_link_is_listed_in_the_structured_result_beyond_48(tmp_path):
    n = 60
    base = "import pytest\n\n\n" + "".join(
        f'@pytest.mark.covers("FR-02.01")\n@pytest.mark.covers("FR-02.02")\ndef test_m{i}():\n    assert {i} == {i}\n\n\n' for i in range(n))
    head_src = base.replace('@pytest.mark.covers("FR-02.02")\n', "")
    root, head = _repo(tmp_path, {".shipwright/planning/app/spec.md": _SPEC, "tests/test_a.py": base},
                       {"tests/test_a.py": head_src})
    red = gate.check_test_tag_binding(root, RUN, head)
    lines = [f"tests/test_a.py::test_m{i}::FR-02.02" for i in range(n)]
    assert red.data.get("lost_links") == sorted(lines)
    assert "more lost links" not in red.detail
    assert all(line in red.detail for line in lines)
